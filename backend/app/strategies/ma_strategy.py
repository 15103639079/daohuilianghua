"""
均线策略
"""
from typing import Optional
from app.strategies.base import BaseStrategy
from app.utils.indicators import calculate_ma, calculate_sma


class MAStrategy(BaseStrategy):
    """
    双均线策略
    
    参数:
        fast_period: 快均线周期 (默认 10)
        slow_period: 慢均线周期 (默认 20)
        quantity: 交易数量
    """
    
    def __init__(self, strategy_id: str, symbol: str, params: dict):
        super().__init__(strategy_id, symbol, params)
        self.fast_period = params.get("fast_period", 10)
        self.slow_period = params.get("slow_period", 20)
        self.quantity = params.get("quantity", 0.01)
    
    async def execute(self, market_data: dict) -> Optional[dict]:
        """
        执行策略
        
        Args:
            market_data: 包含价格历史数据
                {
                    "prices": [65000, 65100, 65200, ...],
                    "current_price": 65250
                }
        
        Returns:
            交易信号
        """
        if self.status != "running":
            return None
        
        prices = market_data.get("prices", [])
        current_price = market_data.get("current_price")
        
        if len(prices) < self.slow_period:
            return None
        
        # 计算快慢均线
        fast_ma = calculate_ma(prices, self.fast_period)
        slow_ma = calculate_ma(prices, self.slow_period)
        
        # 之前的均线值（用于判断交叉）
        prev_fast_ma = calculate_ma(prices[:-1], self.fast_period)
        prev_slow_ma = calculate_ma(prices[:-1], self.slow_period)
        
        # 金叉：快均线从下向上穿越慢均线 -> 买入
        if prev_fast_ma <= prev_slow_ma and fast_ma > slow_ma:
            return {
                "action": "buy",
                "quantity": self.quantity,
                "price": current_price,
                "reason": f"金叉信号: 快MA={fast_ma:.2f}, 慢MA={slow_ma:.2f}"
            }
        
        # 死叉：快均线从上向下穿越慢均线 -> 卖出
        if prev_fast_ma >= prev_slow_ma and fast_ma < slow_ma:
            return {
                "action": "sell",
                "quantity": self.quantity,
                "price": current_price,
                "reason": f"死叉信号: 快MA={fast_ma:.2f}, 慢MA={slow_ma:.2f}"
            }
        
        return None