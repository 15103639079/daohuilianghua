"""
订单 Schema
"""
from pydantic import BaseModel, field_validator
from typing import Optional
from datetime import datetime


class OrderCreate(BaseModel):
    symbol: str
    side: str  # buy/sell
    type: str  # market/limit
    quantity: float
    price: Optional[float] = None
    strategy_id: Optional[int] = None

    @field_validator("quantity")
    @classmethod
    def quantity_must_be_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("交易数量必须大于 0")
        return v


class OrderUpdate(BaseModel):
    status: Optional[str] = None
    filled_quantity: Optional[float] = None
    avg_price: Optional[float] = None


class OrderInDB(BaseModel):
    id: int
    order_id: str
    user_id: int
    strategy_id: Optional[int] = None
    symbol: str
    side: str
    type: str
    quantity: float
    price: Optional[float]
    filled_quantity: float
    avg_price: Optional[float]
    status: str
    fee: float
    fee_currency: Optional[str]
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    filled_at: Optional[datetime] = None

    class Config:
        from_attributes = True
