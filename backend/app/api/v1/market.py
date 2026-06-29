"""
Market API - 实时行情数据
"""
from fastapi import APIRouter, Query, HTTPException
from app.services.market_service import (
    get_ticker_price,
    get_24hr_ticker,
    get_klines,
    get_exchange_info,
    get_market_overview,
)

router = APIRouter()


@router.get("/price")
async def api_get_price(symbol: str):
    """获取实时价格"""
    try:
        price = await get_ticker_price(symbol)
        if price is None:
            raise HTTPException(status_code=502, detail=f"获取 {symbol} 价格失败")
        return {"symbol": symbol, "price": price}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"行情服务异常: {e}")


@router.get("/ticker/24hr")
async def api_get_24hr_ticker(symbol: str):
    """获取24小时行情"""
    try:
        data = await get_24hr_ticker(symbol)
        if data is None:
            raise HTTPException(status_code=502, detail=f"获取 {symbol} 24h行情失败")
        return data
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"行情服务异常: {e}")


@router.get("/klines")
async def api_get_klines(
    symbol: str,
    interval: str = Query(default="1h"),
    limit: int = Query(default=100, ge=1, le=1000),
):
    """获取K线数据"""
    try:
        data = await get_klines(symbol, interval, limit)
        return {"symbol": symbol, "interval": interval, "data": data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"行情服务异常: {e}")


@router.get("/overview")
async def api_get_market_overview():
    """获取市场概览"""
    try:
        return {"markets": await get_market_overview()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"行情服务异常: {e}")


@router.get("/exchange-info")
async def api_get_exchange_info():
    """获取交易对信息"""
    try:
        return {"symbols": await get_exchange_info()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"行情服务异常: {e}")
