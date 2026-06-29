"""
下载 BTC/USDT 历史 K 线数据
用法:
  cd /Users/renshan/道辉量化/daohuilianghua
  backend/venv/bin/python scripts/download_btc_history.py

可选参数:
  --db PATH          SQLite 数据库路径 (默认: ./data/market_data.db)
  --symbol SYMBOL    交易对 (默认: BTC/USDT)
  --timeframe TF     时间周期 (默认: 1h)
  --start DATE       起始日期 YYYY-MM-DD (默认: 5 年前)
  --end DATE         结束日期 YYYY-MM-DD (默认: 今天)
"""

import argparse
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import ccxt


def parse_args():
    p = argparse.ArgumentParser(description="下载历史 OHLCV 数据到 SQLite")
    p.add_argument("--db", default="/Volumes/机械硬盘/daohui-data/market-data/market_data.db", help="SQLite 路径")
    p.add_argument("--symbol", default="BTC/USDT", help="交易对, 例如 BTC/USDT")
    p.add_argument("--timeframe", default="1h", help="K线周期: 1m, 5m, 15m, 1h, 4h, 1d")
    p.add_argument("--start", default=None, help="起始日期 YYYY-MM-DD")
    p.add_argument("--end", default=None, help="结束日期 YYYY-MM-DD")
    p.add_argument("--batch", type=int, default=1000, help="每次请求 K 线数量 (默认 1000)")
    return p.parse_args()


def ensure_db_schema(db_path: str):
    """创建与 data-service/storage/store.py 一致的 bars 表"""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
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
        """)


def download_ohlcv(
    exchange: ccxt.binance,
    symbol: str,
    timeframe: str,
    since_ms: int,
    until_ms: int,
    batch: int,
    db_path: str,
):
    """分页下载并直接写入 SQLite（避免内存溢出）"""
    total = 0
    current = since_ms
    interval_ms = ccxt.Exchange.parse_timeframe(timeframe) * 1000
    limit = batch

    while current < until_ms:
        ohlcv = exchange.fetch_ohlcv(symbol, timeframe, since=current, limit=limit)
        if not ohlcv:
            break

        rows = []
        for candle in ohlcv:
            ts = candle[0]
            if ts >= until_ms:
                break
            rows.append((
                symbol.replace("/", ""),       # BTCUSDT
                "BINANCE",
                datetime.fromtimestamp(ts / 1000, tz=timezone.utc).isoformat(),
                timeframe,
                candle[1],   # open
                candle[2],   # high
                candle[3],   # low
                candle[4],   # close
                candle[5],   # volume
                0.0,         # turnover
                0.0,         # open_interest
            ))

        if rows:
            with sqlite3.connect(db_path) as conn:
                conn.executemany(
                    """INSERT OR IGNORE INTO bars
                       (symbol, exchange, datetime, interval,
                        open_price, high_price, low_price, close_price,
                        volume, turnover, open_interest)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    rows,
                )
            total += len(rows)
            last_dt = datetime.fromtimestamp(rows[-1][2] / 1e9, tz=timezone.utc) if isinstance(rows[-1][2], float) else datetime.fromisoformat(rows[-1][2])
            # rows[-1][2] is already isoformat string
            print(f"  已写入 {total} 条 | 最新: {rows[-1][2]}")

        # 前进到下一批
        current = int(ohlcv[-1][0]) + interval_ms

    return total


def main():
    args = parse_args()

    db_path = args.db
    symbol = args.symbol          # ccxt 格式: BTC/USDT
    timeframe = args.timeframe
    batch = args.batch

    # 时间范围
    end_dt = datetime.fromisoformat(args.end) if args.end else datetime.now(timezone.utc)
    if args.start:
        start_dt = datetime.fromisoformat(args.start).replace(tzinfo=timezone.utc)
    else:
        start_dt = end_dt.replace(year=end_dt.year - 5)

    since_ms = int(start_dt.timestamp() * 1000)
    until_ms = int(end_dt.timestamp() * 1000)

    print(f"数据库: {db_path}")
    print(f"交易对: {symbol}")
    print(f"周期:   {timeframe}")
    print(f"范围:   {start_dt.strftime('%Y-%m-%d')} -> {end_dt.strftime('%Y-%m-%d')}")
    print("-" * 60)

    # 初始化数据库
    ensure_db_schema(db_path)

    # 初始化交易所 — 优先 OKX（国内可访问），否则尝试 Binance
    exchange_name = "okx"
    exchange_class = getattr(ccxt, exchange_name, None)
    if not exchange_class:
        raise RuntimeError("ccxt 未安装 {exchange_name}")

    exchange = exchange_class({
        "enableRateLimit": True,
        "options": {"defaultType": "spot"},
    })
    # 测试连通性
    try:
        exchange.load_markets()
        print(f"使用交易所: {exchange_name}")
    except ccxt.base.errors.NetworkError:
        # 回退到 Binance（需要代理）
        print(f"{exchange_name} 无法访问，尝试 Binance + 代理...")
        exchange = ccxt.binance({
            "enableRateLimit": True,
            "options": {"defaultType": "spot"},
        })

    print(f"开始下载 {symbol} {timeframe} 数据 ...")
    total = download_ohlcv(exchange, symbol, timeframe, since_ms, until_ms, batch, db_path)

    # 统计
    with sqlite3.connect(db_path) as conn:
        sym_clean = symbol.replace("/", "")
        row = conn.execute(
            "SELECT COUNT(*), MIN(datetime), MAX(datetime) FROM bars WHERE symbol = ? AND interval = ?",
            (sym_clean, timeframe),
        ).fetchone()

    print("-" * 60)
    print(f"下载完成! 共 {row[0]} 条记录")
    print(f"时间范围: {row[1]} -> {row[2]}")
    print(f"文件: {db_path}")


if __name__ == "__main__":
    main()
