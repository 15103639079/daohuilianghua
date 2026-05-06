"""
订单 CRUD 操作
"""
from sqlalchemy.orm import Session
from app.models.order import Order
from app.schemas.order import OrderCreate, OrderUpdate


class OrderRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, order_id: int) -> Order | None:
        return self.db.query(Order).filter(Order.id == order_id).first()

    def get_by_order_id(self, order_id: str) -> Order | None:
        return self.db.query(Order).filter(Order.order_id == order_id).first()

    def create(self, order: OrderCreate, user_id: int, order_id: str) -> Order:
        db_order = Order(
            order_id=order_id,
            user_id=user_id,
            symbol=order.symbol,
            side=order.side,
            type=order.type,
            quantity=order.quantity,
            price=order.price,
            strategy_id=order.strategy_id,
        )
        self.db.add(db_order)
        self.db.commit()
        self.db.refresh(db_order)
        return db_order

    def update(self, order: Order, updates: OrderUpdate) -> Order:
        update_data = updates.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(order, key, value)
        self.db.commit()
        self.db.refresh(order)
        return order

    def list_by_user(self, user_id: int, symbol: str | None = None, skip: int = 0, limit: int = 50) -> list[Order]:
        query = self.db.query(Order).filter(Order.user_id == user_id)
        if symbol:
            query = query.filter(Order.symbol == symbol)
        return query.order_by(Order.created_at.desc()).offset(skip).limit(limit).all()

    def list_by_strategy(self, strategy_id: int, skip: int = 0, limit: int = 50) -> list[Order]:
        return (
            self.db.query(Order)
            .filter(Order.strategy_id == strategy_id)
            .order_by(Order.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
