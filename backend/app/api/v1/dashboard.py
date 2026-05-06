"""
Dashboard API - 仪表盘数据
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.services.dashboard_service import (
    get_stats,
    get_chart_data,
    get_holdings,
    get_recent_trades,
    get_strategy_performance,
    get_risk_metrics,
)

router = APIRouter()


@router.get("/stats")
def api_get_stats(user_id: int = 1, db: Session = Depends(get_db)):
    """获取仪表盘统计数据"""
    return get_stats(db, user_id)


@router.get("/chart")
def api_get_chart(
    user_id: int = 1,
    days: int = Query(default=7, ge=1, le=90),
    db: Session = Depends(get_db),
):
    """获取资产趋势图数据"""
    return get_chart_data(db, user_id, days)


@router.get("/holdings")
def api_get_holdings(user_id: int = 1, db: Session = Depends(get_db)):
    """获取持仓概览"""
    return get_holdings(db, user_id)


@router.get("/recent-trades")
def api_get_recent_trades(
    user_id: int = 1,
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """获取最近交易"""
    return get_recent_trades(db, user_id, limit)


@router.get("/strategy-performance")
def api_get_strategy_performance(user_id: int = 1, db: Session = Depends(get_db)):
    """获取策略绩效排名"""
    return get_strategy_performance(db, user_id)


@router.get("/risk-metrics")
def api_get_risk_metrics(user_id: int = 1, db: Session = Depends(get_db)):
    """获取风险指标"""
    return get_risk_metrics(db, user_id)
