"""
数据服务入口 - 协调采集、存储、提供
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from logger import logger
from config import data_settings
from collector.binance_ws import BinanceWebSocketCollector
from provider.provider import DataProvider


class DataService:
    """
    数据服务 - 总协调器

    架构:
    ┌─────────────────┐     ┌──────────────┐     ┌──────────────┐
    │  WebSocket 采集  │────>│ DataProvider │────>│  DataStorage │
    │  (实时推送)      │     │  (缓存/分发)  │     │  (持久化)    │
    └─────────────────┘     └──────────────┘     └──────────────┘
                              │
                         ┌────▼─────┐
                         │ RestFetcher│
                         │(定时拉取) │
                         └──────────┘
    """

    def __init__(self):
        self.provider = DataProvider()
        self.collector: BinanceWebSocketCollector | None = None
        self._running = False

    async def start(self):
        """启动数据服务"""
        logger.info("=" * 50)
        logger.info("道量化 - 数据服务")
        logger.info("=" * 50)

        # 启动数据提供者
        await self.provider.start()

        # 设置 WebSocket 回调
        self.collector = BinanceWebSocketCollector(
            symbols=data_settings.DEFAULT_SYMBOLS,
            stream_types=["kline_1m", "kline_5m", "kline_1h", "ticker"],
        )

        # 注册数据回调
        self.collector.on("kline", self._on_kline)
        self.collector.on("ticker", self._on_ticker)
        self.collector.on("depth", self._on_depth)

        # 启动 WebSocket 采集
        asyncio.create_task(self.collector.run())

        # 初始化历史数据
        await self._load_initial_history()

        self._running = True
        logger.info("🚀 数据服务启动完成")

    async def stop(self):
        """停止数据服务"""
        self._running = False

        if self.collector:
            await self.collector.close()

        await self.provider.stop()

        logger.info("🛑 数据服务已停止")

    async def _on_kline(self, data: dict):
        """K 线数据回调"""
        await self.provider.push_data(data)

    async def _on_ticker(self, data: dict):
        """Ticker 数据回调"""
        await self.provider.push_data(data)

    async def _on_depth(self, data: dict):
        """深度数据回调"""
        await self.provider.push_data(data)

    async def _load_initial_history(self):
        """加载初始历史数据"""
        for symbol in data_settings.DEFAULT_SYMBOLS:
            logger.info(f"加载历史数据 | {symbol}")
            bars = await self.provider.load_history(symbol, "1m", days=1)
            logger.info(f"已加载 {len(bars)} 条 K 线 | {symbol}")

    def get_status(self) -> dict:
        """获取服务状态"""
        return {
            "running": self._running,
            "collector": self.collector.get_stats() if self.collector else None,
            "provider": self.provider.get_stats(),
        }


# 全局单例
data_service = DataService()


if __name__ == "__main__":
    async def main():
        service = DataService()
        try:
            await service.start()
            logger.info("数据服务运行中... (Ctrl+C 停止)")
            while True:
                await asyncio.sleep(10)
                status = service.get_status()
                logger.info(f"统计: {status}")
        except KeyboardInterrupt:
            logger.info("收到停止信号")
        finally:
            await service.stop()

    asyncio.run(main())
