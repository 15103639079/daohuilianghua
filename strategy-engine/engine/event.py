"""
事件引擎 - 基于 vnpy EventEngine 的异步版本
"""
import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable, Awaitable
from datetime import datetime
from logger import logger


@dataclass
class Event:
    """事件对象"""
    type: str
    data: Any = None
    timestamp: datetime = field(default_factory=datetime.now)


# 事件类型常量
EVENT_TICK = "eTick"
EVENT_BAR = "eBar"
EVENT_ORDER = "eOrder"
EVENT_TRADE = "eTrade"
EVENT_POSITION = "ePosition"
EVENT_ACCOUNT = "eAccount"
EVENT_SIGNAL = "eSignal"
EVENT_LOG = "eLog"
EVENT_STRATEGY_START = "eStrategyStart"
EVENT_STRATEGY_STOP = "eStrategyStop"
EVENT_STRATEGY_ERROR = "eStrategyError"
EVENT_RISK_CHECK = "eRiskCheck"
EVENT_TIMER = "eTimer"

HandlerType = Callable[[Event], Awaitable[None]]


class EventEngine:
    """
    异步事件引擎

    参考 vnpy EventEngine 设计：
    - 事件队列 + 处理器分发
    - 支持按类型注册处理器
    - 支持通用处理器（监听所有事件）
    - 定时器事件
    """

    def __init__(self, interval: int = 1):
        self._interval = interval
        self._queue: asyncio.Queue = asyncio.Queue()
        self._active = False
        self._handlers: dict[str, list[HandlerType]] = defaultdict(list)
        self._general_handlers: list[HandlerType] = []
        self._timer_task: asyncio.Task | None = None
        self._process_task: asyncio.Task | None = None

    async def start(self):
        """启动事件引擎"""
        if self._active:
            return

        self._active = True
        self._process_task = asyncio.create_task(self._run())
        self._timer_task = asyncio.create_task(self._run_timer())
        logger.info("事件引擎已启动")

    async def stop(self):
        """停止事件引擎"""
        self._active = False

        if self._process_task:
            self._process_task.cancel()
            try:
                await self._process_task
            except asyncio.CancelledError:
                pass

        if self._timer_task:
            self._timer_task.cancel()
            try:
                await self._timer_task
            except asyncio.CancelledError:
                pass

        logger.info("事件引擎已停止")

    async def put(self, event: Event):
        """放入事件到队列"""
        await self._queue.put(event)

    async def _run(self):
        """处理事件队列"""
        while self._active:
            try:
                event = await asyncio.wait_for(self._queue.get(), timeout=0.1)
                await self._process(event)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break

    async def _process(self, event: Event):
        """处理单个事件"""
        # 分发到类型处理器
        if event.type in self._handlers:
            for handler in self._handlers[event.type]:
                try:
                    await handler(event)
                except Exception as e:
                    logger.error(f"事件处理异常 | 类型:{event.type} | 错误:{e}")

        # 分发到通用处理器
        for handler in self._general_handlers:
            try:
                await handler(event)
            except Exception as e:
                logger.error(f"通用事件处理异常 | 错误:{e}")

    async def _run_timer(self):
        """定时器 - 每隔 interval 秒发送定时事件"""
        while self._active:
            await asyncio.sleep(self._interval)
            if self._active:
                await self.put(Event(EVENT_TIMER))

    def register(self, event_type: str, handler: HandlerType):
        """注册事件处理器"""
        handler_list = self._handlers[event_type]
        if handler not in handler_list:
            handler_list.append(handler)

    def unregister(self, event_type: str, handler: HandlerType):
        """注销事件处理器"""
        if event_type in self._handlers:
            handler_list = self._handlers[event_type]
            if handler in handler_list:
                handler_list.remove(handler)
            if not handler_list:
                del self._handlers[event_type]

    def register_general(self, handler: HandlerType):
        """注册通用处理器（监听所有事件）"""
        if handler not in self._general_handlers:
            self._general_handlers.append(handler)

    def unregister_general(self, handler: HandlerType):
        """注销通用处理器"""
        if handler in self._general_handlers:
            self._general_handlers.remove(handler)
