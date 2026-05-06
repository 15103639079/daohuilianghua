"""
数据服务相关 API
"""
from fastapi import APIRouter
from app.core.logger import logger

router = APIRouter()

# 惰性加载数据服务
_data_service = None


def _get_data_service():
    global _data_service
    if _data_service is None:
        try:
            import sys
            import os
            ds_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "data-service")
            if ds_path not in sys.path:
                sys.path.insert(0, ds_path)
            from main import DataService
            _data_service = DataService()
        except ImportError:
            logger.warning("数据服务未找到")
            return None
    return _data_service


@router.get("/status")
async def get_data_status():
    """获取数据服务状态"""
    ds = _get_data_service()
    if ds:
        return ds.get_status()
    return {"status": "data service not available"}


@router.get("/price/{symbol}")
async def get_price(symbol: str):
    """获取实时价格"""
    ds = _get_data_service()
    if ds:
        price = ds.provider.get_latest_price(symbol)
        return {"symbol": symbol, "price": price}

    # 如果没有数据服务, 返回占位
    return {"symbol": symbol, "price": None}


@router.get("/klines/{symbol}")
async def get_klines(
    symbol: str,
    timeframe: str = "1m",
    limit: int = 100,
):
    """获取 K 线数据"""
    ds = _get_data_service()
    if ds:
        bars = ds.provider.get_ohlcv(symbol, timeframe, limit)
        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "klines": [
                {
                    "datetime": b.datetime.isoformat(),
                    "open": b.open_price,
                    "high": b.high_price,
                    "low": b.low_price,
                    "close": b.close_price,
                    "volume": b.volume,
                }
                for b in bars
            ],
        }
    return {"symbol": symbol, "klines": []}


@router.get("/markets")
async def get_markets():
    """获取所有交易对"""
    ds = _get_data_service()
    if ds:
        return await ds.provider.fetch_markets()
    return []


@router.get("/overview")
async def get_storage_overview():
    """获取存储概览"""
    ds = _get_data_service()
    if ds:
        return ds.provider.storage.get_bar_overview()
    return []
