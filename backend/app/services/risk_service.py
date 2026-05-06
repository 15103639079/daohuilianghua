"""
风控服务
"""
from typing import Optional
from app.core.config import settings
from app.core.logger import logger


class RiskService:
    """风控服务"""
    
    def __init__(self):
        self.max_position_size = settings.MAX_POSITION_SIZE
        self.max_daily_loss = settings.MAX_DAILY_LOSS
        self.max_drawdown = settings.MAX_DRAWDOWN
    
    async def check_order_risk(self, symbol: str, side: str, quantity: float,
                               price: float, total_balance: float) -> dict:
        """
        检查订单风险
        
        Args:
            symbol: 交易对
            side: buy 或 sell
            quantity: 数量
            price: 价格
            total_balance: 总余额
        
        Returns:
            风控检查结果
        """
        order_value = quantity * price
        position_ratio = order_value / total_balance
        
        # 检查仓位大小
        if position_ratio > self.max_position_size:
            logger.warning(
                f"仓位过大 | 交易对:{symbol} | 仓位比例:{position_ratio:.2%} | "
                f"最大允许:{self.max_position_size:.2%}"
            )
            return {
                "passed": False,
                "reason": f"仓位超过最大限制 {self.max_position_size:.2%}"
            }
        
        # TODO: 检查日亏损
        # TODO: 检查回撤
        
        logger.info(f"风控通过 | 交易对:{symbol} | 仓位比例:{position_ratio:.2%}")
        
        return {
            "passed": True,
            "reason": "风控检查通过"
        }
    
    async def check_daily_loss(self, daily_pnl: float, total_balance: float) -> bool:
        """
        检查日亏损
        
        Args:
            daily_pnl: 今日盈亏
            total_balance: 总余额
        
        Returns:
            是否超过日亏损限制
        """
        loss_ratio = abs(min(daily_pnl, 0)) / total_balance
        
        if loss_ratio >= self.max_daily_loss:
            logger.error(
                f"触发日亏损限制 | 日亏损:{daily_pnl} | "
                f"亏损比例:{loss_ratio:.2%} | 最大允许:{self.max_daily_loss:.2%}"
            )
            return False
        
        return True
    
    async def check_drawdown(self, current_balance: float, peak_balance: float) -> bool:
        """
        检查回撤
        
        Args:
            current_balance: 当前余额
            peak_balance: 峰值余额
        
        Returns:
            是否超过回撤限制
        """
        drawdown = (peak_balance - current_balance) / peak_balance
        
        if drawdown >= self.max_drawdown:
            logger.error(
                f"触发回撤限制 | 回撤:{drawdown:.2%} | "
                f"最大允许:{self.max_drawdown:.2%}"
            )
            return False
        
        return True
    
    async def get_risk_metrics(self) -> dict:
        """获取风控指标"""
        # TODO: 从数据库计算风控指标
        return {
            "current_position_ratio": 0.05,
            "daily_pnl": 100.0,
            "daily_loss_ratio": 0.01,
            "drawdown": 0.03,
            "risk_level": "low"
        }