"""
回测运行器 - 从本地 SQLite 加载历史数据并运行策略
用法:
  cd /Users/renshan/道辉量化/daohuilianghua
  backend/venv/bin/python scripts/run_backtest.py

可选参数:
  --db PATH            SQLite 数据库路径 (默认: ./data/market_data.db)
  --symbol SYMBOL      交易对 (默认: BTCUSDT)
  --timeframe TF       K线周期 (默认: 1h)
  --capital AMOUNT     初始资金 (默认: 100000)
  --strategy NAME      策略名称 (默认: ma_crossover)
  --params KEY=VAL     策略参数, 可多次指定 (例如 --params fast=7 --params slow=30)
"""

import argparse
import asyncio
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

# 确保项目路径可用
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "strategy-engine"))
sys.path.insert(0, str(PROJECT_ROOT / "data-service"))

from backtest.runner import BacktestRunner


# ============================================================
# 内置策略示例 —— 双均线交叉
# ============================================================
class MACrossoverStrategy:
    """
    简单双均线交叉策略:
      - 短期均线上穿长期均线 -> BUY
      - 短期均线下穿长期均线 -> SELL (平多)
    """

    def __init__(self, fast: int = 7, slow: int = 30, qty: float = 0.01):
        self.fast_period = fast
        self.slow_period = slow
        self.qty = qty
        self._prices: list[float] = []
        self._in_position = False

    def start(self):
        self._prices = []
        self._in_position = False

    def stop(self):
        pass

    async def execute(self, data: dict) -> dict | None:
        price = data.get("close_price") or data.get("price", 0)
        self._prices.append(price)

        if len(self._prices) < self.slow_period:
            return None

        fast_ma = sum(self._prices[-self.fast_period:]) / self.fast_period
        slow_ma = sum(self._prices[-self.slow_period:]) / self.slow_period
        fast_ma_prev = sum(self._prices[-self.fast_period - 1 : -1]) / self.fast_period
        slow_ma_prev = sum(self._prices[-self.slow_period - 1 : -1]) / self.slow_period

        # 金叉买入
        if fast_ma_prev <= slow_ma_prev and fast_ma > slow_ma and not self._in_position:
            self._in_position = True
            return {"action": "buy", "price": price, "quantity": self.qty}

        # 死叉卖出
        if fast_ma_prev >= slow_ma_prev and fast_ma < slow_ma and self._in_position:
            self._in_position = False
            return {"action": "sell", "price": price, "quantity": self.qty}

        return None


# ============================================================
# 内置策略示例 —— RSI 均值回归
# ============================================================
class RSIStrategy:
    """
    RSI 策略:
      - RSI < 30 超卖 -> BUY
      - RSI > 70 超买 -> SELL
    """

    def __init__(self, period: int = 14, rsi_lower: float = 30, rsi_upper: float = 70, qty: float = 0.01):
        self.period = period
        self.rsi_lower = rsi_lower
        self.rsi_upper = rsi_upper
        self.qty = qty
        self._prices: list[float] = []
        self._in_position = False

    def start(self):
        self._prices = []
        self._in_position = False

    def stop(self):
        pass

    @staticmethod
    def _calc_rsi(prices: list[float], period: int) -> float | None:
        if len(prices) < period + 1:
            return None
        gains, losses = [], []
        for i in range(1, len(prices)):
            diff = prices[i] - prices[i - 1]
            gains.append(max(diff, 0))
            losses.append(max(-diff, 0))
        avg_gain = sum(gains[-period:]) / period
        avg_loss = sum(losses[-period:]) / period
        if avg_loss == 0:
            return 100.0
        rs = avg_gain / avg_loss
        return 100.0 - (100.0 / (1.0 + rs))

    async def execute(self, data: dict) -> dict | None:
        price = data.get("close_price") or data.get("price", 0)
        self._prices.append(price)

        rsi = self._calc_rsi(self._prices, self.period)
        if rsi is None:
            return None

        if rsi < self.rsi_lower and not self._in_position:
            self._in_position = True
            return {"action": "buy", "price": price, "quantity": self.qty}

        if rsi > self.rsi_upper and self._in_position:
            self._in_position = False
            return {"action": "sell", "price": price, "quantity": self.qty}

        return None


STRATEGIES = {
    "ma_crossover": MACrossoverStrategy,
    "rsi": RSIStrategy,
}


def parse_params(params_list: list[str]) -> dict:
    result = {}
    for p in params_list:
        k, v = p.split("=", 1)
        # 尝试转成数字
        try:
            result[k] = int(v)
        except ValueError:
            try:
                result[k] = float(v)
            except ValueError:
                result[k] = v
    return result


def load_bars_from_db(db_path: str, symbol: str, interval: str = "1h") -> list[dict]:
    """从 SQLite bars 表加载数据, 转为 BacktestRunner 需要的格式"""
    if not Path(db_path).exists():
        print(f"错误: 数据库不存在: {db_path}")
        print("请先运行 download_btc_history.py 下载数据")
        sys.exit(1)

    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """SELECT symbol, datetime, interval, open_price, high_price,
                      low_price, close_price, volume, turnover, open_interest
               FROM bars
               WHERE symbol = ? AND interval = ?
               ORDER BY datetime ASC""",
            (symbol, interval),
        ).fetchall()

    bars = []
    for r in rows:
        rd = dict(r)
        bars.append({
            "symbol": rd["symbol"],
            "price": rd["close_price"],
            "open": rd["open_price"],
            "high": rd["high_price"],
            "low": rd["low_price"],
            "close_price": rd["close_price"],
            "volume": rd["volume"],
            "turnover": rd.get("turnover", 0),
            "open_interest": rd.get("open_interest", 0),
            "timestamp": rd["datetime"],
            "datetime": rd["datetime"],
        })
    return bars


def print_report(report: dict):
    """格式化输出回测报告"""
    sep = "=" * 60
    print(sep)
    print("                    回 测 报 告")
    print(sep)
    print(f"  初始资金:      {report['initial_capital']:>14,.2f} USDT")
    print(f"  最终资金:      {report['final_capital']:>14,.2f} USDT")
    print(f"  总收益率:      {report['total_return_pct']:>15s}")
    print(f"  总交易次数:    {report['total_trades']:>15d}")
    print(f"  胜率:          {report['win_rate_pct']:>15s}")
    print(f"  最大回撤:      {report['max_drawdown_pct']:>15s}")
    print(sep)

    # 最近 10 笔交易
    trades = report.get("trade_log", [])
    sell_trades = [t for t in trades if t["action"] == "sell"]
    if sell_trades:
        print("\n最近 10 笔卖出交易:")
        print(f"  {'时间':<22s} {'买入价':>10s} {'卖出价':>10s} {'数量':>8s} {'实现盈亏':>12s}")
        print(f"  {'-'*22} {'-'*10} {'-'*10} {'-'*8} {'-'*12}")
        for t in sell_trades[-10:]:
            ts = str(t.get("timestamp", ""))[:22]
            print(f"  {ts:<22s} {t.get('price', 0):>10.2f} {t.get('price', 0):>10.2f} {t.get('quantity', 0):>8.4f} {t.get('realized_pnl', 0):>12.2f}")
    print(sep)


def main():
    p = argparse.ArgumentParser(description="运行回测")
    p.add_argument("--db", default="/Volumes/机械硬盘/daohui-data/market-data/market_data.db", help="SQLite 路径")
    p.add_argument("--symbol", default="BTCUSDT", help="交易对")
    p.add_argument("--timeframe", default="1h", help="K线周期")
    p.add_argument("--capital", type=float, default=100000.0, help="初始资金 USDT")
    p.add_argument("--strategy", default="ma_crossover", choices=STRATEGIES.keys(), help="策略")
    p.add_argument("--params", action="append", default=[], help="策略参数 KEY=VAL")
    args = p.parse_args()

    # 加载数据
    print(f"正在加载数据 ... {args.db} | {args.symbol} | {args.timeframe}")
    bars = load_bars_from_db(args.db, args.symbol, args.timeframe)
    if not bars:
        print("错误: 没有找到数据, 请先运行 download_btc_history.py")
        sys.exit(1)
    print(f"已加载 {len(bars)} 条 K 线 (从 {bars[0]['timestamp']} 到 {bars[-1]['timestamp']})")

    # 初始化策略
    params = parse_params(args.params)
    strategy_cls = STRATEGIES[args.strategy]
    strategy = strategy_cls(**params)
    print(f"策略: {args.strategy}  参数: {params}")
    print(f"初始资金: {args.capital:,.2f} USDT")
    print("-" * 60)

    # 运行回测
    runner = BacktestRunner()
    report = asyncio.run(runner.run(strategy, bars, initial_capital=args.capital))

    print_report(report)


if __name__ == "__main__":
    main()
