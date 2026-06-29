"""
布林带均值回归策略

逻辑:
- 价格触及下轨 → 买入 (超卖回归)
- 价格触及上轨 → 卖出止盈
- 配合 RSI 确认信号，减少假突破
"""
from typing import Optional
from app.strategies.base import BaseStrategy
from app.utils.indicators import calculate_bollinger_bands, calculate_rsi


class BollingerStrategy(BaseStrategy):
    """
    布林带策略

    参数:
        bb_period: 布林带周期 (默认 20)
        bb_std: 标准差倍数 (默认 2.0)
        quantity: 每次交易数量
        rsi_confirm: 是否用 RSI 确认 (默认 True)
        rsi_period: RSI 周期 (默认 14)
        rsi_oversold: 买入确认 RSI 上限 (默认 40)
        rsi_overbought: 卖出确认 RSI 下限 (默认 60)
    """

    def __init__(self, strategy_id: str, symbol: str, params: dict):
        super().__init__(strategy_id, symbol, params)
        self.bb_period = params.get("bb_period", 20)
        self.bb_std = params.get("bb_std", 2.0)
        self.quantity = params.get("quantity", 0.01)
        self.rsi_confirm = params.get("rsi_confirm", True)
        self.rsi_period = params.get("rsi_period", 14)
        self.rsi_oversold = params.get("rsi_oversold", 40)
        self.rsi_overbought = params.get("rsi_overbought", 60)
        self._in_position = False

    async def execute(self, market_data: dict) -> Optional[dict]:
        if self.status != "running":
            return None

        prices = market_data.get("prices", [])
        current_price = market_data.get("current_price", 0)

        if len(prices) < self.bb_period:
            return None

        # 计算布林带
        bb = calculate_bollinger_bands(prices, self.bb_period, self.bb_std)

        # 确认信号
        rsi_ok = True
        if self.rsi_confirm and len(prices) >= self.rsi_period + 1:
            rsi = calculate_rsi(prices, self.rsi_period)
        else:
            rsi = 50

        # 买入信号: 价格接近或跌破下轨
        if current_price <= bb["lower"] * 1.01 and not self._in_position:
            if not self.rsi_confirm or rsi <= self.rsi_oversold:
                self._in_position = True
                return {
                    "action": "buy",
                    "quantity": self.quantity,
                    "price": current_price,
                    "reason": f"布林下轨反弹 | 下轨={bb['lower']:.2f} | "
                              f"价格={current_price:.2f} | RSI={rsi:.1f}"
                }

        # 卖出信号: 价格触及上轨 或 回到中轨止盈
        if self._in_position and (
            current_price >= bb["upper"] * 0.99 or
            current_price >= bb["middle"]
        ):
            if not self.rsi_confirm or rsi >= self.rsi_overbought:
                self._in_position = False
                return {
                    "action": "sell",
                    "quantity": self.quantity,
                    "price": current_price,
                    "reason": f"布林上轨止盈 | 上轨={bb['upper']:.2f} | "
                              f"价格={current_price:.2f} | RSI={rsi:.1f}"
                }

        return None
