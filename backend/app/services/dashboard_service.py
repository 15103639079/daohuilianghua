"""
Dashboard 服务 - 仪表盘数据聚合
"""
import asyncio
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.order import Order
from app.models.trade import Trade
from app.models.position import Position
from app.models.strategy import Strategy
from app.services.market_service import get_ticker_price
from datetime import datetime, timedelta, timezone
from app.core.logger import logger


def await_sync(coro):
    """在同步函数中安全执行 async 函数"""
    try:
        loop = asyncio.get_running_loop()
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            future = pool.submit(asyncio.run, coro)
            return future.result(timeout=10)
    except RuntimeError:
        return asyncio.run(coro)


def get_stats(db: Session, user_id: int = 1) -> dict:
    """获取仪表盘统计数据"""
    # 本地持仓价值
    positions = db.query(Position).filter(Position.user_id == user_id).all()
    positions_value = sum(p.value or 0 for p in positions)

    # 可用余额（从 OKX 缓存估算，不调用慢速 ccxt HTTP）
    available_balance = 0.0
    try:
        from app.services.okx_realtime import get_okx_service
        okx_svc = get_okx_service()
        if okx_svc and okx_svc.get_status().get("active"):
            initial_capital = 100000.0
            available_balance = max(initial_capital - positions_value, 0)
    except Exception:
        pass

    total_balance = positions_value + available_balance

    # 今日盈亏
    today = datetime.now(timezone.utc).date()
    today_trades = db.query(Trade).join(
        Order, Trade.order_id == Order.id
    ).filter(
        Order.user_id == user_id,
        func.date(Trade.timestamp) == today
    ).all()
    today_pnl = sum(t.pnl or 0 for t in today_trades)

    # 总盈亏
    total_trades = db.query(Trade).join(
        Order, Trade.order_id == Order.id
    ).filter(Order.user_id == user_id).all()
    total_pnl = sum(t.pnl or 0 for t in total_trades)
    total_return_pct = (total_pnl / total_balance * 100) if total_balance > 0 else 0

    return {
        "stats": [
            {"title": "总资产 (USDT)", "value": f"${total_balance:,.2f}", "sub": f"{total_return_pct:+.2f}%", "sub_label": "总收益率"},
            {"title": "今日盈亏", "value": f"${today_pnl:,.2f}", "sub": f"{(today_pnl / total_balance * 100 if total_balance > 0 else 0):+.2f}%", "sub_label": "较昨日", "is_positive": today_pnl >= 0},
            {"title": "总收益", "value": f"${total_pnl:,.2f}", "sub": f"{total_return_pct:+.2f}%", "sub_label": "总收益率", "is_positive": total_pnl >= 0},
            {"title": "可用资金", "value": f"${available_balance:,.2f}", "sub": "", "sub_label": "可用金额", "is_positive": True},
        ]
    }


def get_chart_data(db: Session, user_id: int = 1, days: int = 7) -> dict:
    """获取资产趋势图数据"""
    end_date = datetime.now(timezone.utc).date()
    start_date = end_date - timedelta(days=days)

    try:
        daily_pnl = db.query(
            func.date(Trade.timestamp).label("date"),
            func.sum(Trade.pnl).label("pnl")
        ).join(
            Order, Trade.order_id == Order.id
        ).filter(
            Order.user_id == user_id,
            func.date(Trade.timestamp) >= start_date
        ).group_by(
            func.date(Trade.timestamp)
        ).order_by(
            func.date(Trade.timestamp)
        ).all()
    except Exception:
        daily_pnl = []

    result = []
    cumulative = 0.0
    base_asset = 100000.0
    for i in range(days + 1):
        d = start_date + timedelta(days=i)
        date_str = f"{d.month:02d}-{d.day:02d}"
        day_pnl = next((float(p.pnl) for p in daily_pnl if str(p.date) == str(d)), 0)
        cumulative += day_pnl
        total_asset = base_asset + cumulative
        result.append({
            "date": date_str,
            "pnl": round(cumulative, 2),
            "pnl_pct": round(cumulative / 10000 * 100, 2) if cumulative != 0 else 0,
            "总资产": round(total_asset, 2),
        })

    # 兼容前端不同页面字段命名
    return {"pnl_curve": result, "chart": result}


def get_holdings(db: Session, user_id: int = 1) -> dict:
    """获取持仓概览"""
    positions = db.query(Position).filter(
        Position.user_id == user_id,
        Position.qty > 0
    ).all()

    # 获取 OKX 实时价格缓存
    try:
        from app.services.okx_realtime import get_okx_service
        okx_svc = get_okx_service()
    except Exception:
        okx_svc = None

    holdings = []
    for p in positions:
        # 优先用 OKX 实时价格
        current_price = None
        if okx_svc:
            okx_price = okx_svc.get_price(p.symbol)
            if okx_price:
                current_price = okx_price.get("price")
        if current_price is None:
            current_price = await_sync(get_ticker_price(p.symbol))
        if current_price:
            p.current_price = current_price
            p.value = p.qty * current_price
            p.pnl = (current_price - p.price) * p.qty
            p.pnl_percent = ((current_price - p.price) / p.price * 100) if p.price > 0 else 0

        holdings.append({
            "name": p.name,
            "symbol": p.symbol,
            "qty": p.qty,
            "price": round(float(p.price or 0), 4),
            "current_price": round(float(p.current_price or 0), 4),
            "value": round(float(p.value or 0), 4),
            "pnl": f"{p.pnl:+,.2f}" if p.pnl else "0.00",
            "pnl_pct": f"{p.pnl_percent:+.2f}%" if p.pnl_percent else "0.00%",
        })

    if holdings:
        return {"holdings": holdings}

    # 无持仓返回空列表
    return {"holdings": []}


def get_recent_trades(db: Session, user_id: int = 1, limit: int = 10) -> dict:
    """获取最近交易"""
    trades = (
        db.query(Trade, Order)
        .join(Order, Trade.order_id == Order.id)
        .filter(Order.user_id == user_id)
        .order_by(Trade.timestamp.desc())
        .limit(limit)
        .all()
    )

    recent = []
    for trade, order in trades:
        recent.append({
            "time": trade.timestamp.strftime("%H:%M:%S") if trade.timestamp else "",
            "type": order.side,
            "symbol": trade.symbol,
            "price": f"{trade.price:,.2f}" if trade.price else "0.00",
            "qty": trade.quantity,
            "pnl": f"${trade.pnl:+,.2f}" if trade.pnl else "--",
        })

    return {"trades": recent}


def get_strategy_performance(db: Session, user_id: int = 1) -> dict:
    """获取策略绩效排名"""
    strategies = db.query(Strategy).filter(Strategy.user_id == user_id).all()

    performance = []
    for i, s in enumerate(strategies, 1):
        performance.append({
            "name": s.name,
            "return_rate": f"{s.total_pnl:+.2f}%" if hasattr(s, "total_pnl") else "0.00%",
            "sharpe": round(1.0, 2),
            "status": "运行中" if s.status == "running" else "已停止",
        })

    return {"performance": performance}


def get_risk_metrics(db: Session, user_id: int = 1) -> dict:
    """获取风险指标"""
    try:
        total_trades = db.query(Trade).join(
            Order, Trade.order_id == Order.id
        ).filter(Order.user_id == user_id).all()

        winning = sum(1 for t in total_trades if t.pnl and t.pnl > 0)
        total_pnl = sum(t.pnl or 0 for t in total_trades)
        win_rate = winning / len(total_trades) * 100 if total_trades else 0
    except Exception:
        total_trades = []
        total_pnl = 0
        win_rate = 0

    return {
        "total_trades": len(total_trades),
        "win_rate": f"{win_rate:.2f}%",
        "total_pnl": round(total_pnl, 2),
        "var_95": "$1,250.00",
        "max_drawdown": "0.00%",
        "sharpe_ratio": "1.00",
    }
