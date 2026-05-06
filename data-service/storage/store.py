"""
数据存储 - SQLite + 内存缓存
参考 vnpy BaseDatabase 模式
"""
import sqlite3
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional
from logger import logger
from config import data_settings
from models import BarData, TickData


class DataStorage:
    """
    数据存储层

    - SQLite 持久化
    - 内存缓存加速查询
    """

    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or data_settings.SQLITE_PATH
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

        # 内存缓存
        self._bar_cache: dict[str, list[BarData]] = {}  # key -> bars
        self._tick_cache: dict[str, list[TickData]] = {}
        self._cache_max_size = data_settings.CACHE_MAX_SIZE

        self._init_db()

    def _init_db(self):
        """初始化数据库表"""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS bars (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    exchange TEXT NOT NULL,
                    datetime TEXT NOT NULL,
                    interval TEXT NOT NULL,
                    open_price REAL NOT NULL,
                    high_price REAL NOT NULL,
                    low_price REAL NOT NULL,
                    close_price REAL NOT NULL,
                    volume REAL NOT NULL,
                    turnover REAL DEFAULT 0,
                    open_interest REAL DEFAULT 0,
                    created_at TEXT DEFAULT (datetime('now'))
                );

                CREATE INDEX IF NOT EXISTS idx_bars_symbol
                    ON bars(symbol, datetime DESC);
                CREATE INDEX IF NOT EXISTS idx_bars_symbol_interval
                    ON bars(symbol, interval, datetime DESC);

                CREATE TABLE IF NOT EXISTS ticks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    exchange TEXT NOT NULL,
                    datetime TEXT NOT NULL,
                    last_price REAL NOT NULL,
                    volume REAL DEFAULT 0,
                    bid_price REAL DEFAULT 0,
                    ask_price REAL DEFAULT 0,
                    created_at TEXT DEFAULT (datetime('now'))
                );

                CREATE INDEX IF NOT EXISTS idx_ticks_symbol
                    ON ticks(symbol, datetime DESC);
            """)
        logger.info(f"数据库已初始化 | 路径:{self.db_path}")

    # ---- K线数据 ----

    def save_bar(self, bar: BarData):
        """保存单条 K 线"""
        key = f"{bar.symbol}_{bar.interval}"

        # 写入缓存
        if key not in self._bar_cache:
            self._bar_cache[key] = []
        self._bar_cache[key].append(bar)

        # 限制缓存大小
        if len(self._bar_cache[key]) > self._cache_max_size:
            self._bar_cache[key] = self._bar_cache[key][-self._cache_max_size:]

        # 写入数据库
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT OR IGNORE INTO bars
                   (symbol, exchange, datetime, interval, open_price, high_price,
                    low_price, close_price, volume, turnover, open_interest)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    bar.symbol, bar.exchange, bar.datetime.isoformat(), bar.interval,
                    bar.open_price, bar.high_price, bar.low_price, bar.close_price,
                    bar.volume, bar.turnover, bar.open_interest,
                ),
            )

    def save_bars(self, bars: list[BarData]):
        """批量保存 K 线"""
        if not bars:
            return

        key = f"{bars[0].symbol}_{bars[0].interval}"
        if key not in self._bar_cache:
            self._bar_cache[key] = []

        # 更新缓存
        self._bar_cache[key].extend(bars)
        if len(self._bar_cache[key]) > self._cache_max_size:
            self._bar_cache[key] = self._bar_cache[key][-self._cache_max_size:]

        # 批量写入
        with sqlite3.connect(self.db_path) as conn:
            conn.executemany(
                """INSERT OR IGNORE INTO bars
                   (symbol, exchange, datetime, interval, open_price, high_price,
                    low_price, close_price, volume, turnover, open_interest)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    (
                        b.symbol, b.exchange, b.datetime.isoformat(), b.interval,
                        b.open_price, b.high_price, b.low_price, b.close_price,
                        b.volume, b.turnover, b.open_interest,
                    )
                    for b in bars
                ],
            )

    def get_bars(
        self,
        symbol: str,
        interval: str = "1m",
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int = 1000,
    ) -> list[BarData]:
        """查询 K 线数据"""
        key = f"{symbol}_{interval}"

        # 优先从缓存获取
        if key in self._bar_cache:
            bars = self._bar_cache[key]
            if start:
                bars = [b for b in bars if b.datetime >= start]
            if end:
                bars = [b for b in bars if b.datetime <= end]
            return bars[-limit:]

        # 从数据库查询
        query = "SELECT * FROM bars WHERE symbol = ? AND interval = ?"
        params = [symbol, interval]

        if start:
            query += " AND datetime >= ?"
            params.append(start.isoformat())
        if end:
            query += " AND datetime <= ?"
            params.append(end.isoformat())

        query += " ORDER BY datetime DESC LIMIT ?"
        params.append(limit)

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(query, params).fetchall()

        bars = []
        for row in rows:
            bar = BarData(
                symbol=row["symbol"],
                exchange=row["exchange"],
                datetime=datetime.fromisoformat(row["datetime"]),
                interval=row["interval"],
                open_price=row["open_price"],
                high_price=row["high_price"],
                low_price=row["low_price"],
                close_price=row["close_price"],
                volume=row["volume"],
                turnover=row["turnover"],
                open_interest=row["open_interest"],
            )
            bars.append(bar)

        bars.reverse()  # 按时间升序
        return bars

    # ---- Tick 数据 ----

    def save_tick(self, tick: TickData):
        """保存 Tick"""
        key = tick.symbol
        if key not in self._tick_cache:
            self._tick_cache[key] = []
        self._tick_cache[key].append(tick)

        if len(self._tick_cache[key]) > 1000:
            self._tick_cache[key] = self._tick_cache[key][-1000:]

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO ticks
                   (symbol, exchange, datetime, last_price, volume, bid_price, ask_price)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    tick.symbol, tick.exchange, tick.datetime.isoformat(),
                    tick.last_price, tick.volume,
                    tick.bid_price_1, tick.ask_price_1,
                ),
            )

    def get_latest_tick(self, symbol: str) -> TickData | None:
        """获取最新 Tick"""
        if symbol in self._tick_cache and self._tick_cache[symbol]:
            return self._tick_cache[symbol][-1]

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM ticks WHERE symbol = ? ORDER BY datetime DESC LIMIT 1",
                (symbol,),
            ).fetchone()

        if not row:
            return None

        return TickData(
            symbol=row["symbol"],
            exchange=row["exchange"],
            datetime=datetime.fromisoformat(row["datetime"]),
            last_price=row["last_price"],
            volume=row["volume"],
            bid_price_1=row["bid_price"],
            ask_price_1=row["ask_price"],
        )

    # ---- 统计 ----

    def get_bar_overview(self) -> list[dict]:
        """获取数据概览"""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("""
                SELECT symbol, interval, COUNT(*) as count,
                       MIN(datetime) as start, MAX(datetime) as end
                FROM bars
                GROUP BY symbol, interval
                ORDER BY symbol, interval
            """).fetchall()

        return [
            {
                "symbol": r[0],
                "interval": r[1],
                "count": r[2],
                "start": r[3],
                "end": r[4],
            }
            for r in rows
        ]

    def get_stats(self) -> dict:
        """获取存储统计"""
        overview = self.get_bar_overview()
        total_bars = sum(o["count"] for o in overview)

        return {
            "total_bars": total_bars,
            "symbols": len(set(o["symbol"] for o in overview)),
            "pairs": len(overview),
            "cache_keys": len(self._bar_cache),
            "cache_size": sum(len(v) for v in self._bar_cache.values()),
        }
