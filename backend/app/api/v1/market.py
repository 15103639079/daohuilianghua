"""
Market API - 实时行情数据
"""
from fastapi import APIRouter, Query
from app.services.market_service import (
    get_ticker_price,
    get_24hr_ticker,
    get_klines,
    get_exchange_info,
    get_market_overview,
)

router = APIRouter()


@router.get("/price")
def api_get_price(symbol: str):
    """获取实时价格"""
    price = get_ticker_price(symbol)
    if price is None:
        return {"error": f"获取 {symbol} 价格失败"}
    return {"symbol": symbol, "price": price}


@router.get("/ticker/24hr")
def api_get_24hr_ticker(symbol: str):
    """获取24小时行情"""
    data = get_24hr_ticker(symbol)
    if data is None:
        return {"error": f"获取 {symbol} 24h行情失败"}
    return data


@router.get("/klines")
def api_get_klines(
    symbol: str,
    interval: str = Query(default="1h"),
    limit: int = Query(default=100, ge=1, le=1000),
):
    """获取K线数据"""
    data = get_klines(symbol, interval, limit)
    return {"symbol": symbol, "interval": interval, "data": data}


@router.get("/overview")
def api_get_market_overview():
    """获取市场概览"""
    return {"markets": get_market_overview()}


@router.get("/exchange-info")
def api_get_exchange_info():
    """获取交易对信息"""
    return {"symbols": get_exchange_info()}
