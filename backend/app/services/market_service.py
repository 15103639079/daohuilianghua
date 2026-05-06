"""
市场服务 - 通过 exchange_service 获取实时行情
"""
import asyncio
from typing import List, Optional
from app.core.logger import logger
from app.services.order_service import get_order_service


def _sync_request(coro):
    """在同步上下文执行异步请求"""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return asyncio.ensure_future(coro)


async def _get_service():
    return get_order_service()


def get_ticker_price(symbol: str) -> Optional[float]:
    """获取实时价格"""
    try:
        service = get_order_service()
        ticker = asyncio.run(service.exchange_service.get_ticker(symbol))
        return ticker.get("price") if ticker else None
    except Exception as e:
        logger.warning(f"获取价格失败 {symbol}: {e}")
        return None


def get_24hr_ticker(symbol: str) -> Optional[dict]:
    """获取24小时行情"""
    try:
        service = get_order_service()
        ticker = asyncio.run(service.exchange_service.get_ticker(symbol))
        if ticker is None:
            return None
        return {
            "symbol": ticker.get("symbol", symbol),
            "price": ticker.get("price"),
            "price_change_percent": ticker.get("price_change_percent", 0),
            "high_24h": ticker.get("high_24h"),
            "low_24h": ticker.get("low_24h"),
            "volume_24h": ticker.get("volume_24h"),
            "quote_volume_24h": ticker.get("quote_volume_24h"),
        }
    except Exception as e:
        logger.warning(f"获取24h行情失败 {symbol}: {e}")
        return None


def get_klines(symbol: str, interval: str = "1h", limit: int = 100) -> List[dict]:
    """获取K线数据"""
    try:
        service = get_order_service()
        return asyncio.run(service.exchange_service.fetch_ohlcv(symbol, interval, limit))
    except Exception as e:
        logger.warning(f"获取K线失败 {symbol}: {e}")
        return []


def get_exchange_info() -> List[dict]:
    """获取所有交易对"""
    try:
        service = get_order_service()
        markets = asyncio.run(service.exchange_service.get_markets())
        return markets[:50]
    except Exception as e:
        logger.warning(f"获取交易对失败: {e}")
        return []


def get_market_overview() -> List[dict]:
    """获取市场概览（热门交易对）"""
    hot_symbols = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT"]
    result = []
    for sym in hot_symbols:
        ticker = get_24hr_ticker(sym)
        if ticker:
            result.append(ticker)
    return result
