"""
回测引擎
"""
import asyncio
from typing import Any
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from logger import logger


class BacktestRunner:
    """
    回测引擎

    使用历史数据模拟策略执行
    """

    def __init__(self):
        self.results: list[dict] = []
        self.initial_capital = 10000.0
        self.current_capital = self.initial_capital
        self._position_entries: list[dict] = []  # B7: 跟踪持仓进出

    async def run(self, strategy: Any, historical_data: list[dict],
                  initial_capital: float = 10000.0) -> dict:
        """
        运行回测

        Args:
            strategy: 策略实例
            historical_data: 历史数据列表
                每项格式: {"symbol": "BTCUSDT", "price": 65000, ...}
            initial_capital: 初始资金

        Returns:
            回测结果
        """
        self.initial_capital = initial_capital
        self.current_capital = initial_capital
        self.results = []
        self._position_entries = []

        # B8: 每根 K 线的组合价值轨迹
        self.equity_curve: list[float] = [initial_capital]

        logger.info(f"回测开始 | 初始资金:{initial_capital} | 数据量:{len(historical_data)}")

        strategy.start()

        for i, data in enumerate(historical_data):
            try:
                signal = await strategy.execute(data)

                if signal:
                    result = await self._process_signal(signal, data)
                    self.results.append(result)

                # B8: 记录每根 K 线的组合价值（含未实现盈亏）
                unrealized = self._calc_unrealized_pnl(data)
                total_value = self.current_capital + unrealized
                self.equity_curve.append(total_value)

            except Exception as e:
                logger.error(f"回测异常 | 索引:{i} | 错误:{e}")

        strategy.stop()

        return self._generate_report()

    def _calc_unrealized_pnl(self, market_data: dict) -> float:
        """B8: 计算未实现盈亏"""
        current_price = market_data.get("price", 0)
        unrealized = 0.0
        for entry in self._position_entries:
            unrealized += (current_price - entry["price"]) * entry["qty"]
        return unrealized

    async def _process_signal(self, signal: dict, market_data: dict) -> dict:
        """处理交易信号"""
        action = signal.get("action")
        price = signal.get("price", market_data.get("price", 0))
        quantity = signal.get("quantity", 0)

        result = {
            "action": action,
            "price": price,
            "quantity": quantity,
            "value": price * quantity,
            "timestamp": market_data.get("timestamp", datetime.now().isoformat()),
        }

        if action == "buy":
            cost = price * quantity
            self.current_capital -= cost
            # B7: 记录持仓
            self._position_entries.append({"price": price, "qty": quantity})
            result["capital_after"] = self.current_capital
            result["realized_pnl"] = 0

        elif action == "sell":
            # B7: 正确计算盈亏 — 对比买入成本和卖出收入
            revenue = price * quantity
            realized_pnl = 0
            sell_qty = quantity
            # FIFO: 从最早的持仓开始平仓
            while sell_qty > 0 and self._position_entries:
                entry = self._position_entries[0]
                if entry["qty"] <= sell_qty:
                    realized_pnl += (price - entry["price"]) * entry["qty"]
                    sell_qty -= entry["qty"]
                    self._position_entries.pop(0)
                else:
                    realized_pnl += (price - entry["price"]) * sell_qty
                    entry["qty"] -= sell_qty
                    sell_qty = 0

            self.current_capital += revenue
            result["capital_after"] = self.current_capital
            result["realized_pnl"] = realized_pnl

        return result

    def _generate_report(self) -> dict:
        """生成回测报告"""
        total_return = (self.current_capital - self.initial_capital) / self.initial_capital

        # B7: 胜率基于已实现盈亏计算
        profitable_trades = 0
        total_trades = 0
        for r in self.results:
            if r.get("action") == "sell":
                total_trades += 1
                if r.get("realized_pnl", 0) > 0:
                    profitable_trades += 1

        win_rate = profitable_trades / total_trades if total_trades > 0 else 0

        # B8: 最大回撤基于完整的权益曲线
        max_drawdown = 0
        peak = self.initial_capital
        for eq in self.equity_curve:
            if eq > peak:
                peak = eq
            drawdown = (peak - eq) / peak
            if drawdown > max_drawdown:
                max_drawdown = drawdown

        return {
            "initial_capital": self.initial_capital,
            "final_capital": self.current_capital,
            "total_return": total_return,
            "total_return_pct": f"{total_return:.2%}",
            "total_trades": total_trades,
            "win_rate": win_rate,
            "win_rate_pct": f"{win_rate:.2%}",
            "max_drawdown": max_drawdown,
            "max_drawdown_pct": f"{max_drawdown:.2%}",
            "equity_curve": self.equity_curve,
            "trade_log": self.results,
        }
