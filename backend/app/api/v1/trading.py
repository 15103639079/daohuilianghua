"""
交易相关 API - 对接真实交易所
"""
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional, List
from enum import Enum

from app.database.connection import get_db
from app.repositories.order import OrderRepository
from app.repositories.position import PositionRepository
from app.repositories.trade import TradeRepository
from app.schemas.order import OrderInDB
from app.services.order_service import get_order_service, OrderService
from app.services.market_service import get_ticker_price, get_24hr_ticker, get_klines, get_exchange_info
from app.api.v1.user import get_current_user_dep

router = APIRouter()

# 全局订单服务实例
_order_service: Optional[OrderService] = None


def get_order_service_instance() -> OrderService:
    global _order_service
    if _order_service is None:
        _order_service = get_order_service()
    return _order_service


def _check_exchange(service: OrderService):
    """检查交易所服务是否可用"""
    if not service.exchange_service:
        raise HTTPException(status_code=503, detail=f"交易所服务不可用: {service._exchange_init_error or '网络连接失败，请检查交易所配置'}")


class OrderSide(str, Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(str, Enum):
    MARKET = "market"
    LIMIT = "limit"


class OrderCreate(BaseModel):
    symbol: str  # 如 BTCUSDT
    side: OrderSide
    type: OrderType
    quantity: float
    price: Optional[float] = None  # 限价单需要


# ===== 真实交易所订单 =====

@router.post("/order")
async def create_order(order: OrderCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user_dep)):
    """下单（对接真实交易所）"""
    service = get_order_service_instance()
    _check_exchange(service)
    user_id = current_user.get("user_id", 1)
    try:
        result = await service.place_order(
            symbol=order.symbol,
            side=order.side.value,
            order_type=order.type.value,
            quantity=order.quantity,
            price=order.price,
            user_id=user_id,
        )
        return {"success": True, "order": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"交易所错误: {str(e)}")


@router.post("/order/{order_id}/cancel")
async def cancel_order(order_id: str, symbol: str, db: Session = Depends(get_db), current_user=Depends(get_current_user_dep)):
    """撤单（对接真实交易所）"""
    service = get_order_service_instance()
    _check_exchange(service)
    try:
        result = await service.cancel_order(order_id, symbol, db_session=db)
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"交易所错误: {str(e)}")


@router.get("/order/{order_id}/status")
async def get_order_status(order_id: str, symbol: str, current_user=Depends(get_current_user_dep)):
    """查询订单实时状态"""
    service = get_order_service_instance()
    _check_exchange(service)
    try:
        result = await service.sync_order_status(order_id, symbol)
        return {"success": True, "order": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"查询失败: {str(e)}")


@router.get("/orders/open")
async def get_open_orders(symbol: Optional[str] = None, current_user=Depends(get_current_user_dep)):
    """获取当前挂单（真实交易所）"""
    service = get_order_service_instance()
    if not service.exchange_service:
        return {"orders": []}
    orders = await service.get_open_orders(symbol)
    return {"orders": orders}


@router.get("/orders/history")
async def get_order_history(symbol: Optional[str] = None, limit: int = 50, current_user=Depends(get_current_user_dep)):
    """获取历史订单（真实交易所）"""
    service = get_order_service_instance()
    if not service.exchange_service:
        return {"orders": []}
    orders = await service.get_order_history(symbol, limit)
    return {"orders": orders}


@router.get("/trades")
async def get_trades(symbol: Optional[str] = None, limit: int = 50, current_user=Depends(get_current_user_dep)):
    """获取成交记录（真实交易所）"""
    service = get_order_service_instance()
    if not service.exchange_service:
        return {"trades": []}
    trades = await service.get_trades(symbol, limit)
    return {"trades": trades}


# ===== 本地数据库订单（保留用于回测等） =====

@router.get("/orders")
async def get_orders(symbol: Optional[str] = None, limit: int = 50,
                     db: Session = Depends(get_db), current_user=Depends(get_current_user_dep)):
    """查询本地数据库订单"""
    user_id = current_user.get("user_id", 1)
    repo = OrderRepository(db)
    orders = repo.list_by_user(user_id, symbol=symbol, limit=limit)
    return {
        "orders": [
            {
                "order_id": o.order_id,
                "symbol": o.symbol,
                "side": o.side,
                "type": o.type,
                "quantity": o.quantity,
                "price": o.price,
                "filled_quantity": o.filled_quantity,
                "avg_price": o.avg_price,
                "status": o.status,
                "fee": o.fee,
                "created_at": str(o.created_at) if o.created_at else "",
            }
            for o in orders
        ]
    }


# ===== 持仓 =====

@router.get("/positions")
async def get_positions(db: Session = Depends(get_db), current_user=Depends(get_current_user_dep)):
    """查询持仓（从真实交易所获取余额）"""
    service = get_order_service_instance()
    if not service.exchange_service:
        return {"positions": []}
    positions = await service.get_positions()
    return {"positions": positions}


@router.get("/positions/local")
async def get_local_positions(db: Session = Depends(get_db), current_user=Depends(get_current_user_dep)):
    """查询本地数据库持仓"""
    pos_repo = PositionRepository(db)
    positions = pos_repo.list_by_user(current_user.get("user_id", 1))
    result = []
    for p in positions:
        current_price = await get_ticker_price(p.symbol)
        if current_price:
            p.current_price = current_price
            p.value = p.qty * current_price
            p.pnl = (current_price - p.price) * p.qty
            p.pnl_percent = ((current_price - p.price) / p.price * 100) if p.price > 0 else 0
        result.append({
            "symbol": p.symbol,
            "name": p.name,
            "side": "long",
            "quantity": p.qty,
            "avg_price": p.price,
            "entry_price": p.price,
            "current_price": p.current_price or 0,
            "value": p.value or 0,
            "unrealized_pnl": p.pnl or 0,
            "pnl": p.pnl or 0,
            "pnl_percent": p.pnl_percent or 0,
        })
    return {"positions": result}


# ===== 行情 =====

@router.get("/price/{symbol}")
async def get_price(symbol: str):
    """获取实时价格（优先 OKX WebSocket 缓存）"""
    # 1. 优先从 OKX WebSocket 缓存获取
    try:
        from app.services.okx_realtime import get_okx_service
        okx_svc = get_okx_service()
        okx_price = okx_svc.get_price(symbol)
        if okx_price and okx_price.get("price", 0) > 0:
            return {
                "symbol": symbol,
                "price": okx_price["price"],
                "bid": okx_price.get("bid", 0),
                "ask": okx_price.get("ask", 0),
                "open_24h": okx_price.get("open_24h", 0),
                "change_pct": okx_price.get("price_change_pct", 0),
                "high_24h": okx_price.get("high_24h", 0),
                "low_24h": okx_price.get("low_24h", 0),
                "volume_24h": okx_price.get("volume_24h", 0),
            }
    except Exception:
        pass
    # 2. 回退到 exchange_service
    service = get_order_service_instance()
    if service.exchange_service:
        try:
            ticker = await service.get_ticker(symbol)
            if ticker:
                return {
                    "symbol": symbol,
                    "price": ticker.get("price"),
                    "bid": ticker.get("bid"),
                    "ask": ticker.get("ask"),
                    "change_pct": ticker.get("price_change_percent", 0),
                    "high_24h": ticker.get("high_24h", 0),
                    "low_24h": ticker.get("low_24h", 0),
                    "volume_24h": ticker.get("volume_24h", 0),
                }
        except Exception:
            pass
    return {"error": f"获取 {symbol} 价格失败"}


@router.get("/orderbook/{symbol}")
async def get_orderbook(symbol: str, limit: int = 20):
    """获取订单簿（优先 OKX WebSocket 实时深度数据）"""
    # 1. 优先从 OKX WebSocket 缓存获取真实订单簿
    try:
        from app.services.okx_realtime import get_okx_service
        okx_svc = get_okx_service()
        book = okx_svc.get_orderbook(symbol, depth=limit)
        if book.get("bids") or book.get("asks"):
            return {
                "symbol": symbol,
                "bids": book["bids"],
                "asks": book["asks"],
            }
    except Exception:
        pass
    # 2. 回退到 ccxt（慢速 HTTP）
    service = get_order_service_instance()
    if service.exchange_service:
        try:
            book = await service.fetch_order_book(symbol, limit)
            return book
        except Exception:
            pass
    return {"symbol": symbol, "bids": [], "asks": []}


@router.get("/trades/recent")
async def get_recent_trades(symbol: str, limit: int = 20):
    """获取最近成交（优先 OKX WebSocket 实时数据）"""
    try:
        from app.services.okx_realtime import get_okx_service
        okx_svc = get_okx_service()
        trades = okx_svc.get_recent_trades(symbol, limit=limit)
        if trades:
            return {"trades": trades}
    except Exception:
        pass
    # 回退到 exchange_service
    service = get_order_service_instance()
    if service.exchange_service:
        try:
            trades = await service.get_trades(symbol, limit)
            return {"trades": trades}
        except Exception:
            pass
    return {"trades": []}


@router.get("/klines")
async def get_klines(symbol: str, interval: str = "1h", limit: int = 100):
    """获取K线数据（优先 OKX 公开 REST API，快速无需认证）"""
    try:
        from app.services.okx_realtime import get_okx_service
        okx_svc = get_okx_service()
        klines = okx_svc.fetch_klines_rest(symbol, interval, limit)
        if klines:
            return {"symbol": symbol, "interval": interval, "data": klines}
    except Exception:
        pass
    # 回退到 ccxt
    service = get_order_service_instance()
    if service.exchange_service:
        try:
            klines = await service.fetch_ohlcv(symbol, interval, limit)
            if klines:
                return {"symbol": symbol, "interval": interval, "data": klines}
        except Exception:
            pass
    return {"symbol": symbol, "interval": interval, "data": []}


@router.get("/markets")
async def get_markets():
    """获取所有交易对（优先 OKX 缓存，不阻塞）"""
    # OKX WebSocket 实时服务中的交易对
    try:
        from app.services.okx_realtime import get_okx_service
        okx_svc = get_okx_service()
        symbols = okx_svc.symbols if okx_svc else []
        markets = [{"symbol": sym.replace("-", ""), "base": sym.split("-")[0], "quote": sym.split("-")[1], "active": True} for sym in symbols]
        if markets:
            return {"markets": markets}
    except Exception:
        pass
    # 回退到 exchange_info（不含慢速 ccxt 调用）
    return {"markets": await get_exchange_info()}
