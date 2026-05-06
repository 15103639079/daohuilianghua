"""
账户相关 API - 对接真实交易所
"""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta

from app.database.connection import get_db
from app.repositories.trade import TradeRepository
from app.services.order_service import get_order_service, OrderService

router = APIRouter()


def get_order_service_instance() -> OrderService:
    return get_order_service()


@router.get("/balance")
async def get_balance():
    """查询账户余额（真实交易所）"""
    service = get_order_service_instance()
    balance = await service.get_balance()
    return balance


@router.get("/history")
async def get_trade_history(limit: int = 50, symbol: Optional[str] = None,
                            db: Session = Depends(get_db), user_id: int = 1):
    """查询交易历史（真实交易所）"""
    service = get_order_service_instance()
    trades = await service.get_trades(symbol, limit)
    return {"trades": trades}


@router.get("/pnl/daily")
async def get_daily_pnl(db: Session = Depends(get_db), user_id: int = 1):
    """查询每日盈亏（本地数据库统计）"""
    repo = TradeRepository(db)
    stats = repo.get_pnl_stats(user_id)
    return {
        "total_pnl": stats.get("total_pnl", 0),
        "total_trades": stats.get("total_trades", 0),
        "win_rate": stats.get("win_rate", 0),
    }


@router.get("/pnl/history")
async def get_pnl_history(days: int = 30, db: Session = Depends(get_db), user_id: int = 1):
    """查询盈亏历史（本地数据库）"""
    repo = TradeRepository(db)
    end_date = datetime.utcnow().date()
    start_date = end_date - timedelta(days=days)

    try:
        daily_pnl = db.query(
            Trade.timestamp,
            Trade.pnl,
        ).filter(
            Trade.timestamp >= start_date,
        ).order_by(Trade.timestamp).all()

        # 按日期聚合
        daily_map = {}
        for trade in daily_pnl:
            date_str = str(trade.timestamp.date())
            if date_str not in daily_map:
                daily_map[date_str] = 0
            if trade.pnl is not None:
                daily_map[date_str] += trade.pnl

        result = []
        cumulative = 0.0
        for i in range(days + 1):
            d = start_date + timedelta(days=i)
            date_str = str(d)
            day_pnl = daily_map.get(date_str, 0)
            cumulative += day_pnl
            result.append({
                "date": f"{d.month:02d}-{d.day:02d}",
                "daily_pnl": round(day_pnl, 2),
                "cumulative_pnl": round(cumulative, 2),
            })

        return {"history": result, "total_pnl": round(cumulative, 2)}
    except Exception as e:
        return {"history": [], "error": str(e)}
