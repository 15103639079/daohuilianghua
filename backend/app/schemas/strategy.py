"""
策略 Schema
"""
from pydantic import BaseModel
from typing import Optional, Any
from datetime import datetime


class StrategyCreate(BaseModel):
    name: str
    type: str
    symbol: str
    params: dict


class StrategyUpdate(BaseModel):
    name: Optional[str] = None
    params: Optional[dict] = None
    status: Optional[str] = None
    is_active: Optional[bool] = None


class StrategyInDB(BaseModel):
    id: int
    user_id: int
    name: str
    type: str
    symbol: str
    params: dict
    status: str
    is_active: bool
    total_pnl: float
    total_trades: int
    win_rate: float
    started_at: Optional[datetime] = None
    stopped_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
