"""
市场服务 - 通过 exchange_service 获取实时行情
支持从本地 SQLite 历史数据库读取数据 (环境变量 HISTORICAL_DB_PATH)
"""
import asyncio
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional
from app.core.logger import logger
from app.services.order_service import get_order_service

# 本地历史数据库路径 (可选): 在 .env 中设置 HISTORICAL_DB_PATH
_HISTORICAL_DB_PATH = os.environ.get(
    "HISTORICAL_DB_PATH",
    "/Volumes/机械硬盘/daohui-data/database/daohuilianghua.db",
)


def _historical_db_exists() -> bool:
    return _HISTORICAL_DB_PATH and Path(_HISTORICAL_DB_PATH).exists()


def _get_historical_klines(symbol: str, interval: str = "1h", limit: int = 100) -> List[dict]:
    """从本地 SQLite 历史数据库读取 K 线数据"""
    if not _historical_db_exists():
        return []
    try:
        with sqlite3.connect(_HISTORICAL_DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT symbol, datetime, interval, open_price, high_price,
                          low_price, close_price, volume, turnover, open_interest
                   FROM bars
                   WHERE symbol = ? AND interval = ?
                   ORDER BY datetime DESC
                   LIMIT ?""",
                (symbol, interval, limit),
            ).fetchall()
        bars = []
        for r in rows:
            bars.append({
                "timestamp": r["datetime"],
                "open": r["open_price"],
                "high": r["high_price"],
                "low": r["low_price"],
                "close": r["close_price"],
                "volume": r["volume"],
            })
        bars.reverse()  # 按时间升序
        return bars
    except Exception as e:
        logger.warning(f"读取历史数据库失败: {e}")
        return []


def _get_historical_latest_price(symbol: str) -> Optional[float]:
    """从本地历史数据库获取最新收盘价"""
    if not _historical_db_exists():
        return None
    try:
        with sqlite3.connect(_HISTORICAL_DB_PATH) as conn:
            row = conn.execute(
                "SELECT close_price FROM bars WHERE symbol = ? ORDER BY datetime DESC LIMIT 1",
                (symbol,),
            ).fetchone()
        return row["close_price"] if row else None
    except Exception:
        return None




async def _get_ticker_from_exchange(symbol: str) -> Optional[dict]:
    """从交易所获取行情（async）"""
    try:
        service = get_order_service()
        if service.exchange_service:
            return await service.exchange_service.get_ticker(symbol)
    except Exception:
        pass
    return None


async def _get_ohlcv_from_exchange(symbol: str, interval: str = "1h", limit: int = 100) -> List[dict]:
    """从交易所获取 K 线（async）"""
    try:
        service = get_order_service()
        if service.exchange_service:
            return await service.exchange_service.fetch_ohlcv(symbol, interval, limit)
    except Exception:
        pass
    return []


async def _get_markets_from_exchange() -> List[dict]:
    """从交易所获取交易对列表（async）"""
    try:
        service = get_order_service()
        if service.exchange_service:
            return await service.exchange_service.get_markets()
    except Exception:
        pass
    return []


async def get_ticker_price(symbol: str) -> Optional[float]:
    """获取实时价格 (优先 OKX WebSocket 实时缓存 > exchange_service > 本地历史数据库)"""
    try:
        # 1. OKX WebSocket 实时缓存
        from app.services.okx_realtime import get_okx_service
        okx_svc = get_okx_service()
        okx_price = okx_svc.get_price(symbol)
        if okx_price and okx_price.get("price", 0) > 0:
            return okx_price["price"]

        # 2. exchange_service
        ticker = await _get_ticker_from_exchange(symbol)
        if ticker and ticker.get("price"):
            return ticker.get("price")

        # 3. 本地历史数据库
        hist_price = _get_historical_latest_price(symbol)
        if hist_price is not None:
            return hist_price

        # OKX/exchange 均无数据
        return None
    except Exception as e:
        logger.warning(f"获取价格失败 {symbol}: {e}")
        return None


async def get_24hr_ticker(symbol: str) -> Optional[dict]:
    """获取24小时行情 (优先 OKX WebSocket 实时缓存 > exchange_service > 本地历史数据库)"""
    try:
        # 1. OKX WebSocket 实时缓存
        from app.services.okx_realtime import get_okx_service
        okx_svc = get_okx_service()
        okx_price = okx_svc.get_price(symbol)
        if okx_price and okx_price.get("price", 0) > 0:
            return {
                "symbol": symbol,
                "price": okx_price["price"],
                "price_change_percent": okx_price.get("price_change_pct", 0),
                "high_24h": okx_price.get("high_24h", 0),
                "low_24h": okx_price.get("low_24h", 0),
                "volume_24h": okx_price.get("volume_24h", 0),
                "quote_volume_24h": okx_price.get("quote_volume_24h", 0),
                "bid": okx_price.get("bid", 0),
                "ask": okx_price.get("ask", 0),
            }

        # 2. exchange_service
        ticker = await _get_ticker_from_exchange(symbol)
        if ticker is not None:
            return {
                "symbol": ticker.get("symbol", symbol),
                "price": ticker.get("price"),
                "price_change_percent": ticker.get("price_change_percent", 0),
                "high_24h": ticker.get("high_24h"),
                "low_24h": ticker.get("low_24h"),
                "volume_24h": ticker.get("volume_24h"),
                "quote_volume_24h": ticker.get("quote_volume_24h"),
            }

        # 尝试本地历史数据库
        if _historical_db_exists():
            try:
                bars = _get_historical_klines(symbol, "1h", limit=25)
                if bars:
                    latest = bars[-1]
                    recent = bars[-24:]
                    prices = [b["close"] for b in recent]
                    highs = [b["high"] for b in recent]
                    lows = [b["low"] for b in recent]
                    vols = [b["volume"] for b in recent]
                    return {
                        "symbol": symbol,
                        "price": latest["close"],
                        "price_change_percent": round(
                            (prices[-1] - prices[0]) / prices[0] * 100, 2
                        ) if len(prices) > 1 else 0,
                        "high_24h": max(highs),
                        "low_24h": min(lows),
                        "volume_24h": sum(vols),
                        "quote_volume_24h": sum(v * p for v, p in zip(vols, prices)),
                    }
            except Exception:
                pass

        # OKX/exchange 均无数据
        return None
    except Exception as e:
        logger.warning(f"获取24h行情失败 {symbol}: {e}")
        return None


async def get_klines(symbol: str, interval: str = "1h", limit: int = 100) -> List[dict]:
    """获取K线数据 (优先 exchange_service > 本地历史数据库)"""
    try:
        ohlcv = await _get_ohlcv_from_exchange(symbol, interval, limit)
        if ohlcv:
            return ohlcv

        # 尝试本地历史数据库
        hist_bars = _get_historical_klines(symbol, interval, limit)
        if hist_bars:
            return hist_bars

        # 无历史数据，返回空
        return []
    except Exception as e:
        logger.warning(f"获取K线失败 {symbol}: {e}")
        return []


async def get_exchange_info() -> List[dict]:
    """获取所有交易对"""
    try:
        markets = await _get_markets_from_exchange()
        if markets:
            return markets[:50]
        return []
    except Exception as e:
        logger.warning(f"获取交易对失败: {e}")
        return []


async def get_market_overview() -> List[dict]:
    """获取市场概览（热门交易对）—— 仅使用 OKX WebSocket 实时缓存"""
    from app.services.okx_realtime import get_okx_service
    okx_svc = get_okx_service()
    hot_symbols = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT"]
    result = []
    for sym in hot_symbols:
        okx_price = okx_svc.get_price(sym)
        if okx_price and okx_price.get("price", 0) > 0:
            result.append({
                "symbol": sym,
                "price": okx_price["price"],
                "price_change_percent": okx_price.get("price_change_pct", 0),
                "high_24h": okx_price.get("high_24h", 0),
                "low_24h": okx_price.get("low_24h", 0),
                "volume_24h": okx_price.get("volume_24h", 0),
            })
    return result
