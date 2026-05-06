"""
交易记录 Schema
"""
from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class TradeInDB(BaseModel):
    id: int
    trade_id: str
    order_id: int
    symbol: str
    side: str
    quantity: float
    price: float
    fee: float
    fee_currency: Optional[str] = None
    pnl: Optional[float] = None
    pnl_percent: Optional[float] = None
    strategy_id: Optional[int] = None
    timestamp: datetime
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True
