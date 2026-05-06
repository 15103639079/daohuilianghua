"""
策略 CRUD 操作
"""
from sqlalchemy.orm import Session
from app.models.strategy import Strategy
from app.schemas.strategy import StrategyCreate, StrategyUpdate


class StrategyRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, strategy_id: int) -> Strategy | None:
        return self.db.query(Strategy).filter(Strategy.id == strategy_id).first()

    def list_by_user(self, user_id: int) -> list[Strategy]:
        return self.db.query(Strategy).filter(Strategy.user_id == user_id).all()

    def create(self, strategy: StrategyCreate, user_id: int) -> Strategy:
        db_strategy = Strategy(
            user_id=user_id,
            name=strategy.name,
            type=strategy.type,
            symbol=strategy.symbol,
            params=strategy.params,
        )
        self.db.add(db_strategy)
        self.db.commit()
        self.db.refresh(db_strategy)
        return db_strategy

    def update(self, strategy: Strategy, updates: StrategyUpdate) -> Strategy:
        update_data = updates.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(strategy, key, value)
        self.db.commit()
        self.db.refresh(strategy)
        return strategy

    def delete(self, strategy: Strategy) -> None:
        self.db.delete(strategy)
        self.db.commit()
