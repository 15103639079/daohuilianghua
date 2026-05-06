"""
持仓 Schema
"""
from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class PositionInDB(BaseModel):
    id: int
    user_id: int
    strategy_id: Optional[int] = None
    name: str
    symbol: str
    qty: float
    price: float
    current_price: float
    value: float
    pnl: float
    pnl_percent: float
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
