"""
RSI 均值回归策略

逻辑:
- RSI 低于超卖线 (< 30) → 买入 (超卖反弹)
- RSI 高于超买线 (> 70) → 卖出止盈
- 可配合趋势过滤 (价格高于长期均线时才做多)
"""
from typing import Optional
from app.strategies.base import BaseStrategy
from app.utils.indicators import calculate_rsi, calculate_ema


class RSIStrategy(BaseStrategy):
    """
    RSI 超卖反弹策略

    参数:
        rsi_period: RSI计算周期 (默认 14)
        oversold: 超卖线 (默认 30)
        overbought: 超买线 (默认 70)
        quantity: 每次交易数量
        use_trend_filter: 是否用均线过滤 (默认 True)
        trend_period: 趋势均线周期 (默认 50)
    """

    def __init__(self, strategy_id: str, symbol: str, params: dict):
        super().__init__(strategy_id, symbol, params)
        self.rsi_period = params.get("rsi_period", 14)
        self.oversold = params.get("oversold", 30)
        self.overbought = params.get("overbought", 70)
        self.quantity = params.get("quantity", 0.01)
        self.use_trend_filter = params.get("use_trend_filter", True)
        self.trend_period = params.get("trend_period", 50)
        self._last_signal = None  # 跟踪上次信号，防止重复

    async def execute(self, market_data: dict) -> Optional[dict]:
        if self.status != "running":
            return None

        prices = market_data.get("prices", [])
        current_price = market_data.get("current_price", 0)

        if len(prices) < max(self.rsi_period + 1, self.trend_period):
            return None

        # 计算 RSI
        rsi = calculate_rsi(prices, self.rsi_period)

        # 趋势过滤: 价格在长期均线之上才做多
        if self.use_trend_filter and len(prices) >= self.trend_period:
            trend_ma = calculate_ema(prices, self.trend_period)
            uptrend = current_price > trend_ma
        else:
            uptrend = True

        # 超卖买入
        if rsi <= self.oversold and uptrend:
            if self._last_signal != "buy":
                self._last_signal = "buy"
                return {
                    "action": "buy",
                    "quantity": self.quantity,
                    "price": current_price,
                    "reason": f"RSI超卖反弹 | RSI={rsi:.1f} | 价格={current_price:.2f}"
                }

        # 超买卖出
        elif rsi >= self.overbought:
            if self._last_signal != "sell":
                self._last_signal = "sell"
                return {
                    "action": "sell",
                    "quantity": self.quantity,
                    "price": current_price,
                    "reason": f"RSI超买止盈 | RSI={rsi:.1f} | 价格={current_price:.2f}"
                }

        # RSI 回到中性区域，重置信号
        elif self.oversold < rsi < self.overbought:
            self._last_signal = None

        return None
