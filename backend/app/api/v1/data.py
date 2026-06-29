"""
数据服务相关 API
"""
from fastapi import APIRouter, HTTPException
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
    raise HTTPException(status_code=503, detail="数据服务不可用")


@router.get("/price/{symbol}")
async def get_price(symbol: str):
    """获取实时价格"""
    ds = _get_data_service()
    if ds:
        try:
            price = ds.provider.get_latest_price(symbol)
            return {"symbol": symbol, "price": price}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"获取价格失败: {e}")
    raise HTTPException(status_code=503, detail="数据服务不可用")


@router.get("/klines/{symbol}")
async def get_klines(
    symbol: str,
    timeframe: str = "1m",
    limit: int = 100,
):
    """获取 K 线数据"""
    ds = _get_data_service()
    if ds:
        try:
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
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"获取K线失败: {e}")
    raise HTTPException(status_code=503, detail="数据服务不可用")


@router.get("/markets")
async def get_markets():
    """获取所有交易对"""
    ds = _get_data_service()
    if ds:
        try:
            return await ds.provider.fetch_markets()
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"获取交易对失败: {e}")
    raise HTTPException(status_code=503, detail="数据服务不可用")


@router.get("/overview")
async def get_storage_overview():
    """获取存储概览"""
    ds = _get_data_service()
    if ds:
        try:
            return ds.provider.storage.get_bar_overview()
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"获取存储概览失败: {e}")
    raise HTTPException(status_code=503, detail="数据服务不可用")
