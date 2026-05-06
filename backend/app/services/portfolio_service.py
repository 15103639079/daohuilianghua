"""
资产管理服务
"""
from typing import List
from app.services.exchange_service import ExchangeService
from app.core.logger import logger


class PortfolioService:
    """资产管理服务"""
    
    def __init__(self, exchange_service: ExchangeService):
        self.exchange_service = exchange_service
    
    async def get_total_balance(self) -> float:
        """获取总资产（USDT计价）"""
        balance = await self.exchange_service.get_balance()
        return balance.get("total_balance", 0.0)
    
    async def get_asset_distribution(self) -> List[dict]:
        """获取资产分布"""
        balance = await self.exchange_service.get_balance()
        assets = balance.get("assets", [])
        
        total_value = sum(asset["value"] for asset in assets)
        distribution = [
            {
                "symbol": asset["symbol"],
                "quantity": asset["quantity"],
                "value": asset["value"],
                "percentage": asset["value"] / total_value * 100 if total_value > 0 else 0
            }
            for asset in assets
        ]
        
        return distribution
    
    async def calculate_pnl(self, entry_value: float, current_value: float) -> dict:
        """
        计算盈亏
        
        Args:
            entry_value: 入场价值
            current_value: 当前价值
        
        Returns:
            盈亏信息
        """
        pnl = current_value - entry_value
        pnl_percent = (pnl / entry_value * 100) if entry_value > 0 else 0
        
        return {
            "pnl": pnl,
            "pnl_percent": pnl_percent,
            "entry_value": entry_value,
            "current_value": current_value
        }
    
    async def get_portfolio_summary(self) -> dict:
        """获取资产组合摘要"""
        total_balance = await self.get_total_balance()
        distribution = await self.get_asset_distribution()
        
        # TODO: 从数据库获取历史数据计算更多指标
        
        return {
            "total_balance": total_balance,
            "asset_count": len(distribution),
            "distribution": distribution,
            "24h_pnl": 0.0,  # TODO: 计算24小时盈亏
            "7d_pnl": 0.0,   # TODO: 计算7天盈亏
            "30d_pnl": 0.0   # TODO: 计算30天盈亏
        }
    
    async def rebalance(self, target_allocation: dict) -> dict:
        """
        资产再平衡
        
        Args:
            target_allocation: 目标资产分配 {"BTC": 0.5, "ETH": 0.3, "USDT": 0.2}
        
        Returns:
            再平衡结果
        """
        logger.info(f"资产再平衡 | 目标分配:{target_allocation}")
        
        # TODO: 计算需要买卖的数量
        # TODO: 执行交易
        
        return {
            "status": "completed",
            "trades": []
        }