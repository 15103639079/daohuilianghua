"""
交易记录模型
"""
from sqlalchemy import Column, Integer, String, Float, DateTime
from sqlalchemy.sql import func
from app.database.connection import Base


class Trade(Base):
    """交易记录表"""
    __tablename__ = "trades"
    
    id = Column(Integer, primary_key=True, index=True)
    trade_id = Column(String(100), unique=True, index=True, nullable=False)  # 交易所交易ID
    order_id = Column(Integer, index=True, nullable=False)  # 关联订单
    
    symbol = Column(String(20), index=True, nullable=False)
    side = Column(String(10), nullable=False)  # buy/sell
    
    quantity = Column(Float, nullable=False)
    price = Column(Float, nullable=False)
    
    fee = Column(Float, default=0)
    fee_currency = Column(String(20), nullable=True)
    
    pnl = Column(Float, nullable=True)  # 该笔交易的盈亏
    pnl_percent = Column(Float, nullable=True)  # 盈亏百分比
    
    strategy_id = Column(Integer, nullable=True)  # 关联策略
    
    timestamp = Column(DateTime(timezone=True), nullable=False)  # 交易时间
    created_at = Column(DateTime(timezone=True), server_default=func.now())