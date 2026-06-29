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
from app.api.v1.user import get_current_user_dep

router = APIRouter()


@router.get("/stats")
def api_get_stats(db: Session = Depends(get_db), current_user=Depends(get_current_user_dep)):
    """获取仪表盘统计数据"""
    user_id = current_user.get("user_id", 1)
    return get_stats(db, user_id)


@router.get("/chart")
def api_get_chart(
    days: int = Query(default=7, ge=1, le=90),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user_dep),
):
    """获取资产趋势图数据"""
    user_id = current_user.get("user_id", 1)
    return get_chart_data(db, user_id, days)


@router.get("/holdings")
def api_get_holdings(db: Session = Depends(get_db), current_user=Depends(get_current_user_dep)):
    """获取持仓概览"""
    user_id = current_user.get("user_id", 1)
    return get_holdings(db, user_id)


@router.get("/recent-trades")
def api_get_recent_trades(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user_dep),
):
    """获取最近交易"""
    user_id = current_user.get("user_id", 1)
    return get_recent_trades(db, user_id, limit)


@router.get("/strategy-performance")
def api_get_strategy_performance(db: Session = Depends(get_db), current_user=Depends(get_current_user_dep)):
    """获取策略绩效排名"""
    user_id = current_user.get("user_id", 1)
    return get_strategy_performance(db, user_id)


@router.get("/risk-metrics")
def api_get_risk_metrics(db: Session = Depends(get_db), current_user=Depends(get_current_user_dep)):
    """获取风险指标"""
    user_id = current_user.get("user_id", 1)
    return get_risk_metrics(db, user_id)
