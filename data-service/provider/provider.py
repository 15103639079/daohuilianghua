"""
数据提供者 - 统一数据访问接口
参考 freqtrade DataProvider + vnpy datafeed
"""
import asyncio
from datetime import datetime, timedelta
from typing import Optional
from collections import OrderedDict
from logger import logger
from config import data_settings
from models import BarData, TickData
from storage.store import DataStorage
from collector.rest_fetcher import RestFetcher


class DataProvider:
    """
    数据提供者 - 统一数据访问接口

    职责:
    - 提供实时 + 历史数据的统一查询接口
    - 管理数据缓存
    - 协调 WebSocket 采集和 REST 拉取
    """

    def __init__(self, storage: DataStorage | None = None, fetcher: RestFetcher | None = None):
        self.storage = storage or DataStorage()
        self.fetcher = fetcher or RestFetcher()

        # LRU 缓存 (参考 freqtrade __cached_pairs)
        # B13: 添加最大容量限制
        self._max_kline_cache = data_settings.CACHE_MAX_SIZE if hasattr(data_settings, 'CACHE_MAX_SIZE') else 100
        self._kline_cache: OrderedDict[str, tuple[list[BarData], datetime]] = OrderedDict()
        self._ticker_cache: dict[str, dict] = {}

        # 实时数据订阅
        self._subscribers: dict[str, list] = {}  # symbol -> callbacks

        # 后台任务
        self._refresh_task: asyncio.Task | None = None
        self._running = False

    async def start(self):
        """启动数据提供者"""
        self._running = True
        self._refresh_task = asyncio.create_task(self._periodic_refresh())
        logger.info("数据提供者已启动")

    async def stop(self):
        """停止数据提供者"""
        self._running = False
        if self._refresh_task:
            self._refresh_task.cancel()
            try:
                await self._refresh_task
            except asyncio.CancelledError:
                pass
        if self.fetcher:
            await self.fetcher.close()
        logger.info("数据提供者已停止")

    # ---- 实时数据 ----

    def subscribe(self, symbol: str, callback):
        """订阅实时行情"""
        if symbol not in self._subscribers:
            self._subscribers[symbol] = []
        self._subscribers[symbol].append(callback)

    def unsubscribe(self, symbol: str, callback):
        """取消订阅"""
        if symbol in self._subscribers:
            self._subscribers[symbol] = [
                c for c in self._subscribers[symbol] if c != callback
            ]

    async def push_data(self, data: dict):
        """推送实时数据到订阅者"""
        symbol = data.get("symbol", "")
        callbacks = self._subscribers.get(symbol, [])

        for cb in callbacks:
            try:
                if asyncio.iscoroutinefunction(cb):
                    await cb(data)
                else:
                    cb(data)
            except Exception as e:
                logger.error(f"数据推送异常 | {symbol} | 错误:{e}")

        # 更新 ticker 缓存
        if data.get("type") == "ticker":
            self._ticker_cache[symbol] = data
        elif data.get("type") == "kline" and data.get("is_closed"):
            bar = self._kline_to_bar(data)
            self.storage.save_bar(bar)

    # ---- 查询接口 ----

    def get_latest_price(self, symbol: str) -> float | None:
        """获取最新价格 (优先从缓存)"""
        ticker = self._ticker_cache.get(symbol)
        if ticker:
            return ticker.get("price")

        tick = self.storage.get_latest_tick(symbol)
        if tick:
            return tick.last_price

        return None

    def get_ohlcv(
        self,
        symbol: str,
        timeframe: str = "1m",
        limit: int = 100,
    ) -> list[BarData]:
        """
        获取 K 线数据 (优先缓存, 再查数据库)

        参考 freqtrade ohlcv() 方法
        """
        cache_key = f"{symbol}_{timeframe}"

        # 尝试从 LRU 缓存获取
        if cache_key in self._kline_cache:
            bars, cached_at = self._kline_cache[cache_key]
            age = (datetime.now() - cached_at).total_seconds()
            if age < data_settings.CACHE_TTL_SECONDS:
                # 将此项移到末尾 (LRU)
                self._kline_cache.move_to_end(cache_key)
                return bars[-limit:]

        # 从数据库获取
        bars = self.storage.get_bars(symbol, timeframe, limit=limit)

        if bars:
            # 更新缓存
            self._kline_cache[cache_key] = (bars, datetime.now())
            self._kline_cache.move_to_end(cache_key)
            # B13: LRU 驱逐
            while len(self._kline_cache) > self._max_kline_cache:
                self._kline_cache.popitem(last=False)

        return bars

    def _to_ccxt_symbol(self, symbol: str) -> str:
        """B14: 正确转换交易对为 ccxt 格式"""
        for quote in ["USDT", "USDC", "BUSD", "USD", "EUR", "BTC", "ETH"]:
            if symbol.endswith(quote):
                base = symbol[:len(symbol) - len(quote)]
                return f"{base}/{quote}"
        if len(symbol) > 4:
            return f"{symbol[:-4]}/{symbol[-4:]}"
        return symbol

    async def fetch_live_ohlcv(
        self,
        symbol: str,
        timeframe: str = "1m",
        limit: int = 500,
    ) -> list[BarData]:
        """
        从交易所实时拉取 K 线数据

        参考 freqtrade refresh() + ohlcv()
        """
        ccxt_symbol = self._to_ccxt_symbol(symbol)
        bars = await self.fetcher.fetch_ohlcv(ccxt_symbol, timeframe, limit)

        if bars:
            # 保存到存储
            self.storage.save_bars(bars)

            # 更新缓存
            cache_key = f"{symbol}_{timeframe}"
            self._kline_cache[cache_key] = (bars, datetime.now())

        return bars

    async def fetch_live_ticker(self, symbol: str) -> dict | None:
        """从交易所实时拉取 Ticker"""
        ccxt_symbol = self._to_ccxt_symbol(symbol)
        ticker = await self.fetcher.fetch_ticker(ccxt_symbol)

        if ticker:
            self._ticker_cache[symbol] = ticker

        return ticker

    async def fetch_orderbook(self, symbol: str, limit: int = 20) -> dict | None:
        """获取订单簿"""
        ccxt_symbol = self._to_ccxt_symbol(symbol)
        return await self.fetcher.fetch_orderbook(ccxt_symbol, limit)

    async def fetch_markets(self) -> list[dict]:
        """获取所有交易对"""
        return await self.fetcher.fetch_markets()

    async def fetch_recent_trades(self, symbol: str, limit: int = 100) -> list[dict]:
        """获取最近成交"""
        ccxt_symbol = f"{symbol[:len(symbol)-6]}/{symbol[-6:]}"
        return await self.fetcher.fetch_recent_trades(ccxt_symbol, limit)

    # ---- 历史数据加载 ----

    async def load_history(
        self,
        symbol: str,
        timeframe: str = "1m",
        days: int = 30,
    ) -> list[BarData]:
        """
        加载历史数据 (如果不足则从交易所拉取)

        参考 freqtrade historic_ohlcv()
        """
        # 先从数据库获取
        bars = self.storage.get_bars(symbol, timeframe, limit=10000)

        # 检查数据是否足够
        if bars:
            oldest = bars[0].datetime
            needed_start = datetime.now() - timedelta(days=days)
            if oldest <= needed_start and len(bars) >= 1000:
                return bars[-5000:]  # 数据足够

        # 数据不足, 从交易所拉取
        logger.info(f"历史数据不足, 从交易所拉取 | {symbol} {timeframe}")
        live_bars = await self.fetch_live_ohlcv(symbol, timeframe, limit=5000)
        return live_bars or bars

    # ---- 内部方法 ----

    async def _periodic_refresh(self):
        """定时刷新实时数据"""
        while self._running:
            try:
                for symbol in data_settings.DEFAULT_SYMBOLS:
                    ticker = await self.fetch_live_ticker(symbol)
                    if ticker:
                        await self.push_data(ticker)

                await asyncio.sleep(5)  # 每 5 秒刷新一次

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"定时刷新异常 | 错误:{e}")
                await asyncio.sleep(10)

    def _kline_to_bar(self, kline_data: dict) -> BarData:
        """将 WebSocket K 线数据转为 BarData"""
        return BarData(
            symbol=kline_data.get("symbol", ""),
            exchange="binance",
            datetime=kline_data.get("open_time", datetime.now()),
            interval=kline_data.get("interval", "1m"),
            open_price=kline_data.get("open", 0),
            high_price=kline_data.get("high", 0),
            low_price=kline_data.get("low", 0),
            close_price=kline_data.get("close", 0),
            volume=kline_data.get("volume", 0),
        )

    def get_stats(self) -> dict:
        """获取数据提供者统计"""
        return {
            "storage": self.storage.get_stats(),
            "cache_entries": len(self._kline_cache),
            "ticker_cache_size": len(self._ticker_cache),
            "subscribers": sum(len(v) for v in self._subscribers.values()),
        }


# 全局单例
data_provider = DataProvider()
