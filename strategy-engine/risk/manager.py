"""
风控管理器
"""
import asyncio
from datetime import datetime, date
from typing import TYPE_CHECKING
from logger import logger
from engine.event import EventEngine, Event, EVENT_RISK_CHECK

if TYPE_CHECKING:
    from engine.main import MainEngine


class RiskManager:
    """
    风控管理器

    职责：
    - 下单前风控检查
    - 策略准入检查
    - 持仓限制检查
    - 亏损限制检查
    - 回撤监控
    """

    def __init__(self, event_engine: EventEngine, main_engine: "MainEngine"):
        self.event_engine = event_engine
        self.main_engine = main_engine

        # 风控参数
        self.max_position_size = 0.1        # 单笔最大仓位比例
        self.max_daily_loss = 0.05          # 单日最大亏损比例
        self.max_drawdown = 0.2             # 最大回撤比例
        self.max_daily_trades = 100         # 单日最大交易次数
        self.max_open_orders = 20           # 最大未完成订单数

        # 运行时数据
        self.daily_trade_count = 0
        self.daily_pnl = 0.0
        self.peak_balance = 0.0
        self._trade_dates: set = set()
        self._blocked_strategies: set = set()

    async def check_order(self, symbol: str, side: str, quantity: float,
                          price: float | None = None) -> tuple[bool, str]:
        """
        下单前风控检查

        Returns:
            (是否通过, 原因)
        """
        # I2: 在检查前确保日期是最新的（即使没有交易也重置）
        self._daily_reset_if_new_day()

        # 1. 每日交易次数检查
        if self.daily_trade_count >= self.max_daily_trades:
            return False, f"超出每日最大交易次数 ({self.max_daily_trades})"

        # 2. 未完成订单数检查
        open_orders = len([
            o for o in self.main_engine.orders.values()
            if o.get("status") in ("pending", "partial")
        ])
        if open_orders >= self.max_open_orders:
            return False, f"超出最大未完成订单数 ({self.max_open_orders})"

        # 3. 日亏损检查
        if not self._check_daily_loss():
            return False, "触发日亏损限制"

        # 4. 回撤检查
        if not self._check_drawdown():
            return False, "触发回撤限制"

        # 5. 仓位大小检查
        account = self.main_engine.get_account()
        if account:
            total_balance = account.get("total_balance", 0)
            if total_balance > 0 and price:
                order_value = quantity * price
                ratio = order_value / total_balance
                if ratio > self.max_position_size:
                    return False, f"单笔仓位超限 ({ratio:.1%} > {self.max_position_size:.1%})"

        return True, "风控检查通过"

    async def check_strategy_allowed(self, strategy_id: str) -> bool:
        """检查策略是否被允许运行"""
        if strategy_id in self._blocked_strategies:
            return False
        return True

    def _check_daily_loss(self) -> bool:
        """检查日亏损"""
        if self.daily_pnl < 0:
            account = self.main_engine.get_account()
            if account:
                total = account.get("total_balance", 1)
                loss_ratio = abs(self.daily_pnl) / total
                if loss_ratio >= self.max_daily_loss:
                    logger.error(
                        f"日亏损超限 | 亏损:{self.daily_pnl} | "
                        f"比例:{loss_ratio:.1%} | 限制:{self.max_daily_loss:.1%}"
                    )
                    return False
        return True

    def _check_drawdown(self) -> bool:
        """检查回撤"""
        account = self.main_engine.get_account()
        if not account:
            return True

        current = account.get("total_balance", 0)
        if current > self.peak_balance:
            self.peak_balance = current

        if self.peak_balance > 0:
            drawdown = (self.peak_balance - current) / self.peak_balance
            if drawdown >= self.max_drawdown:
                logger.error(
                    f"回撤超限 | 回撤:{drawdown:.1%} | "
                    f"限制:{self.max_drawdown:.1%}"
                )
                return False
        return True

    def _daily_reset_if_new_day(self):
        """I2: 如果进入新的一天，重置所有计数器（即使没有交易）"""
        today = date.today()
        if today not in self._trade_dates:
            self._trade_dates = {today}
            self.daily_trade_count = 0
            self.daily_pnl = 0.0
            # I3: 新的一天，解除被封禁的策略
            if self._blocked_strategies:
                logger.info(f"日切，解封所有策略（共 {len(self._blocked_strategies)} 个）")
                self._blocked_strategies.clear()

    def record_trade(self, pnl: float = 0):
        """记录成交"""
        today = date.today()
        if today not in self._trade_dates:
            # 新的一天，重置计数器
            self._trade_dates = {today}
            self.daily_trade_count = 0
            self.daily_pnl = 0.0

        self.daily_trade_count += 1
        self.daily_pnl += pnl

    def block_strategy(self, strategy_id: str):
        """阻止策略运行（风控触发时调用）"""
        self._blocked_strategies.add(strategy_id)
        logger.warning(f"策略被风控阻止 | ID:{strategy_id}")

    def unblock_strategy(self, strategy_id: str):
        """解除策略阻止"""
        self._blocked_strategies.discard(strategy_id)

    async def stop(self):
        """停止风控管理器"""
        pass

    def get_risk_metrics(self) -> dict:
        """获取风控指标"""
        return {
            "daily_trade_count": self.daily_trade_count,
            "daily_pnl": self.daily_pnl,
            "peak_balance": self.peak_balance,
            "max_daily_trades": self.max_daily_trades,
            "max_daily_loss": self.max_daily_loss,
            "max_drawdown": self.max_drawdown,
        }
