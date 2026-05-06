"""
Portfolio API - 资产管理
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database.connection import get_db
from app.models.position import Position
from app.models.trade import Trade
from app.models.order import Order
from app.services.market_service import get_ticker_price
from app.services.portfolio_service import PortfolioService
from datetime import datetime, timedelta

router = APIRouter()


@router.get("/assets")
def api_get_assets(user_id: int = 1, db: Session = Depends(get_db)):
    """获取资产概览"""
    positions = db.query(Position).filter(
        Position.user_id == user_id, Position.qty > 0
    ).all()

    # 更新持仓当前价格
    total_value = 0.0
    asset_list = []
    for p in positions:
        current_price = get_ticker_price(p.symbol)
        if current_price:
            p.current_price = current_price
            p.value = p.qty * current_price
            p.pnl = (current_price - p.price) * p.qty
            p.pnl_percent = ((current_price - p.price) / p.price * 100) if p.price > 0 else 0
        total_value += p.value or 0
        asset_list.append({
            "symbol": p.symbol,
            "name": p.name,
            "qty": p.qty,
            "price": p.price,
            "current_price": p.current_price or 0,
            "value": p.value or 0,
            "pnl": p.pnl or 0,
            "pnl_percent": p.pnl_percent or 0,
        })

    available_balance = 234567.89  # mock
    return {
        "total_balance": round(total_value + available_balance, 2),
        "available_balance": available_balance,
        "positions_value": round(total_value, 2),
        "assets": asset_list,
    }


@router.get("/distribution")
def api_get_distribution(user_id: int = 1, db: Session = Depends(get_db)):
    """获取资产分布"""
    positions = db.query(Position).filter(
        Position.user_id == user_id, Position.qty > 0
    ).all()

    total_value = 0.0
    distribution = []
    for p in positions:
        current_price = get_ticker_price(p.symbol)
        value = p.qty * current_price if current_price else 0
        total_value += value
        distribution.append({
            "name": p.name,
            "symbol": p.symbol,
            "value": round(value, 2),
        })

    available_balance = 234567.89
    total_value += available_balance
    distribution.append({
        "name": "USDT",
        "symbol": "USDT",
        "value": round(available_balance, 2),
    })

    # 计算百分比
    for d in distribution:
        d["percentage"] = round(d["value"] / total_value * 100, 2) if total_value > 0 else 0

    return {"distribution": distribution}


@router.get("/pnl")
def api_get_pnl(
    user_id: int = 1,
    days: int = Query(default=7, ge=1, le=90),
    db: Session = Depends(get_db),
):
    """获取盈亏曲线数据"""
    end_date = datetime.utcnow().date()
    start_date = end_date - timedelta(days=days)

    daily_pnl = db.query(
        func.date(Trade.timestamp).label("date"),
        func.sum(Trade.pnl).label("pnl"),
    ).join(
        Order, Trade.order_id == Order.id
    ).filter(
        Order.user_id == user_id,
        func.date(Trade.timestamp) >= start_date,
    ).group_by(
        func.date(Trade.timestamp)
    ).order_by(
        func.date(Trade.timestamp)
    ).all()

    result = []
    cumulative = 0.0
    for i in range(days + 1):
        d = start_date + timedelta(days=i)
        date_str = f"{d.month:02d}-{d.day:02d}"
        day_pnl = next((float(p.pnl) for p in daily_pnl if str(p.date) == str(d)), 0)
        cumulative += day_pnl
        result.append({
            "date": date_str,
            "pnl": round(cumulative, 2),
            "pnl_pct": round(cumulative / 800000 * 100, 2) if cumulative != 0 else 0,
        })

    return {"pnl_curve": result}
