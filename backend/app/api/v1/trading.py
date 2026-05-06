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
from app.services.market_service import get_ticker_price, get_24hr_ticker

router = APIRouter()

# 全局订单服务实例
_order_service: Optional[OrderService] = None


def get_order_service_instance() -> OrderService:
    global _order_service
    if _order_service is None:
        _order_service = get_order_service()
    return _order_service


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
    user_id: Optional[int] = None


# ===== 真实交易所订单 =====

@router.post("/order")
async def create_order(order: OrderCreate, db: Session = Depends(get_db)):
    """下单（对接真实交易所）"""
    service = get_order_service_instance()
    try:
        result = await service.place_order(
            symbol=order.symbol,
            side=order.side.value,
            order_type=order.type.value,
            quantity=order.quantity,
            price=order.price,
            user_id=order.user_id or 1,
        )
        return {"success": True, "order": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"交易所错误: {str(e)}")


@router.post("/order/{order_id}/cancel")
async def cancel_order(order_id: str, symbol: str, db: Session = Depends(get_db)):
    """撤单（对接真实交易所）"""
    service = get_order_service_instance()
    try:
        result = await service.cancel_order(order_id, symbol, db_session=db)
        return {"success": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"交易所错误: {str(e)}")


@router.get("/order/{order_id}/status")
async def get_order_status(order_id: str, symbol: str):
    """查询订单实时状态"""
    service = get_order_service_instance()
    try:
        result = await service.sync_order_status(order_id, symbol)
        return {"success": True, "order": result}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"查询失败: {str(e)}")


@router.get("/orders/open")
async def get_open_orders(symbol: Optional[str] = None):
    """获取当前挂单（真实交易所）"""
    service = get_order_service_instance()
    orders = await service.get_open_orders(symbol)
    return {"orders": orders}


@router.get("/orders/history")
async def get_order_history(symbol: Optional[str] = None, limit: int = 50):
    """获取历史订单（真实交易所）"""
    service = get_order_service_instance()
    orders = await service.get_order_history(symbol, limit)
    return {"orders": orders}


@router.get("/trades")
async def get_trades(symbol: Optional[str] = None, limit: int = 50):
    """获取成交记录（真实交易所）"""
    service = get_order_service_instance()
    trades = await service.get_trades(symbol, limit)
    return {"trades": trades}


# ===== 本地数据库订单（保留用于回测等） =====

@router.get("/orders")
async def get_orders(symbol: Optional[str] = None, limit: int = 50,
                     db: Session = Depends(get_db), user_id: int = 1):
    """查询本地数据库订单"""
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
async def get_positions(user_id: int = 1, db: Session = Depends(get_db)):
    """查询持仓（从真实交易所获取余额）"""
    service = get_order_service_instance()
    positions = await service.get_positions()
    return {"positions": positions}


@router.get("/positions/local")
async def get_local_positions(user_id: int = 1, db: Session = Depends(get_db)):
    """查询本地数据库持仓"""
    pos_repo = PositionRepository(db)
    positions = pos_repo.list_by_user(user_id)
    result = []
    for p in positions:
        current_price = get_ticker_price(p.symbol)
        if current_price:
            p.current_price = current_price
            p.value = p.qty * current_price
            p.pnl = (current_price - p.price) * p.qty
            p.pnl_percent = ((current_price - p.price) / p.price * 100) if p.price > 0 else 0
        result.append({
            "symbol": p.symbol,
            "name": p.name,
            "quantity": p.qty,
            "avg_price": p.price,
            "current_price": p.current_price or 0,
            "value": p.value or 0,
            "unrealized_pnl": p.pnl or 0,
            "pnl_percent": p.pnl_percent or 0,
        })
    return {"positions": result}


# ===== 行情 =====

@router.get("/price/{symbol}")
async def get_price(symbol: str):
    """获取实时价格（真实交易所）"""
    service = get_order_service_instance()
    ticker = await service.get_ticker(symbol)
    if ticker is None:
        return {"error": f"获取 {symbol} 价格失败"}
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


@router.get("/orderbook/{symbol}")
async def get_orderbook(symbol: str, limit: int = 20):
    """获取订单簿"""
    service = get_order_service_instance()
    book = await service.fetch_order_book(symbol, limit)
    return book


@router.get("/klines")
async def get_klines(symbol: str, interval: str = "1h", limit: int = 100):
    """获取K线数据（真实交易所）"""
    service = get_order_service_instance()
    klines = await service.fetch_ohlcv(symbol, interval, limit)
    return {"symbol": symbol, "interval": interval, "data": klines}


@router.get("/markets")
async def get_markets():
    """获取所有交易对"""
    service = get_order_service_instance()
    markets = await service.get_markets()
    return {"markets": markets}
