"""
币安 WebSocket 行情采集器 - 增强版
支持: K线 / Ticker / 深度
"""
import asyncio
import json
import time
from typing import Callable, Awaitable
from datetime import datetime
from websockets import connect, ConnectionClosed
from logger import logger
from config import data_settings


class BinanceWebSocketCollector:
    """
    币安 WebSocket 实时行情采集器

    参考:
    - 原有 websocket_binance.py 的基础结构
    - 增加自动重连、心跳保活、多流合并
    """

    WS_URL = "wss://stream.binance.com:9443/stream"
    WS_TESTNET_URL = "wss://testnet.binance.vision/stream"

    def __init__(self, symbols: list[str], stream_types: list[str] | None = None):
        """
        Args:
            symbols: 交易对列表 ["BTCUSDT", "ETHUSDT"]
            stream_types: 流类型 ["kline_1m", "kline_5m", "ticker", "depth20"]
        """
        self.symbols = [s.lower() for s in symbols]
        self.stream_types = stream_types or ["kline_1m", "ticker", "depth20"]
        self.ws = None
        self._active = False
        self._reconnect_count = 0

        # 回调函数: 类型 -> 处理器列表
        self._handlers: dict[str, list[Callable]] = {
            "kline": [],
            "ticker": [],
            "depth": [],
            "trade": [],
        }

        # 统计
        self.messages_received = 0
        self.errors = 0
        self.last_message_time: datetime | None = None

    def on(self, event_type: str, handler: Callable[[dict], Awaitable[None]]):
        """注册事件处理器"""
        if event_type in self._handlers:
            self._handlers[event_type].append(handler)

    def _build_stream_names(self) -> list[str]:
        """构建 WebSocket 流名称"""
        names = []
        for symbol in self.symbols:
            for st in self.stream_types:
                names.append(f"{symbol}@{st}")
        return names

    def _get_ws_url(self) -> str:
        """获取 WebSocket URL"""
        if data_settings.TESTNET:
            return self.WS_TESTNET_URL
        return self.WS_URL

    async def connect(self):
        """连接 WebSocket"""
        stream_names = self._build_stream_names()
        url = self._get_ws_url()

        try:
            self.ws = await connect(url)
            # 发送订阅消息
            subscribe_msg = {
                "method": "SUBSCRIBE",
                "params": stream_names,
                "id": 1
            }
            await self.ws.send(json.dumps(subscribe_msg))

            self._active = True
            self._reconnect_count = 0
            logger.info(f"WebSocket 已连接 | 流:{len(stream_names)}个 | 交易对:{self.symbols}")
        except Exception as e:
            logger.error(f"WebSocket 连接失败 | 错误:{e}")
            raise

    async def disconnect(self):
        """断开连接"""
        self._active = False
        if self.ws:
            await self.ws.close()
            self.ws = None
        logger.info("WebSocket 已断开")

    async def run(self):
        """主循环 - 带自动重连"""
        while True:
            try:
                if not self.ws or not self._active:
                    await self.connect()

                await self._receive_loop()

            except ConnectionClosed as e:
                self._active = False
                self.errors += 1
                logger.warning(f"WebSocket 连接断开 | 代码:{e.code} | 原因:{e.reason}")
                await self._reconnect()

            except Exception as e:
                self.errors += 1
                logger.error(f"WebSocket 异常 | 错误:{e}")
                await self._reconnect()

    async def _receive_loop(self):
        """接收消息循环"""
        async for message in self.ws:
            if not self._active:
                break

            try:
                data = json.loads(message)
                self.messages_received += 1
                self.last_message_time = datetime.now()

                await self._dispatch(data)

            except json.JSONDecodeError:
                logger.warning(f"无效 JSON: {message[:100]}")
            except Exception as e:
                self.errors += 1
                logger.error(f"消息处理异常 | 错误:{e}")

    async def _dispatch(self, data: dict):
        """分发数据到处理器"""
        stream = data.get("stream", "")
        payload = data.get("data", {})

        if "kline" in stream:
            parsed = self._parse_kline(payload)
            for handler in self._handlers["kline"]:
                await handler(parsed)

        elif "ticker" in stream:
            parsed = self._parse_ticker(payload)
            for handler in self._handlers["ticker"]:
                await handler(parsed)

        elif "depth" in stream:
            parsed = self._parse_depth(payload)
            for handler in self._handlers["depth"]:
                await handler(parsed)

    def _parse_kline(self, data: dict) -> dict:
        """解析 K 线数据"""
        k = data.get("k", {})
        return {
            "type": "kline",
            "symbol": k.get("s", "").upper(),
            "interval": k.get("i", "1m"),
            "open_time": datetime.fromtimestamp(k.get("t", 0) / 1000),
            "close_time": datetime.fromtimestamp(k.get("T", 0) / 1000),
            "open": float(k.get("o", 0)),
            "high": float(k.get("h", 0)),
            "low": float(k.get("l", 0)),
            "close": float(k.get("c", 0)),
            "volume": float(k.get("v", 0)),
            "quote_volume": float(k.get("q", 0)),
            "trades": int(k.get("n", 0)),
            "is_closed": k.get("x", False),
            "timestamp": datetime.now(),
        }

    def _parse_ticker(self, data: dict) -> dict:
        """解析 Ticker 数据"""
        return {
            "type": "ticker",
            "symbol": data.get("s", "").upper(),
            "price": float(data.get("c", 0)),
            "open_24h": float(data.get("o", 0)),
            "high_24h": float(data.get("h", 0)),
            "low_24h": float(data.get("l", 0)),
            "volume_24h": float(data.get("v", 0)),
            "quote_volume_24h": float(data.get("q", 0)),
            "price_change": float(data.get("p", 0)),
            "price_change_pct": float(data.get("P", 0)),
            "timestamp": datetime.now(),
        }

    def _parse_depth(self, data: dict) -> dict:
        """解析深度数据"""
        bids = [(float(p), float(v)) for p, v in data.get("bids", [])]
        asks = [(float(p), float(v)) for p, v in data.get("asks", [])]
        return {
            "type": "depth",
            "symbol": data.get("s", "").upper() if data.get("s") else "",
            "bids": bids,
            "asks": asks,
            "timestamp": datetime.now(),
        }

    async def _reconnect(self):
        """自动重连"""
        self._reconnect_count += 1
        delay = min(data_settings.WS_RECONNECT_INTERVAL * self._reconnect_count, 60)
        logger.info(f"将在 {delay}s 后重连 (第 {self._reconnect_count} 次)...")
        await asyncio.sleep(delay)
        await self.connect()

    async def close(self):
        """关闭采集器"""
        await self.disconnect()

    def get_stats(self) -> dict:
        """获取统计信息"""
        return {
            "active": self._active,
            "symbols": self.symbols,
            "messages_received": self.messages_received,
            "errors": self.errors,
            "last_message_time": self.last_message_time.isoformat() if self.last_message_time else None,
        }
