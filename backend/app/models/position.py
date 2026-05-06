"""
持仓模型
"""
from sqlalchemy import Column, Integer, String, Float, DateTime
from sqlalchemy.sql import func
from app.database.connection import Base


class Position(Base):
    """持仓表"""
    __tablename__ = "positions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True, nullable=False)
    strategy_id = Column(Integer, index=True, nullable=True)

    name = Column(String(50), nullable=False)  # BTC, ETH 等
    symbol = Column(String(20), index=True, nullable=False)  # BTCUSDT

    qty = Column(Float, nullable=False)  # 持仓数量
    price = Column(Float, nullable=False)  # 成本价
    current_price = Column(Float, default=0)  # 当前价格
    value = Column(Float, default=0)  # 持仓市值

    pnl = Column(Float, default=0)  # 浮动盈亏
    pnl_percent = Column(Float, default=0)  # 盈亏百分比

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
