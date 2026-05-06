"""
策略模型
"""
from sqlalchemy import Column, Integer, String, Float, JSON, Enum, DateTime, Boolean
from sqlalchemy.sql import func
from app.database.connection import Base


class Strategy(Base):
    """策略表"""
    __tablename__ = "strategies"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True, nullable=False)
    
    name = Column(String(100), nullable=False)
    type = Column(String(50), nullable=False)  # ma, grid, rsi, etc.
    symbol = Column(String(20), index=True, nullable=False)
    
    params = Column(JSON, nullable=False)  # 策略参数
    status = Column(
        Enum("running", "stopped", "paused", name="strategy_status"),
        default="stopped"
    )
    
    is_active = Column(Boolean, default=True)
    
    total_pnl = Column(Float, default=0)  # 总盈亏
    total_trades = Column(Integer, default=0)  # 总交易次数
    win_rate = Column(Float, default=0)  #胜率
    
    started_at = Column(DateTime(timezone=True), nullable=True)  # 启动时间
    stopped_at = Column(DateTime(timezone=True), nullable=True)  # 停止时间
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())