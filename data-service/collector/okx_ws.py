"""
OKX WebSocket 行情采集器
支持: K线 / Ticker / 深度 / 最新成交价
参考 OKX V5 API 文档: https://www.okx.com/docs-v5/

用法:
    cd /Users/renshan/道辉量化/daohuilianghua
    backend/venv/bin/python scripts/okx_ws_demo.py

或直接集成到 data-service:
    from collector.okx_ws import OKXWebSocketCollector
"""
import asyncio
import json
import time
import zlib
from typing import Callable, Awaitable
from datetime import datetime, timezone
from websockets import connect, ConnectionClosed

# 尝试导入 logger，找不到则用 print
try:
    from logger import logger
except ImportError:
    import logging
    logger = logging.getLogger("okx_ws")


class OKXWebSocketCollector:
    """
    OKX V5 WebSocket 实时行情采集器

    OKX 与 Binance 不同:
    - 公共行情不需要认证
    - 数据用 gzip 压缩，需要解压
    - 频道(channel)机制代替 stream 机制
    - 需要先发送订阅消息
    """

    # 公共行情 WebSocket（无需 API Key）
    WS_PUBLIC_URL = "wss://ws.okx.com:8443/ws/v5/public"
    WS_DEMO_URL = "wss://wspap.okx.com:8443/ws/v5/public?brokerId=9999"  # 模拟盘

    def __init__(
        self,
        symbols: list[str] | None = None,
        channels: list[str] | None = None,
        use_demo: bool = True,
    ):
        """
        Args:
            symbols: 交易对列表 ["BTC-USDT", "ETH-USDT"]（OKX 格式用 - 分隔）
            channels: 频道列表 ["candle1m", "tickers", "books5", "trades"]
            use_demo: 使用模拟盘 (True) 还是正式盘 (False)
        """
        self.symbols = [self._to_okx_symbol(s) for s in (symbols or ["BTC-USDT", "ETH-USDT"])]
        self.channels = channels or ["candle1m", "tickers", "trades"]
        self.ws = None
        self._active = False
        self._reconnect_count = 0
        self._ping_interval = 25  # OKX 要求 25 秒内发 ping

        # 回调函数: 事件类型 -> 处理器列表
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

    @staticmethod
    def _to_okx_symbol(symbol: str) -> str:
        """统一转换: BTCUSDT -> BTC-USDT, BTC/USDT -> BTC-USDT
        已经是 OKX 格式的跳过"""
        symbol = symbol.upper()
        # 已经是 OKX 格式（含 - 分隔符）
        if "-" in symbol:
            return symbol
        if "/" in symbol:
            return symbol.replace("/", "-")
        if symbol.endswith("USDT"):
            return f"{symbol[:-4]}-USDT"
        if symbol.endswith("USDC"):
            return f"{symbol[:-4]}-USDC"
        return symbol

    @staticmethod
    def _from_okx_symbol(symbol: str) -> str:
        """OKX -> 标准: BTC-USDT -> BTCUSDT"""
        return symbol.replace("-", "")

    def on(self, event_type: str, handler: Callable[[dict], Awaitable[None]]):
        """注册事件处理器"""
        if event_type in self._handlers:
            self._handlers[event_type].append(handler)

    @property
    def _ws_url(self) -> str:
        return self.WS_DEMO_URL if True else self.WS_PUBLIC_URL

    def _build_subscription_msg(self) -> list[dict]:
        """构建 OKX 订阅消息"""
        subs = []
        for symbol in self.symbols:
            for ch in self.channels:
                subs.append({"op": "subscribe", "args": [{"channel": ch, "instId": symbol}]})
        return subs

    async def connect(self):
        """连接 WebSocket"""
        try:
            self.ws = await connect(self._ws_url)
            self._active = True
            self._reconnect_count = 0

            # 发送订阅消息
            for msg in self._build_subscription_msg():
                await self.ws.send(json.dumps(msg))

            channels_flat = [f"{ch}/{sym}" for sym in self.symbols for ch in self.channels]
            logger.info(f"OKX WebSocket 已连接 | 频道: {len(channels_flat)} 个 | 交易对: {self.symbols}")
        except Exception as e:
            logger.error(f"OKX WebSocket 连接失败: {e}")
            raise

    async def disconnect(self):
        """断开连接"""
        self._active = False
        if self.ws:
            await self.ws.close()
            self.ws = None
        logger.info("OKX WebSocket 已断开")

    async def run(self):
        """主循环 - 带自动重连 + 心跳保活"""
        while True:
            try:
                if not self.ws or not self._active:
                    await self.connect()

                await asyncio.gather(
                    self._receive_loop(),
                    self._ping_loop(),
                )

            except ConnectionClosed as e:
                self._active = False
                self.errors += 1
                logger.warning(f"OKX WebSocket 连接断开: code={e.code}, reason={e.reason}")
                await self._reconnect()

            except Exception as e:
                self.errors += 1
                logger.error(f"OKX WebSocket 异常: {e}")
                await self._reconnect()

    async def _receive_loop(self):
        """接收消息循环"""
        async for message in self.ws:
            if not self._active:
                break

            try:
                # OKX 可能发 gzip 压缩数据
                data = self._decompress(message)
                if data is None:
                    continue

                self.messages_received += 1
                self.last_message_time = datetime.now(timezone.utc)

                await self._dispatch(data)

            except Exception as e:
                self.errors += 1
                logger.error(f"消息处理异常: {e}")

    async def _ping_loop(self):
        """OKX 心跳保活 - 每 25 秒发送 ping"""
        while self._active:
            try:
                await asyncio.sleep(self._ping_interval)
                if self.ws:
                    await self.ws.send("ping")
            except Exception:
                break

    @staticmethod
    def _decompress(message) -> dict | None:
        """解压缩 OKX 数据"""
        if isinstance(message, bytes):
            try:
                # OKX 用 zlib 压缩，需要 -15 的 wbits
                decompressed = zlib.decompress(message, -15)
                return json.loads(decompressed.decode("utf-8"))
            except Exception as e:
                logger.warning(f"解压失败: {e}")
                return None
        elif isinstance(message, str):
            # 心跳响应 "pong"
            if message == "pong":
                return None
            # 订阅确认
            try:
                data = json.loads(message)
                if data.get("event") == "subscribe":
                    logger.debug(f"频道订阅成功: {data.get('args', [])}")
                    return None
                elif data.get("event") == "login":
                    return None
                elif data.get("event") == "error":
                    logger.warning(f"OKX 错误: {data}")
                    return None
                return data
            except json.JSONDecodeError:
                return None
        return None

    async def _dispatch(self, data: dict):
        """分发数据到处理器"""
        # OKX 推送格式: {"arg": {"channel": "...", "instId": "..."}, "data": [...]}
        arg = data.get("arg", {})
        channel = arg.get("channel", "")
        items = data.get("data", [])

        for item in items:
            if "candle" in channel:
                parsed = self._parse_kline(item, channel, arg)
                for handler in self._handlers["kline"]:
                    await handler(parsed)

            elif channel == "tickers":
                parsed = self._parse_ticker(item, arg)
                for handler in self._handlers["ticker"]:
                    await handler(parsed)

            elif "books" in channel or "bbo" in channel:
                parsed = self._parse_depth(item, arg)
                for handler in self._handlers["depth"]:
                    await handler(parsed)

            elif channel == "trades":
                parsed = self._parse_trade(item, arg)
                for handler in self._handlers["trade"]:
                    await handler(parsed)

    def _parse_kline(self, item: dict, channel: str, arg: dict) -> dict:
        """
        解析 OKX K 线数据
        OKX 格式: [ts, o, h, l, c, vol, volCcy, volCcyQuote, confirm]
        """
        # 兼容两种返回格式
        if isinstance(item, list):
            ts, o, h, l, c, vol = item[0], item[1], item[2], item[3], item[4], item[5]
        else:
            ts = item.get("ts", "0")
            o = item.get("open", "0")
            h = item.get("high", "0")
            l = item.get("low", "0")
            c = item.get("close", "0")
            vol = item.get("vol", "0")

        # 从频道名提取周期: candle1m -> 1m
        interval = channel.replace("candle", "")
        symbol = self._from_okx_symbol(arg.get("instId", ""))

        return {
            "type": "kline",
            "symbol": symbol,
            "interval": interval,
            "open_time": datetime.fromtimestamp(int(ts) / 1000, tz=timezone.utc),
            "open": float(o),
            "high": float(h),
            "low": float(l),
            "close": float(c),
            "volume": float(vol),
            "timestamp": datetime.now(timezone.utc),
        }

    def _parse_ticker(self, item: dict, arg: dict) -> dict:
        """解析 OKX Ticker 数据"""
        symbol = self._from_okx_symbol(arg.get("instId", ""))
        return {
            "type": "ticker",
            "symbol": symbol,
            "price": float(item.get("last", 0)),
            "open_24h": float(item.get("open24h", 0)),
            "high_24h": float(item.get("high24h", 0)),
            "low_24h": float(item.get("low24h", 0)),
            "volume_24h": float(item.get("vol24h", 0)),
            "quote_volume_24h": float(item.get("volCcy24h", 0)),
            "price_change_pct": float(item.get("sodUtc8", 0)),
            "bid": float(item.get("bidPx", 0)),
            "ask": float(item.get("askPx", 0)),
            "timestamp": datetime.now(timezone.utc),
        }

    def _parse_depth(self, item: dict, arg: dict) -> dict:
        """解析 OKX 深度数据"""
        symbol = self._from_okx_symbol(arg.get("instId", ""))
        bids = [(float(p), float(v)) for p, v, *_ in item.get("bids", [])]
        asks = [(float(p), float(v)) for p, v, *_ in item.get("asks", [])]
        return {
            "type": "depth",
            "symbol": symbol,
            "bids": bids[:20],
            "asks": asks[:20],
            "timestamp": datetime.now(timezone.utc),
        }

    def _parse_trade(self, item: dict, arg: dict) -> dict:
        """解析 OKX 成交数据"""
        symbol = self._from_okx_symbol(arg.get("instId", ""))
        return {
            "type": "trade",
            "symbol": symbol,
            "price": float(item.get("px", 0)),
            "volume": float(item.get("sz", 0)),
            "side": item.get("side", ""),
            "trade_id": item.get("tradeId", ""),
            "timestamp": datetime.fromtimestamp(int(item.get("ts", 0)) / 1000, tz=timezone.utc),
        }

    async def _reconnect(self):
        """自动重连"""
        self._reconnect_count += 1
        delay = min(5 * self._reconnect_count, 60)
        logger.info(f"将在 {delay}s 后重连 OKX (第 {self._reconnect_count} 次)...")
        await asyncio.sleep(delay)
        await self.connect()

    async def close(self):
        """关闭采集器"""
        await self.disconnect()

    def get_stats(self) -> dict:
        """获取统计信息"""
        return {
            "exchange": "okx",
            "active": self._active,
            "symbols": self.symbols,
            "channels": self.channels,
            "messages_received": self.messages_received,
            "errors": self.errors,
            "last_message_time": self.last_message_time.isoformat() if self.last_message_time else None,
        }


# ============================================================
# 简易演示: 直接运行查看 OKX 实时价格
# ============================================================

async def demo():
    """演示: 订阅 BTC-USDT 和 ETH-USDT 的实时价格"""

    collector = OKXWebSocketCollector(
        symbols=["BTC-USDT", "ETH-USDT"],
        channels=["tickers", "candle1m"],
    )

    async def on_ticker(data: dict):
        price = data["price"]
        symbol = data["symbol"]
        high = data["high_24h"]
        low = data["low_24h"]
        vol = data["volume_24h"]
        print(f"  {symbol:<10s}  价格: ${price:>12,.2f}  |  24h高: ${high:>10,.2f}  |  24h低: ${low:>10,.2f}  |  量: {vol:>10,.2f}")

    async def on_kline(data: dict):
        sym = data["symbol"]
        close = data["close"]
        vol = data["volume"]
        interval = data["interval"]
        ts = data["open_time"].strftime("%H:%M:%S")
        print(f"  K线 {sym} {interval}  {ts}  收: ${close:>12,.2f}  量: {vol:.4f}")

    collector.on("ticker", on_ticker)
    collector.on("kline", on_kline)

    print("=" * 90)
    print("  OKX 实时行情演示")
    print("=" * 90)
    print(f"交易对: {collector.symbols}")
    print(f"频道:   {collector.channels}")
    print("-" * 90)

    await collector.run()


if __name__ == "__main__":
    try:
        asyncio.run(demo())
    except KeyboardInterrupt:
        print("\n已退出")
