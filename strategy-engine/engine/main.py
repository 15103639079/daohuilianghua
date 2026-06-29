"""
主引擎 - 量化系统核心
参考 vnpy MainEngine 设计
"""
import asyncio
from typing import Any, Callable
from logger import logger
from engine.event import EventEngine, Event, EVENT_LOG, EVENT_TICK, EVENT_ORDER, EVENT_TRADE, EVENT_POSITION, EVENT_ACCOUNT, EVENT_SIGNAL
from engine.executor import StrategyExecutor
from risk.manager import RiskManager


class MainEngine:
    """
    主引擎 - 系统核心

    职责：
    - 管理事件引擎
    - 管理各个子引擎（策略执行、风控、数据等）
    - 提供统一的数据访问接口
    - 协调各模块之间的通信
    """

    def __init__(self, event_engine: EventEngine | None = None):
        # 事件引擎
        self.event_engine = event_engine or EventEngine()

        # 子引擎
        self.strategy_executor: StrategyExecutor | None = None
        self.risk_manager: RiskManager | None = None

        # 数据存储（参考 vnpy OmsEngine）
        self.ticks: dict[str, dict] = {}
        self.orders: dict[str, dict] = {}
        self.trades: dict[str, dict] = {}
        self.positions: dict[str, dict] = {}
        self.accounts: dict[str, dict] = {}

        # 状态
        self._running = False

    async def start(self):
        """启动主引擎"""
        if self._running:
            return

        self._running = True

        # 初始化子引擎
        self.strategy_executor = StrategyExecutor(self.event_engine, self)
        self.risk_manager = RiskManager(self.event_engine, self)

        # 注册数据提供者回调
        self._setup_data_provider()

        # 注册事件处理器
        self._register_event_handlers()

        # 启动事件引擎
        await self.event_engine.start()

        logger.info("🚀 策略引擎主引擎启动完成")

    def _setup_data_provider(self):
        """设置数据提供者 - 将数据服务与策略引擎连接"""
        try:
            import sys
            import os
            ds_path = os.path.join(os.path.dirname(__file__), "..", "..", "data-service")
            if ds_path not in sys.path:
                sys.path.insert(0, ds_path)

            from provider.provider import data_provider
            self.data_provider = data_provider

            # 订阅实时行情 → 转发到事件引擎
            for symbol in ["BTCUSDT", "ETHUSDT"]:
                data_provider.subscribe(symbol, self._on_market_data)

        except ImportError:
            logger.warning("数据服务未找到，行情功能不可用")
            self.data_provider = None

    async def _on_market_data(self, data: dict):
        """接收数据服务的实时行情，转发到事件引擎"""
        data_type = data.get("type", "")
        symbol = data.get("symbol", "")

        if data_type == "ticker":
            event_data = {"symbol": symbol, "price": data.get("price"), **data}
            await self.event_engine.put(Event(EVENT_TICK, event_data))

        elif data_type == "kline":
            event_data = {"symbol": symbol, **data}
            await self.event_engine.put(Event(EVENT_TICK, event_data))

    async def stop(self):
        """停止主引擎"""
        self._running = False

        # 停止子引擎
        if self.strategy_executor:
            await self.strategy_executor.stop()
        if self.risk_manager:
            await self.risk_manager.stop()

        # 停止事件引擎
        await self.event_engine.stop()

        logger.info("🛑 策略引擎主引擎已停止")

    def _register_event_handlers(self):
        """注册事件处理器"""
        self.event_engine.register(EVENT_TICK, self._on_tick)
        self.event_engine.register(EVENT_ORDER, self._on_order)
        self.event_engine.register(EVENT_TRADE, self._on_trade)
        self.event_engine.register(EVENT_POSITION, self._on_position)
        self.event_engine.register(EVENT_ACCOUNT, self._on_account)

    async def _on_tick(self, event: Event):
        """处理行情数据"""
        tick = event.data
        symbol = tick.get("symbol", "")
        if symbol:
            self.ticks[symbol] = tick

            # 转发行情到策略执行器
            if self.strategy_executor:
                await self.strategy_executor.on_tick(tick)

    async def _on_order(self, event: Event):
        """处理订单事件"""
        order = event.data
        order_id = order.get("order_id", "")
        if order_id:
            self.orders[order_id] = order

    async def _on_trade(self, event: Event):
        """处理成交事件"""
        trade = event.data
        trade_id = trade.get("trade_id", "")
        if trade_id:
            self.trades[trade_id] = trade

    async def _on_position(self, event: Event):
        """处理持仓事件"""
        pos = event.data
        symbol = pos.get("symbol", "")
        if symbol:
            self.positions[symbol] = pos

    async def _on_account(self, event: Event):
        """处理账户事件"""
        account = event.data
        account_id = account.get("account_id", "")
        if account_id:
            self.accounts[account_id] = account

    # ---- 数据查询接口 ----

    def get_tick(self, symbol: str) -> dict | None:
        """获取最新行情"""
        return self.ticks.get(symbol)

    def get_order(self, order_id: str) -> dict | None:
        """获取订单"""
        return self.orders.get(order_id)

    def get_all_ticks(self) -> list[dict]:
        """获取所有行情"""
        return list(self.ticks.values())

    def get_all_orders(self) -> list[dict]:
        """获取所有订单"""
        return list(self.orders.values())

    def get_all_positions(self) -> list[dict]:
        """获取所有持仓"""
        return list(self.positions.values())

    def get_account(self, account_id: str = "default") -> dict | None:
        """获取账户信息"""
        return self.accounts.get(account_id)

    # ---- 业务操作 ----

    async def register_strategy(self, strategy_id: str, strategy: Any, symbol: str):
        """注册并启动策略"""
        if not self.strategy_executor:
            raise RuntimeError("主引擎未启动")

        # 风控检查
        if self.risk_manager:
            passed = await self.risk_manager.check_strategy_allowed(strategy_id)
            if not passed:
                logger.warning(f"策略注册被风控拒绝 | ID:{strategy_id}")
                return False

        await self.strategy_executor.register_strategy(strategy_id, strategy, symbol)
        logger.info(f"策略已注册到主引擎 | ID:{strategy_id}")
        return True

    async def unregister_strategy(self, strategy_id: str):
        """注销策略"""
        if self.strategy_executor:
            await self.strategy_executor.unregister_strategy(strategy_id)

    async def send_order(self, symbol: str, side: str, order_type: str,
                         quantity: float, price: float | None = None) -> str | None:
        """
        发送订单（通过风控检查）

        Returns:
            订单ID，失败返回 None
        """
        if self.risk_manager:
            passed, reason = await self.risk_manager.check_order(
                symbol, side, quantity, price
            )
            if not passed:
                logger.warning(f"订单被风控拒绝 | 原因:{reason}")
                return None

        # B10: 使用 UUID 确保订单 ID 唯一
        import uuid
        order_id = f"order_{uuid.uuid4().hex[:16]}"

        order = {
            "order_id": order_id,
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
            "price": price,
            "status": "pending"
        }

        self.orders[order_id] = order

        # 发布订单事件
        await self.event_engine.put(Event(EVENT_ORDER, order))

        return order_id


# 全局单例
main_engine = MainEngine()
