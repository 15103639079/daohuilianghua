"""
订单模型
"""
from sqlalchemy import Column, Integer, String, Float, Enum, DateTime
from sqlalchemy.sql import func
from app.database.connection import Base


class Order(Base):
    """订单表"""
    __tablename__ = "orders"
    
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(String(100), unique=True, index=True, nullable=False)  # 交易所订单ID
    user_id = Column(Integer, index=True, nullable=False)
    strategy_id = Column(Integer, index=True, nullable=True)  # 关联策略
    
    symbol = Column(String(20), index=True, nullable=False)  # BTCUSDT
    side = Column(Enum("buy", "sell", name="order_side"), nullable=False)
    type = Column(Enum("market", "limit", name="order_type"), nullable=False)
    
    quantity = Column(Float, nullable=False)
    price = Column(Float, nullable=True)  # 限价单价格
    filled_quantity = Column(Float, default=0)  # 已成交数量
    avg_price = Column(Float, nullable=True)  # 成交均价
    
    status = Column(
        Enum("pending", "filled", "cancelled", "partial", name="order_status"),
        default="pending"
    )
    
    fee = Column(Float, default=0)  # 手续费
    fee_currency = Column(String(20), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    filled_at = Column(DateTime(timezone=True), nullable=True)