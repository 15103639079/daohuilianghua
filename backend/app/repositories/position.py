"""
持仓 CRUD 操作
"""
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.position import Position


class PositionRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, position_id: int) -> Position | None:
        return self.db.query(Position).filter(Position.id == position_id).first()

    def list_by_user(self, user_id: int) -> list[Position]:
        return self.db.query(Position).filter(
            Position.user_id == user_id,
            Position.qty > 0
        ).all()

    def create_or_update(self, user_id: int, name: str, symbol: str, qty: float,
                         price: float, strategy_id: int | None = None) -> Position:
        # B3: 使用 with_for_update() 加锁，防止并发更新持仓
        existing = self.db.query(Position).filter(
            Position.user_id == user_id,
            Position.symbol == symbol
        ).with_for_update().first()

        if existing:
            if existing.qty + qty <= 0:
                # 清仓，删除记录
                self.db.delete(existing)
                self.db.commit()
                return None
            # B2 修复: 区分买入和卖出的成本计算
            if qty > 0:
                # 买入：更新加权平均成本
                total_cost = existing.price * existing.qty + price * qty
                new_qty = existing.qty + qty
                existing.price = total_cost / new_qty if new_qty else price
                existing.qty = new_qty
            else:
                # 卖出：成本单价不变，只减数量
                existing.qty += qty
                if existing.qty <= 0:
                    self.db.delete(existing)
                    self.db.commit()
                    return None
                existing.value = existing.qty * existing.price
            existing.updated_at = func.now()
            self.db.commit()
            self.db.refresh(existing)
            return existing
        else:
            new_pos = Position(
                user_id=user_id,
                name=name,
                symbol=symbol,
                qty=qty,
                price=price,
                strategy_id=strategy_id,
            )
            self.db.add(new_pos)
            self.db.commit()
            self.db.refresh(new_pos)
            return new_pos

    def delete(self, position: Position) -> None:
        self.db.delete(position)
        self.db.commit()
