"""
策略执行引擎 - 事件驱动，OKX 价格推送即时触发策略
"""
import asyncio
from datetime import datetime, timezone
from typing import Optional

from app.core.logger import logger
from app.services.okx_realtime import get_okx_service


class StrategyEngine:
    """
    策略执行引擎 — 事件驱动模式

    工作方式：
    - 不再定时轮询，而是注册为 OKX 价格广播的回调
    - 每次 OKX WebSocket 推送新价格 → 立即触发所有订阅该币种策略的 execute()
    - OKX 推送频率约 100~500ms，即最大能力实时跟随
    - 每个策略对同一价格只触发一次（去重锁）
    """

    def __init__(self):
        self._running = False
        self._exec_task: Optional[asyncio.Task] = None

        # 执行锁：{strategy_id: asyncio.Event} — 防止同一策略重复执行
        self._locks: dict[str, asyncio.Lock] = {}

        # 价格历史缓存（MA 策略用）
        self._price_history: dict[str, list[float]] = {}

        self._use_paper = True  # 默认使用模拟交易

    async def start(self):
        """启动策略引擎 — 注册为 OKX 价格回调"""
        if self._running:
            return
        self._running = True

        okx_svc = get_okx_service()
        # 注册同步回调（内部会 asyncio.create_task 异步执行）
        okx_svc.on_broadcast(self._on_price_update_sync)

        logger.info("🤖 策略执行引擎已启动（事件驱动模式）")

    async def stop(self):
        """停止策略引擎"""
        self._running = False
        if self._exec_task:
            self._exec_task.cancel()
            try:
                await self._exec_task
            except asyncio.CancelledError:
                pass
        self._locks.clear()
        logger.info("🛑 策略执行引擎已停止")

    def _on_price_update_sync(self, ticker: dict):
        """
        OKX 价格广播回调 — 同步版本（被 OKX 服务直接调用）
        立即将策略执行提交到事件循环，不阻塞广播
        """
        if not self._running:
            return

        okx_sym = ticker.get("symbol", "")
        current_price = ticker.get("price", 0)
        if current_price <= 0:
            return

        # 转换为前端格式
        symbol = okx_sym.replace("-", "")

        # 更新价格历史
        if symbol not in self._price_history:
            self._price_history[symbol] = []
        self._price_history[symbol].append(current_price)
        if len(self._price_history[symbol]) > 200:
            self._price_history[symbol] = self._price_history[symbol][-200:]

        # 查找匹配的策略
        from app.api.v1.strategy import active_strategies

        targets = []
        for sid, data in active_strategies.items():
            if data["status"] != "running":
                continue
            config = data["config"]
            if config.symbol == symbol or config.symbol.replace("USDT", "") == symbol.replace("USDT", ""):
                targets.append((sid, data))

        if not targets:
            return

        # 提交到事件循环异步执行
        for sid, data in targets:
            if sid not in self._locks:
                self._locks[sid] = asyncio.Lock()

            # 如果该策略正在执行中，跳过（不排队，确保实时性）
            if self._locks[sid].locked():
                continue

            asyncio.create_task(self._execute_strategy(sid, data, symbol, current_price))

    async def _execute_strategy(self, strategy_id: str, data: dict, symbol: str, current_price: float):
        """执行单个策略（异步，不阻塞价格回调）"""
        async with self._locks[strategy_id]:
            try:
                strategy = data["instance"]
                config = data["config"]

                if strategy.status != "running":
                    return

                # 构建市场数据
                market_data = {"current_price": current_price, "symbol": symbol}

                # MA 策略需要价格历史
                if config.type == "ma_strategy":
                    prices = self._price_history.get(symbol, [])
                    if len(prices) > 20:  # 至少需要足够的价格点
                        market_data["prices"] = prices

                # 执行策略
                signal = await strategy.execute(market_data)

                if signal:
                    await self._execute_signal(strategy_id, signal, symbol, data)

            except Exception as e:
                logger.error(f"策略执行失败 | {strategy_id}: {e}")
            finally:
                pass  # 锁会自动释放

    async def _execute_signal(self, strategy_id: str, signal: dict, symbol: str, data: dict):
        """执行交易信号"""
        action = signal.get("action", "")
        quantity = signal.get("quantity", 0)
        price = signal.get("price", 0)

        if not quantity or quantity <= 0:
            return

        logger.info(
            f"策略信号 | {strategy_id} | {action} {quantity} {symbol} @ {price:.2f} | "
            f"原因: {signal.get('reason', '')}"
        )

        try:
            if self._use_paper:
                import app.services.paper_order_service as paper_svc

                user_id = data.get("user_id", 1)

                result = paper_svc.place_order(
                    symbol=symbol,
                    side=action,
                    order_type="market",
                    quantity=quantity,
                    user_id=user_id,
                )
                logger.info(
                    f"模拟成交 | {action} {quantity} {symbol} @ {result.get('avg_price', 0):.2f}"
                )
                # 更新策略 PnL
                strategy = data["instance"]
                if hasattr(strategy, "total_pnl") and result.get("pnl"):
                    strategy.total_pnl += result["pnl"]
            else:
                from app.services.order_service import get_order_service
                order_svc = get_order_service()
                result = await order_svc.place_order(
                    symbol=symbol,
                    side=action,
                    order_type="market",
                    quantity=quantity,
                    price=price,
                    user_id=data.get("user_id", 1),
                )
                logger.info(f"真实成交 | {action} {quantity} {symbol}")
        except Exception as e:
            logger.error(f"信号执行失败 | {strategy_id}: {e}")

    def get_engine_stats(self) -> dict:
        """获取引擎统计"""
        from app.api.v1.strategy import active_strategies

        running = sum(1 for d in active_strategies.values() if d["status"] == "running")
        total = len(active_strategies)

        return {
            "engine_running": self._running,
            "mode": "event-driven",
            "total_strategies": total,
            "running_strategies": running,
        }


# 全局单例
strategy_engine = StrategyEngine()
