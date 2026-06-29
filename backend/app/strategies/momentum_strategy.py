"""
动量突破策略

逻辑:
- 价格突破 N 日最高价 → 买入 (趋势跟随)
- 价格跌破 N 日最低价 → 卖出止损
- 配合 ATR 动态止损
"""
from typing import Optional
from app.strategies.base import BaseStrategy


class MomentumStrategy(BaseStrategy):
    """
    动量突破策略

    参数:
        lookback: 回看周期 (默认 20)
        quantity: 每次交易数量
        atr_period: ATR 周期 (默认 14)
        atr_stop_mult: ATR 止损倍数 (默认 2.0)
        use_volume_filter: 是否用成交量过滤 (默认 False)
    """

    def __init__(self, strategy_id: str, symbol: str, params: dict):
        super().__init__(strategy_id, symbol, params)
        self.lookback = params.get("lookback", 20)
        self.quantity = params.get("quantity", 0.01)
        self.atr_period = params.get("atr_period", 14)
        self.atr_stop_mult = params.get("atr_stop_mult", 2.0)
        self.use_volume_filter = params.get("use_volume_filter", False)
        self._entry_price = 0.0
        self._in_position = False

    def _calc_atr(self, bars: list[dict], period: int) -> float:
        """计算 ATR (从 OHLC 数据)"""
        if len(bars) < period + 1:
            return 0

        tr_list = []
        for i in range(1, len(bars)):
            high = bars[i].get("high", bars[i].get("close", 0))
            low = bars[i].get("low", bars[i].get("close", 0))
            prev_close = bars[i-1].get("close", 0)
            tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
            tr_list.append(tr)

        if not tr_list:
            return 0
        return sum(tr_list[-period:]) / period

    async def execute(self, market_data: dict) -> Optional[dict]:
        if self.status != "running":
            return None

        prices = market_data.get("prices", [])
        current_price = market_data.get("current_price", 0)

        if len(prices) < self.lookback:
            return None

        # 计算突破价位
        recent_prices = prices[-(self.lookback+1):-1]  # 不包括当前价格
        highest = max(recent_prices)
        lowest = min(recent_prices)

        # 止损逻辑 (如果在持仓中)
        if self._in_position:
            atr = self._calc_atr(
                [{"close": p, "high": p, "low": p} for p in prices[-self.atr_period-1:]],
                self.atr_period
            )
            stop_loss = self._entry_price - atr * self.atr_stop_mult

            if current_price <= stop_loss:
                self._in_position = False
                return {
                    "action": "sell",
                    "quantity": self.quantity,
                    "price": current_price,
                    "reason": f"ATR止损 | 止损价={stop_loss:.2f} | 当前={current_price:.2f}"
                }

        # 突破买入
        if not self._in_position and current_price > highest:
            # 成交量过滤: 当前K线成交量 > 前N根均值
            volume_ok = True
            if self.use_volume_filter:
                volumes = market_data.get("volume_list", [])
                if len(volumes) >= self.lookback:
                    avg_vol = sum(volumes[-self.lookback:]) / self.lookback
                    current_vol = market_data.get("volume", 0)
                    if current_vol < avg_vol * 1.5:
                        volume_ok = False

            if volume_ok:
                self._in_position = True
                self._entry_price = current_price
                return {
                    "action": "buy",
                    "quantity": self.quantity,
                    "price": current_price,
                    "reason": f"动量突破 | {self.lookback}日最高价={highest:.2f} | 当前={current_price:.2f}"
                }

        # 反向突破卖出止盈
        if self._in_position and current_price < lowest:
            self._in_position = False
            return {
                "action": "sell",
                "quantity": self.quantity,
                "price": current_price,
                "reason": f"趋势反转 | 跌破{self.lookback}日最低价={lowest:.2f}"
            }

        return None
