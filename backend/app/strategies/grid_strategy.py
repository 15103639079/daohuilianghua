"""
网格策略
"""
from typing import Optional, List
from app.strategies.base import BaseStrategy


class GridStrategy(BaseStrategy):
    """
    网格交易策略
    
    参数:
        grid_size: 网格数量 (默认 10)
        grid_spacing: 网格间距百分比 (默认 0.01 = 1%)
        quantity_per_grid: 每格交易数量 (默认 0.01)
        base_price: 基准价格
    """
    
    def __init__(self, strategy_id: str, symbol: str, params: dict):
        super().__init__(strategy_id, symbol, params)
        self.grid_size = params.get("grid_size", 10)
        self.grid_spacing = params.get("grid_spacing", 0.01)  # 1%
        self.quantity_per_grid = params.get("quantity_per_grid", 0.01)
        self.base_price = params.get("base_price")
        self.grid_levels: List[dict] = []  # 网格线列表
        self._init_grid_levels()
    
    def _init_grid_levels(self):
        """初始化网格线"""
        if not self.base_price:
            return
        
        spacing = self.grid_spacing
        
        for i in range(-self.grid_size, self.grid_size + 1):
            price = self.base_price * (1 + i * spacing)
            self.grid_levels.append({
                "level": i,
                "price": price,
                "side": "buy" if i < 0 else "sell" if i > 0 else None,
                "triggered": False
            })
    
    async def execute(self, market_data: dict) -> Optional[dict]:
        """
        执行策略
        
        Args:
            market_data: 当前市场数据
                {
                    "current_price": 65250,
                    "base_price": 65000  # 可选，用于动态更新基准价
                }
        
        Returns:
            交易信号
        """
        if self.status != "running":
            return None
        
        current_price = market_data.get("current_price")
        
        # 如果没有初始化网格，用当前价格作为基准
        if not self.grid_levels and current_price:
            self.base_price = current_price
            self._init_grid_levels()
        
        # 检查是否触发网格线
        for grid in self.grid_levels:
            # B4: 如果已触发，检查价格是否回穿（重置条件）
            if grid["triggered"]:
                # 买入网格：价格回升到网格线以上 → 重置
                if grid["side"] == "buy" and current_price > grid["price"]:
                    grid["triggered"] = False
                # 卖出网格：价格跌回到网格线以下 → 重置
                elif grid["side"] == "sell" and current_price < grid["price"]:
                    grid["triggered"] = False
                continue

            # 买入网格：价格下跌到网格线
            if grid["side"] == "buy" and current_price <= grid["price"]:
                grid["triggered"] = True
                return {
                    "action": "buy",
                    "quantity": self.quantity_per_grid,
                    "price": current_price,
                    "reason": f"触发买入网格: level={grid['level']}, 价格={grid['price']:.2f}"
                }

            # 卖出网格：价格上涨到网格线
            if grid["side"] == "sell" and current_price >= grid["price"]:
                grid["triggered"] = True
                return {
                    "action": "sell",
                    "quantity": self.quantity_per_grid,
                    "price": current_price,
                    "reason": f"触发卖出网格: level={grid['level']}, 价格={grid['price']:.2f}"
                }
        
        return None
    
    def reset_grid(self):
        """重置网格状态"""
        for grid in self.grid_levels:
            grid["triggered"] = False
    
    def update_base_price(self, new_base_price: float):
        """更新基准价格并重新计算网格"""
        self.base_price = new_base_price
        self.grid_levels = []
        self._init_grid_levels()