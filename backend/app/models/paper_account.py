"""
模拟账户模型
"""
from sqlalchemy import Column, Integer, Float, DateTime, UniqueConstraint
from sqlalchemy.sql import func
from app.database.connection import Base


class PaperAccount(Base):
    """模拟账户表"""
    __tablename__ = "paper_accounts"
    __table_args__ = (
        UniqueConstraint('user_id', name='uq_paper_user'),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True, nullable=False, unique=True)
    initial_capital = Column(Float, nullable=False, default=100000.0)  # 初始资金
    current_cash = Column(Float, nullable=False, default=100000.0)     # 当前可用现金

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
