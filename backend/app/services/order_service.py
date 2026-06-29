"""
订单管理服务 - 串联风控、交易所、数据库
"""
from typing import Optional, List
import uuid
from datetime import datetime, timezone

from app.services.exchange_service import get_exchange_service
from app.services.risk_service import RiskService
from app.core.config import settings
from app.core.logger import logger
from app.database.connection import SessionLocal
from app.models.order import Order
from app.models.trade import Trade
from app.models.position import Position


class OrderService:
    """订单管理服务"""

    def __init__(self, exchange: Optional[str] = None):
        self.exchange = exchange or settings.EXCHANGE_NAME or "okx"
        self.risk_service = RiskService()
        self._exchange_service = None
        self._exchange_init_error = None

    @property
    def exchange_service(self):
        """惰性初始化交易所服务，避免启动时因网络问题卡住"""
        if self._exchange_service is None and self._exchange_init_error is None:
            try:
                self._exchange_service = get_exchange_service(
                    self.exchange,
                    settings.BINANCE_API_KEY or settings.OKX_API_KEY or "",
                    settings.BINANCE_API_SECRET or settings.OKX_API_SECRET or "",
                    testnet=settings.EXCHANGE_TESTNET,
                    passphrase=settings.OKX_PASSPHRASE or "",
                )
            except Exception as e:
                logger.warning(f"交易所服务初始化失败（{self.exchange}）: {e}")
                self._exchange_init_error = str(e)
        return self._exchange_service

    async def place_order(self, symbol: str, side: str, order_type: str,
                         quantity: float, price: Optional[float] = None,
                         user_id: int = 1, strategy_id: Optional[int] = None) -> dict:
        """
        下单（风控 → 交易所 → 数据库）
        """
        if not self.exchange_service:
            raise ValueError(f"交易所服务不可用: {self._exchange_init_error or '初始化失败'}")
        if price is None and order_type == "limit":
            raise ValueError("限价单必须指定价格")

        check_price = price
        if order_type == "market":
            ticker = await self.exchange_service.get_ticker(symbol)
            check_price = ticker.get("price") if ticker else 0

        if check_price:
            balance = await self.exchange_service.get_balance()
            total_balance = balance.get("total_balance", 0)
            risk_result = await self.risk_service.check_order_risk(
                symbol=symbol, side=side, quantity=quantity,
                price=check_price, total_balance=total_balance,
            )
            if not risk_result.get("passed"):
                logger.warning(f"风控阻止下单: {risk_result.get('reason')}")
                raise ValueError(f"风控拒绝: {risk_result.get('reason')}")

        logger.info(
            f"下单请求 | 交易所:{self.exchange} | 交易对:{symbol} | "
            f"方向:{side} | 类型:{order_type} | 数量:{quantity} | 价格:{price}"
        )

        exchange_order = await self.exchange_service.place_order(
            symbol, side, order_type, quantity, price
        )

        db = SessionLocal()
        try:
            client_order_id = exchange_order.get("client_order_id", exchange_order.get("order_id", str(uuid.uuid4())[:12]))
            db_order = Order(
                order_id=str(client_order_id),
                user_id=user_id,
                strategy_id=strategy_id,
                symbol=symbol,
                side=side,
                type=order_type,
                quantity=quantity,
                price=price,
                filled_quantity=exchange_order.get("filled", 0),
                avg_price=exchange_order.get("price"),
                status=exchange_order.get("status", "pending"),
                fee=exchange_order.get("fee", {}).get("cost", 0) if isinstance(exchange_order.get("fee"), dict) else 0,
                fee_currency=exchange_order.get("fee", {}).get("currency") if isinstance(exchange_order.get("fee"), dict) else None,
            )
            db.add(db_order)
            db.commit()
            db.refresh(db_order)

            if exchange_order.get("status") == "closed" or exchange_order.get("filled", 0) > 0:
                await self._record_fill(db_order, exchange_order, user_id, strategy_id, db)

            logger.info(f"下单成功 | 订单ID:{client_order_id} | 状态:{db_order.status}")

            return {
                "order_id": db_order.order_id,
                "symbol": db_order.symbol,
                "side": db_order.side,
                "type": db_order.type,
                "quantity": db_order.quantity,
                "price": db_order.price,
                "filled_quantity": db_order.filled_quantity,
                "avg_price": db_order.avg_price,
                "status": db_order.status,
                "fee": db_order.fee,
                "created_at": str(db_order.created_at) if db_order.created_at else "",
            }
        except Exception as e:
            db.rollback()
            logger.error(f"保存订单失败: {e}")
            raise
        finally:
            db.close()

    async def cancel_order(self, order_id: str, symbol: str, db_session=None) -> dict:
        """撤单"""
        logger.info(f"撤单请求 | 订单ID:{order_id} | 交易对:{symbol}")
        exchange_result = await self.exchange_service.cancel_order(order_id, symbol)
        should_close_db = db_session is None
        db = db_session or SessionLocal()
        try:
            db_order = db.query(Order).filter(Order.order_id == str(order_id)).first()
            if db_order:
                db_order.status = "cancelled"
                db.commit()
            logger.info(f"撤单成功 | 订单ID:{order_id}")
            return {"order_id": order_id, "symbol": symbol, "status": "cancelled"}
        except Exception as e:
            db.rollback()
            logger.error(f"更新订单状态失败: {e}")
            raise
        finally:
            if should_close_db:
                db.close()

    async def sync_order_status(self, order_id: str, symbol: str, db_session=None) -> dict:
        """同步订单状态"""
        try:
            exchange_order = await self.exchange_service.get_order_status(order_id, symbol)
            should_close_db = db_session is None
            db = db_session or SessionLocal()
            try:
                db_order = db.query(Order).filter(Order.order_id == str(order_id)).first()
                if db_order:
                    old_status = db_order.status
                    db_order.status = exchange_order.get("status", "pending")
                    db_order.filled_quantity = exchange_order.get("filled", 0)
                    db_order.avg_price = exchange_order.get("price")
                    if old_status != "filled" and exchange_order.get("status") == "closed":
                        db.commit()
                        db.refresh(db_order)
                        await self._record_fill(db_order, exchange_order, db_order.user_id, db_order.strategy_id, db)
                    else:
                        db.commit()
                return exchange_order
            finally:
                if should_close_db:
                    db.close()
        except Exception as e:
            logger.error(f"同步订单状态失败: {e}")
            raise

    async def get_open_orders(self, symbol: Optional[str] = None) -> List[dict]:
        return await self.exchange_service.get_open_orders(symbol)

    async def get_order_history(self, symbol: Optional[str] = None, limit: int = 50) -> List[dict]:
        return await self.exchange_service.get_order_history(symbol, limit)

    async def get_positions(self) -> List[dict]:
        return await self.exchange_service.get_positions()

    async def get_trades(self, symbol: Optional[str] = None, limit: int = 50) -> List[dict]:
        return await self.exchange_service.get_my_trades(symbol, limit)

    async def get_markets(self) -> List[dict]:
        return await self.exchange_service.get_markets()
    
    async def get_ticker(self, symbol: str):
        return await self.exchange_service.get_ticker(symbol)
    
    async def fetch_ohlcv(self, symbol: str, timeframe: str = "1h", limit: int = 100):
        return await self.exchange_service.fetch_ohlcv(symbol, timeframe, limit)
    
    async def fetch_order_book(self, symbol: str, limit: int = 20):
        return await self.exchange_service.fetch_order_book(symbol, limit)

    async def _record_fill(self, db_order: Order, exchange_order: dict,
                           user_id: int, strategy_id: Optional[int], db) -> None:
        filled_qty = exchange_order.get("filled", 0)
        fill_price = exchange_order.get("price", db_order.price)
        if not filled_qty or not fill_price:
            return

        trade_id = f"trade_{uuid.uuid4().hex[:16]}"
        fee_info = exchange_order.get("fee", {})

        pnl = None
        pnl_percent = None
        fee_amount = fee_info.get("cost", 0) if isinstance(fee_info, dict) else 0
        if db_order.side == "sell":
            buy_position = db.query(Position).filter(
                Position.user_id == user_id,
                Position.symbol == db_order.symbol,
                Position.qty > 0,
            ).first()
            if buy_position:
                # B1: PNL 扣除手续费
                pnl = (fill_price - buy_position.price) * filled_qty - fee_amount
                pnl_percent = ((fill_price - buy_position.price) / buy_position.price * 100) if buy_position.price > 0 else 0
                # B2: 卖出时成本基准不变（FIFO/平均成本法），只减少数量
                buy_position.qty -= filled_qty
                if buy_position.qty <= 0.00000001:
                    db.delete(buy_position)
                else:
                    buy_position.value = buy_position.qty * buy_position.price
        elif db_order.side == "buy":
            position = db.query(Position).filter(
                Position.user_id == user_id,
                Position.symbol == db_order.symbol,
            ).first()
            if position:
                total_cost = position.price * position.qty + fill_price * filled_qty
                total_qty = position.qty + filled_qty
                position.price = total_cost / total_qty if total_qty > 0 else fill_price
                position.qty = total_qty
                position.value = position.qty * fill_price
            else:
                position = Position(
                    user_id=user_id,
                    strategy_id=strategy_id,
                    name=db_order.symbol.replace("USDT", ""),
                    symbol=db_order.symbol,
                    qty=filled_qty,
                    price=fill_price,
                    value=filled_qty * fill_price,
                )
                db.add(position)

        trade = Trade(
            trade_id=trade_id,
            order_id=db_order.id,
            symbol=db_order.symbol,
            side=db_order.side,
            quantity=filled_qty,
            price=fill_price,
            fee=fee_info.get("cost", 0) if isinstance(fee_info, dict) else 0,
            fee_currency=fee_info.get("currency", db_order.fee_currency),
            pnl=round(pnl, 2) if pnl is not None else None,
            pnl_percent=round(pnl_percent, 2) if pnl_percent is not None else None,
            strategy_id=strategy_id,
            timestamp=datetime.now(timezone.utc),
        )
        db.add(trade)
        db.commit()
        logger.info(f"成交记录 | {db_order.side} {filled_qty} {db_order.symbol} @ {fill_price} | PnL: {pnl}")


def get_order_service(exchange: Optional[str] = None) -> OrderService:
    """获取订单服务实例"""
    return OrderService(exchange)
