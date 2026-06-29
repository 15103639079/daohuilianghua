"""
模拟交易订单服务 - 使用 OKX 实时价格撮合
"""
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session
from app.database.connection import SessionLocal
from app.models.paper_account import PaperAccount
from app.models.position import Position
from app.models.order import Order
from app.models.trade import Trade
from app.core.logger import logger

# OKX 标准手续费率
FEE_RATE = 0.001


def _get_okx_price(symbol: str) -> Optional[float]:
    """从 OKX WebSocket 缓存获取最新价格"""
    try:
        from app.services.okx_realtime import get_okx_service
        okx_svc = get_okx_service()
        data = okx_svc.get_price(symbol)
        if data and data.get("price", 0) > 0:
            return float(data["price"])
    except Exception:
        pass
    return None


def _get_okx_bid_ask(symbol: str) -> tuple[Optional[float], Optional[float]]:
    """从 OKX WebSocket 缓存获取买卖价"""
    try:
        from app.services.okx_realtime import get_okx_service
        okx_svc = get_okx_service()
        data = okx_svc.get_price(symbol)
        if data:
            bid = float(data.get("bid", 0)) or None
            ask = float(data.get("ask", 0)) or None
            return bid, ask
    except Exception:
        pass
    return None, None


def get_or_create_account(db: Session, user_id: int, initial_capital: float = 100000.0) -> PaperAccount:
    """获取或创建模拟账户"""
    account = db.query(PaperAccount).filter(PaperAccount.user_id == user_id).first()
    if not account:
        account = PaperAccount(
            user_id=user_id,
            initial_capital=initial_capital,
            current_cash=initial_capital,
        )
        db.add(account)
        db.commit()
        db.refresh(account)
    return account


def reset_account(db: Session, user_id: int, initial_capital: float = 100000.0) -> PaperAccount:
    """重置模拟账户：清空持仓和交易记录，恢复初始资金"""
    account = db.query(PaperAccount).filter(PaperAccount.user_id == user_id).first()
    if account:
        account.current_cash = initial_capital
        account.initial_capital = initial_capital
        db.commit()
        db.refresh(account)
    # 清空持仓
    db.query(Position).filter(Position.user_id == user_id).delete()
    db.commit()
    return account


def get_balance(user_id: int) -> dict:
    """查询模拟账户余额"""
    db = SessionLocal()
    try:
        account = db.query(PaperAccount).filter(PaperAccount.user_id == user_id).first()
        if not account:
            account = get_or_create_account(db, user_id)

        positions = db.query(Position).filter(Position.user_id == user_id).all()
        positions_value = 0.0
        assets = []
        for p in positions:
            okx_price = _get_okx_price(p.symbol)
            if okx_price:
                p.current_price = okx_price
                p.value = p.qty * okx_price
                p.pnl = (okx_price - p.price) * p.qty
                p.pnl_percent = ((okx_price - p.price) / p.price * 100) if p.price > 0 else 0
            else:
                p.current_price = p.price

            if p.value and p.value > 0:
                positions_value += p.value
            assets.append({
                "symbol": p.symbol,
                "quantity": p.qty,
                "avg_price": p.price,
                "current_price": p.current_price,
                "value": p.value or 0,
                "pnl": p.pnl or 0,
                "pnl_percent": p.pnl_percent or 0,
            })

        total = account.current_cash + positions_value
        return {
            "total_balance": round(total, 2),
            "available_balance": round(account.current_cash, 2),
            "frozen_balance": 0.0,
            "currency": "USDT",
            "assets": assets,
            "initial_capital": round(account.initial_capital, 2),
            "positions_value": round(positions_value, 2),
            "total_pnl": round(total - account.initial_capital, 2),
        }
    finally:
        db.close()


def get_positions(user_id: int) -> list[dict]:
    """查询模拟持仓"""
    db = SessionLocal()
    try:
        positions = db.query(Position).filter(Position.user_id == user_id).all()
        result = []
        for p in positions:
            okx_price = _get_okx_price(p.symbol)
            if okx_price:
                p.current_price = okx_price
                p.value = p.qty * okx_price
                p.pnl = (okx_price - p.price) * p.qty
                p.pnl_percent = ((okx_price - p.price) / p.price * 100) if p.price > 0 else 0
            result.append({
                "symbol": p.symbol,
                "name": p.name,
                "quantity": p.qty,
                "avg_price": p.price,
                "entry_price": p.price,
                "current_price": p.current_price or 0,
                "value": p.value or 0,
                "unrealized_pnl": p.pnl or 0,
                "pnl": p.pnl or 0,
                "pnl_percent": p.pnl_percent or 0,
                "side": "long",
            })
        return result
    finally:
        db.close()


def get_trades(user_id: int, limit: int = 50, symbol: Optional[str] = None) -> list[dict]:
    """查询模拟成交记录"""
    db = SessionLocal()
    try:
        q = db.query(Trade).filter(Trade.symbol == symbol) if symbol else db.query(Trade)
        # Note: Trade model doesn't have user_id, so we filter by symbol
        # For multi-user, we'd need to add user_id to Trade model
        trades = q.order_by(Trade.timestamp.desc()).limit(limit).all()
        return [{
            "trade_id": t.trade_id,
            "symbol": t.symbol,
            "side": t.side,
            "quantity": t.quantity,
            "price": t.price,
            "fee": t.fee,
            "fee_currency": t.fee_currency,
            "pnl": t.pnl,
            "pnl_percent": t.pnl_percent,
            "timestamp": str(t.timestamp) if t.timestamp else "",
        } for t in trades]
    finally:
        db.close()


def get_orders(user_id: int, symbol: Optional[str] = None, limit: int = 50) -> list[dict]:
    """查询模拟订单"""
    db = SessionLocal()
    try:
        q = db.query(Order).filter(Order.user_id == user_id)
        if symbol:
            q = q.filter(Order.symbol == symbol)
        orders = q.order_by(Order.created_at.desc()).limit(limit).all()
        return [{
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
        } for o in orders]
    finally:
        db.close()


def place_order(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float] = None,
    user_id: int = 1,
    strategy_id: Optional[int] = None,
) -> dict:
    """
    模拟下单
    - 市价单：使用 OKX 实时买卖价成交
    - 限价单：使用限价成交（简化模式，用于策略测试）
    """
    db = SessionLocal()
    try:
        account = get_or_create_account(db, user_id)

        # 获取 OKX 实时价格
        fill_price = None
        if order_type == "market":
            bid, ask = _get_okx_bid_ask(symbol)
            if side == "buy":
                fill_price = ask  # 买入用卖一价
            else:
                fill_price = bid  # 卖出用买一价
        elif order_type == "limit":
            if not price:
                raise ValueError("限价单必须指定价格")
            fill_price = price

        if not fill_price or fill_price <= 0:
            # 回退到缓存价格
            fill_price = _get_okx_price(symbol)
            if not fill_price:
                raise ValueError(f"无法获取 {symbol} 的实时价格，请稍后重试")

        fee = quantity * fill_price * FEE_RATE

        # 生成订单 ID
        client_order_id = f"paper_{uuid.uuid4().hex[:12]}"

        # 卖出时 PnL 数据（买入时为 None）
        _sell_pnl = None
        _sell_pnl_percent = None

        if side == "buy":
            # 买入：检查资金
            cost = quantity * fill_price + fee
            if cost > account.current_cash:
                raise ValueError(
                    f"资金不足：需要 {cost:.2f} USDT，可用 {account.current_cash:.2f} USDT"
                )

            # 扣除资金
            account.current_cash -= cost

            # 更新或创建持仓
            position = db.query(Position).filter(
                Position.user_id == user_id,
                Position.symbol == symbol,
            ).first()

            if position:
                total_cost = position.price * position.qty + fill_price * quantity
                total_qty = position.qty + quantity
                position.price = total_cost / total_qty if total_qty > 0 else fill_price
                position.qty = total_qty
                position.value = position.qty * fill_price
            else:
                position = Position(
                    user_id=user_id,
                    strategy_id=strategy_id,
                    name=symbol.replace("USDT", ""),
                    symbol=symbol,
                    qty=quantity,
                    price=fill_price,
                    value=quantity * fill_price,
                )
                db.add(position)

            order_status = "filled"
            filled_qty = quantity

        elif side == "sell":
            # 卖出：检查持仓
            position = db.query(Position).filter(
                Position.user_id == user_id,
                Position.symbol == symbol,
            ).first()

            if not position or position.qty < quantity:
                avail = position.qty if position else 0
                raise ValueError(
                    f"持仓不足：需要 {quantity}，可用 {avail}"
                )

            # 计算 PnL
            pnl = (fill_price - position.price) * quantity - fee
            pnl_percent = ((fill_price - position.price) / position.price * 100) if position.price > 0 else 0

            # 增加资金
            account.current_cash += quantity * fill_price - fee

            # 更新持仓
            position.qty -= quantity
            if position.qty <= 0.00000001:
                db.delete(position)
            else:
                position.value = position.qty * position.price

            # 保存 sell-side pnl data（订单创建后再插入成交记录）
            _sell_pnl = round(pnl, 2)
            _sell_pnl_percent = round(pnl_percent, 2)

            order_status = "filled"
            filled_qty = quantity

        # 创建订单记录
        order = Order(
            order_id=client_order_id,
            user_id=user_id,
            strategy_id=strategy_id,
            symbol=symbol,
            side=side,
            type=order_type,
            quantity=quantity,
            price=price if order_type == "limit" else fill_price,
            filled_quantity=filled_qty,
            avg_price=fill_price,
            status=order_status,
            fee=fee,
            fee_currency="USDT",
        )
        db.add(order)
        db.commit()
        db.refresh(order)

        # 创建成交记录（使用订单 ID）
        trade = Trade(
            trade_id=f"trade_{uuid.uuid4().hex[:16]}",
            order_id=order.id,
            symbol=symbol,
            side=side,
            quantity=quantity,
            price=fill_price,
            fee=fee,
            fee_currency="USDT",
            pnl=_sell_pnl if side == "sell" else None,
            pnl_percent=_sell_pnl_percent if side == "sell" else None,
            strategy_id=strategy_id,
            timestamp=datetime.now(timezone.utc),
        )
        db.add(trade)
        db.commit()

        logger.info(
            f"模拟下单成功 | {side} {quantity} {symbol} @ {fill_price:.2f} | "
            f"手续费 {fee:.2f} | 现金 {account.current_cash:.2f}"
        )

        return {
            "order_id": order.order_id,
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
            "price": fill_price,
            "filled_quantity": filled_qty,
            "avg_price": fill_price,
            "status": order_status,
            "fee": round(fee, 4),
            "created_at": str(order.created_at) if order.created_at else "",
        }

    except ValueError:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"模拟下单失败: {e}")
        raise ValueError(f"下单失败: {e}")
    finally:
        db.close()
