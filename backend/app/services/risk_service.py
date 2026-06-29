"""
风控服务
"""
from datetime import date
from typing import Optional
from app.core.config import settings
from app.core.logger import logger


class RiskService:
    """风控服务"""

    def __init__(self):
        self.max_position_size = settings.MAX_POSITION_SIZE
        self.max_daily_loss = settings.MAX_DAILY_LOSS
        self.max_drawdown = settings.MAX_DRAWDOWN
        # I1/I2: 跟踪当日盈亏和峰值余额，支持每日重置
        self._daily_pnl = 0.0
        self._peak_balance = 0.0
        self._last_reset_date = date.today()

    def _daily_reset_if_new_day(self):
        """检查是否跨日，自动重置日级计数器"""
        today = date.today()
        if today != self._last_reset_date:
            logger.info(f"风控日重置 | 日期:{today} | 昨日PNL:{self._daily_pnl:.2f}")
            self._daily_pnl = 0.0
            self._peak_balance = 0.0
            self._last_reset_date = today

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
        # I2: 每日重置
        self._daily_reset_if_new_day()

        order_value = quantity * price
        position_ratio = order_value / total_balance if total_balance > 0 else 1

        # 初始化峰值
        if self._peak_balance == 0:
            self._peak_balance = total_balance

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

        # I1: 检查日亏损
        daily_loss = abs(min(self._daily_pnl, 0))
        loss_ratio = daily_loss / total_balance if total_balance > 0 else 0
        if loss_ratio >= self.max_daily_loss:
            logger.warning(
                f"触发日亏损限制 | 日亏损:{daily_loss:.2f} | "
                f"亏损比例:{loss_ratio:.2%} | 最大允许:{self.max_daily_loss:.2%}"
            )
            return {
                "passed": False,
                "reason": f"今日亏损超过限制 {self.max_daily_loss:.2%}"
            }

        # I1: 检查回撤
        if self._peak_balance > 0:
            drawdown = (self._peak_balance - total_balance) / self._peak_balance
            if drawdown >= self.max_drawdown:
                logger.warning(
                    f"触发回撤限制 | 回撤:{drawdown:.2%} | 最大允许:{self.max_drawdown:.2%}"
                )
                return {
                    "passed": False,
                    "reason": f"回撤超过限制 {self.max_drawdown:.2%}"
                }

        # 更新峰值
        if total_balance > self._peak_balance:
            self._peak_balance = total_balance

        logger.info(f"风控通过 | 交易对:{symbol} | 仓位比例:{position_ratio:.2%}")

        return {
            "passed": True,
            "reason": "风控检查通过"
        }

    def record_pnl(self, pnl: float):
        """记录盈亏"""
        self._daily_pnl += pnl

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
        self._daily_reset_if_new_day()
        return {
            "current_position_ratio": 0.05,
            "daily_pnl": self._daily_pnl,
            "daily_loss_ratio": abs(min(self._daily_pnl, 0)) / max(self._peak_balance, 1),
            "drawdown": (self._peak_balance - 10000) / self._peak_balance if self._peak_balance > 0 else 0,
            "peak_balance": self._peak_balance,
            "risk_level": "low"
        }
