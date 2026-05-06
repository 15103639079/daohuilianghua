"""
策略执行器 - 管理策略生命周期和行情分发
"""
import asyncio
from typing import Any
from datetime import datetime
from logger import logger
from engine.event import (
    EventEngine, Event, EVENT_TICK, EVENT_SIGNAL,
    EVENT_STRATEGY_START, EVENT_STRATEGY_STOP, EVENT_STRATEGY_ERROR
)


class StrategyExecutor:
    """
    策略执行器

    职责：
    - 管理策略实例的注册/注销
    - 将行情数据分发到订阅的策略
    - 执行策略并收集交易信号
    - 将信号转发到主引擎
    """

    def __init__(self, event_engine: EventEngine, main_engine: Any):
        self.event_engine = event_engine
        self.main_engine = main_engine

        # 运行中的策略: strategy_id -> strategy
        self.running_strategies: dict[str, Any] = {}

        # 策略配置: strategy_id -> config
        self.strategy_configs: dict[str, dict] = {}

        # 市场数据订阅: symbol -> [strategy_id]
        self.market_subscribers: dict[str, list[str]] = {}

        # 执行统计
        self.signal_count = 0
        self.error_count = 0
        self.start_times: dict[str, datetime] = {}

    async def register_strategy(self, strategy_id: str, strategy: Any, symbol: str):
        """注册策略"""
        self.running_strategies[strategy_id] = strategy
        self.start_times[strategy_id] = datetime.now()

        # 注册行情订阅
        if symbol not in self.market_subscribers:
            self.market_subscribers[symbol] = []
        if strategy_id not in self.market_subscribers[symbol]:
            self.market_subscribers[symbol].append(strategy_id)

        # 启动策略
        strategy.start()

        # 发布策略启动事件
        await self.event_engine.put(Event(EVENT_STRATEGY_START, {
            "strategy_id": strategy_id,
            "symbol": symbol,
            "time": datetime.now().isoformat()
        }))

        logger.info(f"策略已注册 | ID:{strategy_id} | 交易对:{symbol}")

    async def unregister_strategy(self, strategy_id: str):
        """注销策略"""
        strategy = self.running_strategies.pop(strategy_id, None)
        if not strategy:
            return

        self.start_times.pop(strategy_id, None)

        # 移除行情订阅
        symbol = strategy.symbol
        if symbol in self.market_subscribers:
            self.market_subscribers[symbol] = [
                sid for sid in self.market_subscribers[symbol]
                if sid != strategy_id
            ]
            if not self.market_subscribers[symbol]:
                del self.market_subscribers[symbol]

        # 停止策略
        strategy.stop()

        await self.event_engine.put(Event(EVENT_STRATEGY_STOP, {
            "strategy_id": strategy_id,
            "time": datetime.now().isoformat()
        }))

        logger.info(f"策略已注销 | ID:{strategy_id}")

    async def on_tick(self, tick: dict):
        """
        接收行情数据并分发到策略

        Args:
            tick: 行情数据 {"symbol": "BTCUSDT", "price": 65000, ...}
        """
        symbol = tick.get("symbol", "")
        if not symbol or symbol not in self.market_subscribers:
            return

        for strategy_id in self.market_subscribers[symbol]:
            strategy = self.running_strategies.get(strategy_id)
            if not strategy or strategy.status != "running":
                continue

            try:
                signal = await strategy.execute(tick)

                if signal:
                    self.signal_count += 1
                    logger.info(
                        f"策略信号 | ID:{strategy_id} | "
                        f"动作:{signal.get('action')} | "
                        f"数量:{signal.get('quantity')} | "
                        f"价格:{signal.get('price')}"
                    )

                    # 发布信号事件
                    signal["strategy_id"] = strategy_id
                    signal["symbol"] = symbol
                    await self.event_engine.put(Event(EVENT_SIGNAL, signal))

                    # 发送到主引擎执行
                    await self._execute_signal(signal)

            except Exception as e:
                self.error_count += 1
                logger.error(f"策略执行异常 | ID:{strategy_id} | 错误:{e}")
                await self.event_engine.put(Event(EVENT_STRATEGY_ERROR, {
                    "strategy_id": strategy_id,
                    "error": str(e),
                    "time": datetime.now().isoformat()
                }))

    async def _execute_signal(self, signal: dict):
        """执行交易信号"""
        strategy_id = signal.get("strategy_id")
        symbol = signal.get("symbol")
        action = signal.get("action")
        quantity = signal.get("quantity", 0)
        price = signal.get("price")

        # 通过主引擎下单
        order_id = await self.main_engine.send_order(
            symbol=symbol,
            side=action,
            order_type="market" if not price else "limit",
            quantity=quantity,
            price=price
        )

        if order_id:
            logger.info(f"信号已执行 | 订单ID:{order_id}")
        else:
            logger.warning(f"信号执行失败 | ID:{strategy_id}")

    async def stop(self):
        """停止所有策略"""
        strategy_ids = list(self.running_strategies.keys())
        for strategy_id in strategy_ids:
            await self.unregister_strategy(strategy_id)
        logger.info("所有策略已停止")

    def get_strategy_info(self, strategy_id: str) -> dict | None:
        """获取策略信息"""
        strategy = self.running_strategies.get(strategy_id)
        if not strategy:
            return None

        return {
            "strategy_id": strategy_id,
            "symbol": strategy.symbol,
            "status": strategy.status,
            "total_pnl": strategy.total_pnl,
            "started_at": self.start_times.get(strategy_id),
            "params": strategy.params,
        }

    def get_all_strategy_info(self) -> list[dict]:
        """获取所有策略信息"""
        return [
            self.get_strategy_info(sid)
            for sid in self.running_strategies
            if self.get_strategy_info(sid)
        ]

    def get_stats(self) -> dict:
        """获取执行统计"""
        return {
            "active_strategies": len(self.running_strategies),
            "total_signals": self.signal_count,
            "total_errors": self.error_count,
        }
