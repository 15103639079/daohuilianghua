"""
OKX WebSocket 实时行情服务
- 启动时连接 OKX 公共行情 WebSocket
- 缓存最新价格供 REST API 使用
- 通过 FastAPI WebSocket 推送给前端
"""
import asyncio
import json
import time
import urllib.request
import urllib.parse
import zlib
from datetime import datetime, timezone
from typing import Callable
from websockets import connect, ConnectionClosed
from app.core.logger import logger


class OKXRealTimeService:
    """
    OKX 实时行情服务

    职责:
    1. 连接 OKX 公共 WebSocket（无需 API Key）
    2. 缓存最新价格/24h行情/K线
    3. 向前端 WebSocket 客户端广播
    """

    WS_PUBLIC_URL = "wss://ws.okx.com:8443/ws/v5/public"

    def __init__(self, symbols: list[str] | None = None):
        # 统一转换为 OKX 格式: BTCUSDT -> BTC-USDT
        self._symbols_raw = symbols or ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT"]
        self.symbols = [self._to_okx(s) for s in self._symbols_raw]

        self.ws = None
        self._active = False
        self._task: asyncio.Task | None = None
        self._ping_interval = 25

        # 价格缓存: symbol -> {price, bid, ask, ...}
        self._prices: dict[str, dict] = {}

        # K线缓存: {instId}_{interval} -> [kline_data, ...] (最多300根)
        self._klines_cache: dict[str, list[dict]] = {}

        # 订单簿缓存: instId -> {bids: [[price, qty, ...], ...], asks: [...], ts: ...}
        self._orderbook_cache: dict[str, dict] = {}

        # 最近成交缓存: instId -> [{side, price, qty, ts}, ...] (最多50条)
        self._trades_cache: dict[str, list[dict]] = {}

        # 前端 WebSocket 回调列表
        self._broadcast_callbacks: list[Callable] = []

        # K线推送回调列表
        self._kline_callbacks: list[Callable] = []

        # 订单簿推送回调列表
        self._orderbook_callbacks: list[Callable] = []

        # 最近成交推送回调列表
        self._trade_callbacks: list[Callable] = []

    @staticmethod
    def _to_okx(symbol: str) -> str:
        symbol = symbol.upper()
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
    def _from_okx(symbol: str) -> str:
        return symbol.replace("-", "")

    def on_broadcast(self, callback: Callable):
        """注册广播回调，用于将数据推送到前端 WebSocket"""
        self._broadcast_callbacks.append(callback)

    def on_kline(self, callback: Callable):
        """注册 K 线推送回调"""
        self._kline_callbacks.append(callback)

    def on_orderbook(self, callback: Callable):
        """注册订单簿推送回调"""
        self._orderbook_callbacks.append(callback)

    def on_trade(self, callback: Callable):
        """注册最近成交推送回调"""
        self._trade_callbacks.append(callback)

    def get_price(self, symbol: str) -> dict | None:
        """获取缓存的最新价格"""
        std_symbol = self._to_okx(symbol)
        return self._prices.get(std_symbol)

    def get_all_prices(self) -> list[dict]:
        """获取所有缓存的价格"""
        result = []
        for okx_sym, data in self._prices.items():
            result.append({
                "symbol": self._from_okx(okx_sym),
                "price": data.get("price", 0),
                "bid": data.get("bid", 0),
                "ask": data.get("ask", 0),
                "open_24h": data.get("open_24h", 0),
                "high_24h": data.get("high_24h", 0),
                "low_24h": data.get("low_24h", 0),
                "volume_24h": data.get("volume_24h", 0),
                "price_change_pct": data.get("price_change_pct", 0),
            })
        return result

    def get_klines(self, symbol: str, interval: str = "1h") -> list[dict]:
        """获取缓存的 K 线数据"""
        okx_sym = self._to_okx(symbol)
        cache_key = f"{okx_sym}_{interval}"
        return self._klines_cache.get(cache_key, [])

    def get_orderbook(self, symbol: str, depth: int = 20) -> dict:
        """获取缓存的订单簿"""
        okx_sym = self._to_okx(symbol)
        book = self._orderbook_cache.get(okx_sym)
        if not book:
            return {"bids": [], "asks": []}
        bids = [{"price": float(b[0]), "amount": float(b[1])} for b in book.get("bids", [])[:depth]]
        asks = [{"price": float(a[0]), "amount": float(a[1])} for a in book.get("asks", [])[:depth]]
        return {"bids": bids, "asks": asks}

    def get_recent_trades(self, symbol: str, limit: int = 20) -> list[dict]:
        """获取缓存的最近成交"""
        okx_sym = self._to_okx(symbol)
        trades = self._trades_cache.get(okx_sym, [])
        return trades[:limit]

    @staticmethod
    def _interval_to_okx_bar(interval: str) -> str:
        """将前端 interval 转为 OKX REST API bar 参数"""
        mapping = {
            "1m": "1m", "5m": "5m", "15m": "15m",
            "1h": "1H", "4h": "4H", "1D": "1D", "1d": "1D",
        }
        return mapping.get(interval, "1H")

    def fetch_klines_rest(self, symbol: str, interval: str = "1h", limit: int = 100) -> list[dict]:
        """通过 OKX 公开 REST API 快速获取历史 K 线（无需 API Key）"""
        okx_sym = self._to_okx(symbol)
        bar = self._interval_to_okx_bar(interval)
        url = f"https://www.okx.com/api/v5/market/candles?instId={okx_sym}&bar={bar}&limit={limit}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                result = json.loads(resp.read())
                if result.get("code") == "0":
                    candles = []
                    for item in result.get("data", []):
                        # OKX: [ts, o, h, l, c, vol, volCcy, volCcyQuote, confirm]
                        candles.append({
                            "time": int(item[0]),
                            "open": float(item[1]),
                            "high": float(item[2]),
                            "low": float(item[3]),
                            "close": float(item[4]),
                            "volume": float(item[5]),
                            "quote_volume": float(item[6]) if len(item) > 6 else 0,
                            "confirmed": item[8] == "1" if len(item) > 8 else True,
                        })
                    candles.reverse()  # OKX 返回倒序，需要正序
                    # 更新缓存
                    cache_key = f"{okx_sym}_{interval}"
                    self._klines_cache[cache_key] = candles
                    return candles
                else:
                    logger.warning(f"OKX K线 REST 返回错误: {result}")
                    return []
        except Exception as e:
            logger.warning(f"OKX K线 REST 请求失败 {symbol}/{interval}: {e}")
            return []

    def _interval_to_channel(self, interval: str) -> str:
        """将前端 interval 转换为 OKX candle channel 名称"""
        mapping = {
            "1m": "candle1m", "5m": "candle5m", "15m": "candle15m",
            "1h": "candle1h", "4h": "candle4h", "1D": "candle1D", "1d": "candle1D",
        }
        return mapping.get(interval, f"candle{interval}")

    def _channel_to_interval(self, channel: str) -> str:
        """将 OKX candle channel 转换为前端 interval"""
        if channel.startswith("candle"):
            return channel[6:]  # "candle1h" -> "1h"
        return channel

    def _build_subscribe_messages(self) -> list[dict]:
        """构建 OKX 订阅消息"""
        subs = []
        candle_channels = ["candle1m", "candle5m", "candle15m", "candle1h", "candle4h", "candle1D"]
        for sym in self.symbols:
            subs.append({"op": "subscribe", "args": [{"channel": "tickers", "instId": sym}]})
            for ch in candle_channels:
                subs.append({"op": "subscribe", "args": [{"channel": ch, "instId": sym}]})
            # 订单簿 (BBO 频道，每100ms推送)
            subs.append({"op": "subscribe", "args": [{"channel": "books5", "instId": sym}]})
            # 最近成交
            subs.append({"op": "subscribe", "args": [{"channel": "trades", "instId": sym}]})
        return subs

    async def start(self):
        """启动 OKX WebSocket 连接（后台运行）"""
        self._active = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info(f"OKX 实时行情服务启动 | 交易对: {self.symbols}")

    async def stop(self):
        """停止 OKX WebSocket 连接"""
        self._active = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        if self.ws:
            await self.ws.close()
            self.ws = None
        logger.info("OKX 实时行情服务已停止")

    async def _run_loop(self):
        """主循环 - 自动重连"""
        reconnect_count = 0
        while self._active:
            try:
                if not self.ws:
                    self.ws = await connect(self.WS_PUBLIC_URL)
                    for msg in self._build_subscribe_messages():
                        await self.ws.send(json.dumps(msg))
                    logger.info(f"OKX WebSocket 已连接 | {len(self.symbols)} 个交易对")
                    reconnect_count = 0

                await asyncio.gather(
                    self._receive_loop(),
                    self._ping_loop(),
                )

            except asyncio.CancelledError:
                break
            except ConnectionClosed as e:
                logger.warning(f"OKX WebSocket 断开: code={e.code}")
                self.ws = None
                reconnect_count += 1
                await asyncio.sleep(min(5 * reconnect_count, 60))
            except Exception as e:
                logger.error(f"OKX WebSocket 异常: {e}")
                self.ws = None
                reconnect_count += 1
                await asyncio.sleep(min(5 * reconnect_count, 60))

    async def _receive_loop(self):
        """接收消息"""
        async for message in self.ws:
            if not self._active:
                break
            try:
                data = self._decompress(message)
                if data is None:
                    continue
                await self._handle_message(data)
            except Exception as e:
                logger.error(f"OKX 消息处理失败: {e}")

    async def _ping_loop(self):
        """心跳保活"""
        while self._active:
            try:
                await asyncio.sleep(self._ping_interval)
                if self.ws:
                    await self.ws.send("ping")
            except Exception:
                break

    @staticmethod
    def _decompress(message) -> dict | None:
        """解压 OKX 数据"""
        if isinstance(message, bytes):
            try:
                decompressed = zlib.decompress(message, -15)
                return json.loads(decompressed.decode("utf-8"))
            except Exception:
                return None
        elif isinstance(message, str):
            if message == "pong":
                return None
            try:
                data = json.loads(message)
                if data.get("event") in ("subscribe", "login", "error"):
                    return None
                return data
            except json.JSONDecodeError:
                return None
        return None

    async def _handle_message(self, data: dict):
        """处理 OKX 推送数据"""
        arg = data.get("arg", {})
        channel = arg.get("channel", "")
        items = data.get("data", [])

        if channel == "tickers":
            for item in items:
                okx_sym = arg.get("instId", "")
                std_sym = self._from_okx(okx_sym)

                open_24h = float(item.get("open24h", 0))
                last_price = float(item.get("last", 0))
                change_pct = round((last_price - open_24h) / open_24h * 100, 2) if open_24h > 0 else 0.0

                ticker = {
                    "symbol": std_sym,
                    "price": last_price,
                    "bid": float(item.get("bidPx", 0)),
                    "ask": float(item.get("askPx", 0)),
                    "open_24h": open_24h,
                    "high_24h": float(item.get("high24h", 0)),
                    "low_24h": float(item.get("low24h", 0)),
                    "volume_24h": float(item.get("vol24h", 0)),
                    "quote_volume_24h": float(item.get("volCcy24h", 0)),
                    "price_change_pct": change_pct,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

                # 更新缓存
                self._prices[okx_sym] = ticker

                # 广播给前端 WebSocket 客户端
                for cb in self._broadcast_callbacks:
                    try:
                        cb(ticker)
                    except Exception as e:
                        logger.error(f"广播回调异常: {e}")

        elif channel.startswith("candle"):
            interval = self._channel_to_interval(channel)
            for item in items:
                okx_sym = arg.get("instId", "")
                std_sym = self._from_okx(okx_sym)
                cache_key = f"{okx_sym}_{interval}"

                # OKX K线数据格式: [ts, o, h, l, c, vol, volCcy, volCcyQuote, confirm]
                kline = {
                    "symbol": std_sym,
                    "interval": interval,
                    "time": int(item[0]),
                    "open": float(item[1]),
                    "high": float(item[2]),
                    "low": float(item[3]),
                    "close": float(item[4]),
                    "volume": float(item[5]),
                    "quote_volume": float(item[6]) if len(item) > 6 else 0,
                    "confirmed": item[8] == "1" if len(item) > 8 else True,
                }

                # 更新 K 线缓存
                if cache_key not in self._klines_cache:
                    self._klines_cache[cache_key] = []

                cache = self._klines_cache[cache_key]
                if cache and cache[-1]["time"] == kline["time"]:
                    cache[-1] = kline
                else:
                    cache.append(kline)
                    if len(cache) > 300:
                        cache.pop(0)

                for cb in self._kline_callbacks:
                    try:
                        cb(kline)
                    except Exception as e:
                        logger.error(f"K线广播回调异常: {e}")

        elif channel in ("books", "books5"):
            # 订单簿数据（全量/增量快照）
            okx_sym = arg.get("instId", "")
            for item in items:
                self._orderbook_cache[okx_sym] = {
                    "bids": item.get("bids", []),
                    "asks": item.get("asks", []),
                    "ts": item.get("ts", ""),
                }
            # 推送订单簿更新
            std_sym = self._from_okx(okx_sym)
            book = self.get_orderbook(std_sym, depth=20)
            for cb in self._orderbook_callbacks:
                try:
                    cb({"symbol": std_sym, "bids": book["bids"], "asks": book["asks"]})
                except Exception as e:
                    logger.error(f"订单簿广播回调异常: {e}")

        elif channel == "trades":
            # 最近成交
            okx_sym = arg.get("instId", "")
            std_sym = self._from_okx(okx_sym)
            for item in items:
                trade = {
                    "symbol": std_sym,
                    "side": "buy" if item.get("side") == "buy" else "sell",
                    "price": float(item.get("px", 0)),
                    "quantity": float(item.get("sz", 0)),
                    "timestamp": int(item.get("ts", 0)),
                }
                if okx_sym not in self._trades_cache:
                    self._trades_cache[okx_sym] = []
                self._trades_cache[okx_sym].insert(0, trade)
                self._trades_cache[okx_sym] = self._trades_cache[okx_sym][:50]

                for cb in self._trade_callbacks:
                    try:
                        cb(trade)
                    except Exception as e:
                        logger.error(f"成交广播回调异常: {e}")

    def get_status(self) -> dict:
        """服务状态"""
        return {
            "active": self._active and self.ws is not None,
            "symbols": self.symbols,
            "cached_prices": len(self._prices),
            "broadcast_callbacks": len(self._broadcast_callbacks),
        }


# ============================================================
# 全局单例
# ============================================================

_okx_service: OKXRealTimeService | None = None


def get_okx_service() -> OKXRealTimeService:
    global _okx_service
    if _okx_service is None:
        _okx_service = OKXRealTimeService()
    return _okx_service
