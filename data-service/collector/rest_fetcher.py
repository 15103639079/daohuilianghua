"""
REST API 数据获取器 - 参考 ccxt + freqtrade exchange
"""
import asyncio
import time
from typing import Optional
import ccxt.async_support as ccxt
from datetime import datetime, timedelta
from logger import logger
from config import data_settings
from models import BarData, TickData


class RestFetcher:
    """
    REST API 数据获取器

    职责:
    - 获取历史 K 线数据
    - 获取实时 Ticker
    - 获取市场深度
    - 获取交易对信息
    """

    def __init__(self, exchange: str = "binance"):
        self.exchange_name = exchange
        self.exchange = self._create_exchange()
        self._last_request_time = 0

    def _create_exchange(self) -> ccxt.Exchange:
        """创建交易所实例"""
        exchange_class = getattr(ccxt, self.exchange_name)
        config = {
            "enableRateLimit": True,
            "options": {"defaultType": "spot"},
        }

        if data_settings.TESTNET:
            config["options"]["testnet"] = True

        return exchange_class(config)

    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str = "1m",
        limit: int = 500,
        since: datetime | None = None,
    ) -> list[BarData]:
        """
        获取 K 线数据

        Args:
            symbol: 交易对 "BTC/USDT"
            timeframe: 时间框架 "1m", "5m", "1h", "4h", "1d"
            limit: 获取条数
            since: 起始时间

        Returns:
            K 线数据列表
        """
        try:
            params = {}
            if since:
                since_ms = int(since.timestamp() * 1000)
                ohlcv = await self.exchange.fetch_ohlcv(symbol, timeframe, since_ms, limit)
            else:
                ohlcv = await self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)

            bars = []
            for candle in ohlcv:
                bar = BarData(
                    symbol=symbol.replace("/", ""),
                    exchange=self.exchange_name,
                    datetime=datetime.fromtimestamp(candle[0] / 1000),
                    interval=timeframe,
                    open_price=candle[1],
                    high_price=candle[2],
                    low_price=candle[3],
                    close_price=candle[4],
                    volume=candle[5],
                )
                bars.append(bar)

            return bars

        except Exception as e:
            logger.error(f"获取 K 线失败 | {symbol} {timeframe} | 错误:{e}")
            return []

    async def fetch_ticker(self, symbol: str) -> dict | None:
        """获取实时 Ticker"""
        try:
            ticker = await self.exchange.fetch_ticker(symbol)
            return {
                "symbol": symbol.replace("/", ""),
                "last": ticker.get("last", 0),
                "bid": ticker.get("bid", 0),
                "ask": ticker.get("ask", 0),
                "high": ticker.get("high", 0),
                "low": ticker.get("low", 0),
                "volume": ticker.get("baseVolume", 0),
                "quote_volume": ticker.get("quoteVolume", 0),
                "change": ticker.get("change", 0),
                "percentage": ticker.get("percentage", 0),
                "timestamp": datetime.now(),
            }
        except Exception as e:
            logger.error(f"获取 Ticker 失败 | {symbol} | 错误:{e}")
            return None

    async def fetch_orderbook(self, symbol: str, limit: int = 20) -> dict | None:
        """获取订单簿"""
        try:
            book = await self.exchange.fetch_order_book(symbol, limit)
            return {
                "symbol": symbol.replace("/", ""),
                "bids": book.get("bids", [])[:limit],
                "asks": book.get("asks", [])[:limit],
                "timestamp": datetime.now(),
            }
        except Exception as e:
            logger.error(f"获取订单簿失败 | {symbol} | 错误:{e}")
            return None

    async def fetch_markets(self) -> list[dict]:
        """获取所有交易对信息"""
        try:
            markets = await self.exchange.load_markets()
            result = []
            for symbol, info in markets.items():
                result.append({
                    "symbol": symbol.replace("/", ""),
                    "base": info.get("base", ""),
                    "quote": info.get("quote", ""),
                    "active": info.get("active", False),
                    "type": info.get("type", "spot"),
                    "precision": info.get("precision", {}),
                    "limits": info.get("limits", {}),
                })
            return result
        except Exception as e:
            logger.error(f"获取交易对信息失败 | 错误:{e}")
            return []

    async def fetch_recent_trades(self, symbol: str, limit: int = 500) -> list[dict]:
        """获取最近成交"""
        try:
            trades = await self.exchange.fetch_trades(symbol, limit=limit)
            result = []
            for t in trades:
                result.append({
                    "symbol": symbol.replace("/", ""),
                    "price": t.get("price", 0),
                    "amount": t.get("amount", 0),
                    "side": t.get("side", ""),
                    "timestamp": datetime.fromtimestamp(t.get("timestamp", 0) / 1000),
                })
            return result
        except Exception as e:
            logger.error(f"获取成交数据失败 | {symbol} | 错误:{e}")
            return []

    async def close(self):
        """关闭连接"""
        await self.exchange.close()
