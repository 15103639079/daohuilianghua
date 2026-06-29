"""
历史数据加载器

数据优先级: Gate.io REST API (国内直连) > 本地SQLite > JSON缓存 > 合成数据
"""
import asyncio
import json
import math
import os
import random
import sqlite3
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from logger import logger

CACHE_DIR = Path(os.path.join(os.path.dirname(__file__), "..", "..", "data-cache"))
CACHE_DIR.mkdir(parents=True, exist_ok=True)

HISTORICAL_DB_PATH = os.environ.get(
    "HISTORICAL_DB_PATH",
    "/Volumes/机械硬盘/daohui-data/database/daohuilianghua.db",
)

GATEIO_REST = "https://api.gateio.ws/api/v4"


def _symbol_to_pair(symbol: str) -> str:
    """BTCUSDT -> BTC_USDT"""
    if "_" in symbol:
        return symbol
    for quote in ["USDT", "USDC", "BTC", "ETH"]:
        if symbol.endswith(quote):
            return f"{symbol[:-len(quote)]}_{quote}"
    return symbol


def _http_get(url: str, timeout: int = 10) -> Optional[dict]:
    """HTTP GET with urllib (绕过 ccxt 的网络问题)"""
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode())
    except Exception as e:
        logger.debug(f"HTTP GET 失败 {url[:60]}: {e}")
        return None


class HistoricalDataLoader:
    """历史数据加载器"""

    INTERVAL_MAP = {
        "1m": "1m", "5m": "5m", "15m": "15m",
        "1h": "1h", "4h": "4h", "1d": "1d",
    }

    def __init__(self):
        self._cache: dict[str, list[dict]] = {}

    # ---- Gate.io REST API ----

    def _parse_gateio_bars(self, raw_data: list) -> list[dict]:
        """解析 Gate.io K线原始数据 -> 标准格式 (升序)
        Gate.io格式: [t(秒), 成交额, 收盘, 最高, 最低, 开盘, 成交量, 是否完整]
        """
        bars = []
        for row in raw_data:
            try:
                t, quote_vol, c, h, l, o, base_vol, complete = row
                bars.append({
                    "timestamp": datetime.fromtimestamp(int(t), tz=timezone.utc).isoformat(),
                    "open": float(o), "high": float(h),
                    "low": float(l), "close": float(c), "volume": float(base_vol),
                })
            except (ValueError, TypeError) as e:
                continue
        bars.reverse()
        return bars

    def _fetch_gateio_klines(self, symbol: str, interval: str, limit: int = 500) -> list[dict]:
        """
        从 Gate.io REST API 获取 K 线 (支持分页翻取大量数据)

        每次最多1000条，用 before 参数向前翻页
        """
        pair = _symbol_to_pair(symbol)
        gate_interval = self.INTERVAL_MAP.get(interval, "1h")
        per_page = min(limit, 1000)

        all_bars = []
        seen = set()
        before_ts = None

        while len(all_bars) < limit:
            url = f"{GATEIO_REST}/spot/candlesticks?currency_pair={pair}&interval={gate_interval}&limit={per_page}"
            if before_ts:
                url += f"&before={before_ts}"

            data = _http_get(url, timeout=15)
            if not data or not isinstance(data, list) or len(data) == 0:
                break

            page = self._parse_gateio_bars(data)
            new_bars = [b for b in page if b["timestamp"] not in seen]
            if not new_bars:
                break

            for b in new_bars:
                seen.add(b["timestamp"])

            all_bars = new_bars + all_bars  # 更早的数据在前面

            if len(data) < per_page:
                break
            before_ts = data[-1][0]  # 最后一条的时间戳 (最早的)

        if all_bars:
            logger.info(f"Gate.io | {symbol} {interval} | {len(all_bars)} 条 (分页)")
        return all_bars

    def _fetch_gateio_ticker(self, symbol: str) -> Optional[dict]:
        """获取当前价格"""
        pair = _symbol_to_pair(symbol)
        data = _http_get(f"{GATEIO_REST}/spot/tickers?currency_pair={pair}", timeout=5)
        if data and isinstance(data, list) and len(data) > 0:
            t = data[0]
            return {
                "symbol": symbol,
                "price": float(t.get("last", 0)),
                "bid": float(t.get("highest_bid", 0)),
                "ask": float(t.get("lowest_ask", 0)),
                "high_24h": float(t.get("high_24h", 0)),
                "low_24h": float(t.get("low_24h", 0)),
                "volume_24h": float(t.get("base_volume", 0)),
                "change_pct": float(t.get("change_percentage", 0)),
            }
        return None

    # ---- 缓存 ----

    def _cache_file(self, symbol: str, interval: str) -> Path:
        return CACHE_DIR / f"{symbol}_{interval}.json"

    def _load_from_cache(self, symbol: str, interval: str) -> Optional[list[dict]]:
        key = f"{symbol}_{interval}"
        if key in self._cache:
            return self._cache[key]
        cf = self._cache_file(symbol, interval)
        if cf.exists():
            try:
                with open(cf) as f:
                    data = json.load(f)
                if isinstance(data, dict) and "bars" in data:
                    age = (datetime.now().timestamp() - data.get("_cached_at", 0)) / 3600
                    if age < 24:
                        self._cache[key] = data["bars"]
                        return data["bars"]
            except Exception:
                pass
        return None

    def _save_to_cache(self, symbol: str, interval: str, bars: list[dict]):
        key = f"{symbol}_{interval}"
        self._cache[key] = bars
        try:
            with open(self._cache_file(symbol, interval), "w") as f:
                json.dump({"_cached_at": datetime.now().timestamp(), "bars": bars}, f)
        except Exception:
            pass

    def _load_from_db(self, symbol: str, interval: str, limit: int = 1000) -> Optional[list[dict]]:
        if not HISTORICAL_DB_PATH or not Path(HISTORICAL_DB_PATH).exists():
            return None
        try:
            with sqlite3.connect(HISTORICAL_DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    """SELECT symbol, datetime, open_price, high_price,
                              low_price, close_price, volume
                       FROM bars WHERE symbol=? AND interval=?
                       ORDER BY datetime ASC LIMIT ?""",
                    (symbol, interval, limit),
                ).fetchall()
            if not rows:
                return None
            return [{"timestamp": r["datetime"], "open": r["open_price"],
                     "high": r["high_price"], "low": r["low_price"],
                     "close": r["close_price"], "volume": r["volume"]} for r in rows]
        except Exception as e:
            logger.warning(f"历史DB: {e}")
            return None

    # ---- 合成数据 ----

    def generate_synthetic_data(self, symbol: str = "BTCUSDT",
                                 interval: str = "1h", count: int = 500,
                                 base_price: float = 73000.0,
                                 volatility: float = 0.02,
                                 trend: float = 0.0001) -> list[dict]:
        """几何布朗运动合成数据"""
        random.seed(42)
        bars = []
        price = base_price
        now = datetime.now(timezone.utc)
        imap = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440}
        delta = timedelta(minutes=imap.get(interval, 60))

        for i in range(count):
            ret = trend + volatility * random.gauss(0, 1)
            o = price
            c = price * math.exp(ret)
            ir = abs(c - o) + price * volatility * random.random()
            h = max(o, c) + ir * random.random() * 0.5
            l = min(o, c) - ir * random.random() * 0.5
            l = max(l, 0.01)
            v = random.uniform(100, 10000)
            bars.append({
                "timestamp": (now - delta * (count - i)).isoformat(),
                "open": round(o, 2), "high": round(h, 2),
                "low": round(l, 2), "close": round(c, 2),
                "volume": round(v, 2),
            })
            price = c

        logger.info(f"合成数据 | {symbol} {interval} | {count} 条")
        return bars

    # ---- 主加载方法 ----

    async def load(self, symbol: str, interval: str = "1h", limit: int = 500,
                   force_refresh: bool = False) -> list[dict]:
        """加载历史K线 (Gate.io > 缓存 > DB > 合成)"""
        if not force_refresh:
            cached = self._load_from_cache(symbol, interval)
            if cached and len(cached) >= min(limit, 30):
                return cached[-limit:]
            db_bars = self._load_from_db(symbol, interval, limit)
            if db_bars and len(db_bars) >= min(limit, 30):
                return db_bars[-limit:]

        # 从 Gate.io 获取 (国内直连)
        bars = self._fetch_gateio_klines(symbol, interval, limit)

        if bars:
            self._save_to_cache(symbol, interval, bars)
            logger.info(f"Gate.io数据 | {symbol} {interval} | {len(bars)} 条")
            return bars

        # 回退到合成数据
        logger.warning(f"Gate.io获取失败，使用合成数据 | {symbol} {interval}")
        base_price = 73000 if "BTC" in symbol else (3000 if "ETH" in symbol else 100)
        return self.generate_synthetic_data(symbol, interval, limit, base_price=base_price)

    async def load_multi(self, symbols: list[str], interval: str = "1h",
                         limit: int = 500) -> dict[str, list[dict]]:
        tasks = [self.load(sym, interval, limit) for sym in symbols]
        results = await asyncio.gather(*tasks)
        return dict(zip(symbols, results))

    @staticmethod
    def to_price_array(bars: list[dict]) -> list[float]:
        return [b["close"] for b in bars]


data_loader = HistoricalDataLoader()
