"""
交易记录 CRUD 操作
"""
from sqlalchemy.orm import Session
from app.models.trade import Trade
from app.models.order import Order
from app.schemas.trade import TradeInDB


class TradeRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, trade_id: int) -> Trade | None:
        return self.db.query(Trade).filter(Trade.id == trade_id).first()

    def get_by_trade_id(self, trade_id: str) -> Trade | None:
        return self.db.query(Trade).filter(Trade.trade_id == trade_id).first()

    def create(self, trade_data: dict) -> Trade:
        db_trade = Trade(**trade_data)
        self.db.add(db_trade)
        self.db.commit()
        self.db.refresh(db_trade)
        return db_trade

    def list_by_user(self, user_id: int, symbol: str | None = None, skip: int = 0, limit: int = 50) -> list[Trade]:
        query = (
            self.db.query(Trade)
            .join(Order, Trade.order_id == Order.id)
            .filter(Order.user_id == user_id)
        )
        if symbol:
            query = query.filter(Trade.symbol == symbol)
        return query.order_by(Trade.timestamp.desc()).offset(skip).limit(limit).all()

    def list_by_strategy(self, strategy_id: int, skip: int = 0, limit: int = 50) -> list[Trade]:
        return (
            self.db.query(Trade)
            .filter(Trade.strategy_id == strategy_id)
            .order_by(Trade.timestamp.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def get_pnl_stats(self, user_id: int) -> dict:
        """获取用户盈亏统计"""
        trades = (
            self.db.query(Trade)
            .join(Order, Trade.order_id == Order.id)
            .filter(Order.user_id == user_id)
            .all()
        )
        if not trades:
            return {"total_pnl": 0.0, "total_trades": 0, "win_rate": 0.0}

        total_pnl = sum(t.pnl or 0.0 for t in trades)
        winning = sum(1 for t in trades if t.pnl and t.pnl > 0)
        win_rate = winning / len(trades) * 100 if trades else 0

        return {
            "total_pnl": total_pnl,
            "total_trades": len(trades),
            "win_rate": round(win_rate, 2),
        }
