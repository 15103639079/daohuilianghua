"""
回测引擎
"""
import asyncio
from typing import Any
from datetime import datetime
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

        logger.info(f"回测开始 | 初始资金:{initial_capital} | 数据量:{len(historical_data)}")

        strategy.start()

        for i, data in enumerate(historical_data):
            try:
                signal = await strategy.execute(data)

                if signal:
                    result = await self._process_signal(signal, data)
                    self.results.append(result)

            except Exception as e:
                logger.error(f"回测异常 | 索引:{i} | 错误:{e}")

        strategy.stop()

        return self._generate_report()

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
            result["capital_after"] = self.current_capital

        elif action == "sell":
            revenue = price * quantity
            self.current_capital += revenue
            result["capital_after"] = self.current_capital

        return result

    def _generate_report(self) -> dict:
        """生成回测报告"""
        total_return = (self.current_capital - self.initial_capital) / self.initial_capital

        # 计算胜率
        profitable_trades = 0
        total_trades = 0
        for i in range(1, len(self.results)):
            if self.results[i].get("action") == "sell":
                total_trades += 1
                if self.results[i].get("capital_after", 0) > self.results[i - 1].get("capital_after", 0):
                    profitable_trades += 1

        win_rate = profitable_trades / total_trades if total_trades > 0 else 0

        # 计算最大回撤
        max_drawdown = 0
        peak = self.initial_capital
        for r in self.results:
            cap = r.get("capital_after", 0)
            if cap > peak:
                peak = cap
            drawdown = (peak - cap) / peak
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
            "trade_log": self.results,
        }
