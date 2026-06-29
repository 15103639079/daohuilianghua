"""
回测引擎 - 整合数据加载、模拟交易所、策略执行、绩效分析

架构:
  HistoricalDataLoader → BacktestEngine → Strategy.execute()
                              ↓
                         SimExchange (撮合)
                              ↓
                      PerformanceAnalyzer (报告)

用法:
  engine = BacktestEngine(initial_capital=10000)
  result = await engine.run(
      strategy_class=MAStrategy,
      symbol="BTCUSDT",
      interval="1h",
      limit=300,
      strategy_params={"fast_period": 10, "slow_period": 30}
  )
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from logger import logger
from .data_loader import data_loader as _data_loader
from .sim_exchange import SimExchange
from .analyzer import PerformanceAnalyzer


class BacktestEngine:
    """
    回测引擎

    工作流程:
    1. 加载历史K线数据
    2. 创建策略实例
    3. 逐根K线执行:
       a. 撮合上根K线的待成交市价单 (使用当前K线开盘价)
       b. 检查限价单是否触发
       c. 构建市场数据 (价格历史 + 当前价)
       d. 执行策略
       e. 处理交易信号
       f. 记录权益
    4. 生成绩效报告
    """

    def __init__(self, initial_capital: float = 10000.0):
        self.initial_capital = initial_capital
        self.sim_exchange = SimExchange(initial_capital)
        self.analyzer = PerformanceAnalyzer()
        self.data_loader = _data_loader

        # 运行时状态
        self.equity_curve: list[float] = []
        self.equity_timestamps: list[str] = []
        self._position_entry_prices: dict[str, list[dict]] = {}  # symbol -> [{qty, price}]

    async def run(
        self,
        strategy_class,
        symbol: str = "BTCUSDT",
        interval: str = "1h",
        limit: int = 300,
        strategy_params: dict = None,
        initial_capital: float = None,
        use_cache: bool = True,
    ) -> dict:
        """
        运行回测

        Args:
            strategy_class: 策略类 (不是实例)
            symbol: 交易对
            interval: K线周期
            limit: K线数量
            strategy_params: 策略参数字典
            initial_capital: 初始资金 (覆盖默认值)
            use_cache: 是否使用数据缓存

        Returns:
            完整的回测报告
        """
        if initial_capital is not None:
            self.initial_capital = initial_capital

        self.sim_exchange.reset(self.initial_capital)
        self.equity_curve = [self.initial_capital]
        self.equity_timestamps = []
        self._position_entry_prices = {}

        # ---- 1. 加载数据 ----
        logger.info(f"回测准备 | {symbol} {interval} | 初始资金: ${self.initial_capital}")
        bars = await self.data_loader.load(
            symbol, interval, limit,
            force_refresh=not use_cache
        )

        if len(bars) < 30:
            logger.error(f"数据不足: 仅 {len(bars)} 条K线, 至少需要30条")
            return {"error": f"数据不足: 仅 {len(bars)} 条K线", "bars_count": len(bars)}

        logger.info(f"回测数据 | {len(bars)} 条K线 | {bars[0]['timestamp']} → {bars[-1]['timestamp']}")

        # ---- 2. 创建策略实例 ----
        strategy_params = strategy_params or {}
        strategy_id = f"backtest_{symbol}_{interval}"
        strategy = strategy_class(strategy_id, symbol, strategy_params)
        strategy.start()

        # ---- 3. 逐根K线回测 ----
        prices_history: list[float] = []

        for i, bar in enumerate(bars):
            current_price = bar["close"]

            # 维护价格历史 (策略计算指标用)
            prices_history.append(current_price)

            # --- 3a. 撮合上根K线的市价单 (用当前K线开盘价, 避免未来函数) ---
            if i > 0:
                self.sim_exchange.match_pending_market_orders(bar)

            # --- 3b. 检查限价单 ---
            self.sim_exchange.match_limit_orders(bar)

            # --- 3c. 构建市场数据 ---
            market_data = {
                "current_price": current_price,
                "symbol": symbol,
                "prices": prices_history.copy(),
                "timestamp": bar["timestamp"],
                "open": bar["open"],
                "high": bar["high"],
                "low": bar["low"],
                "close": bar["close"],
                "volume": bar["volume"],
            }

            # --- 3d. 执行策略 ---
            try:
                signal = await strategy.execute(market_data)
            except Exception as e:
                logger.warning(f"策略执行异常 i={i}: {e}")
                signal = None

            # --- 3e. 处理信号 ---
            if signal:
                await self._process_signal(signal, market_data)

            # --- 3f. 记录权益 ---
            equity = self._calc_equity({symbol: current_price})
            self.equity_curve.append(equity)
            self.equity_timestamps.append(bar["timestamp"])

            # 进度日志
            if i % 50 == 0 and i > 0:
                logger.info(f"回测进度 | {i}/{len(bars)} | 权益: ${equity:.2f}")

        # ---- 4. 平仓 ----
        if self.sim_exchange.account.positions:
            final_bar = bars[-1]
            self._close_all_positions(final_bar["close"], symbol, final_bar["timestamp"])

        strategy.stop()

        # ---- 5. 生成报告 ----
        report = self._generate_report(bars[0]["timestamp"], bars[-1]["timestamp"], symbol, interval)

        logger.info(f"回测完成 | 总收益: {report['total_return_pct']} | "
                    f"夏普: {report['sharpe_ratio']} | 回撤: {report['max_drawdown_pct']} | "
                    f"评级: {report['rating']}")

        return report

    async def _process_signal(self, signal: dict, market_data: dict):
        """处理策略发出的交易信号"""
        action = signal.get("action", "")
        quantity = signal.get("quantity", 0)
        signal_price = signal.get("price")

        if not action or quantity <= 0:
            return

        current_price = market_data.get("current_price", 0)
        symbol = market_data.get("symbol", "")

        # 限价单 vs 市价单
        if signal_price and signal_price > 0:
            self.sim_exchange.place_limit_order(
                symbol, action, quantity, signal_price, current_price
            )
        else:
            self.sim_exchange.place_market_order(
                symbol, action, quantity, current_price
            )

    def _calc_equity(self, prices: dict[str, float]) -> float:
        """计算当前总权益"""
        return self.sim_exchange.get_total_equity(prices)

    def _close_all_positions(self, price: float, symbol: str, timestamp: str):
        """回测结束时平掉所有持仓"""
        pos = self.sim_exchange.account.positions.get(symbol)
        if pos and pos["qty"] > 0:
            self.sim_exchange.place_market_order(symbol, "sell", pos["qty"], price)
            # 撮合最后一批市价单 - 手动模拟成交
            total_value = pos["qty"] * price
            fee = total_value * self.sim_exchange.TAKER_FEE
            self.sim_exchange.account.cash += total_value - fee

            pnl = (price - pos["avg_price"]) * pos["qty"]
            trade = {
                "order_id": "close_all",
                "symbol": symbol,
                "side": "sell",
                "quantity": pos["qty"],
                "price": price,
                "fee": round(fee, 8),
                "value": round(total_value, 2),
                "pnl": round(pnl, 2),
                "timestamp": timestamp,
                "type": "market",
                "note": "回测结束平仓",
            }
            self.sim_exchange.account.trades.append(trade)
            del self.sim_exchange.account.positions[symbol]

    def _generate_report(self, start_time: str, end_time: str,
                         symbol: str, interval: str) -> dict:
        """生成完整回测报告"""
        base_report = self.analyzer.analyze(
            equity_curve=self.equity_curve,
            trades=self.sim_exchange.account.trades,
            initial_capital=self.initial_capital,
            start_time=start_time,
            end_time=end_time,
        )

        # 补充信息
        base_report.update({
            "symbol": symbol,
            "interval": interval,
            "data_points": len(self.equity_curve) - 1,
            "start_time": start_time,
            "end_time": end_time,
            "final_cash": round(self.sim_exchange.account.cash, 2),
            "account_summary": self.sim_exchange.get_account_summary(),
        })

        return base_report

    async def run_optimization(
        self,
        strategy_class,
        symbol: str,
        interval: str,
        limit: int,
        param_grid: dict[str, list],
        initial_capital: float = None,
    ) -> list[dict]:
        """
        网格搜索参数优化

        Args:
            strategy_class: 策略类
            symbol: 交易对
            interval: K线周期
            limit: K线数量
            param_grid: 参数网格 {"fast_period": [5,10,15], "slow_period": [20,30,40]}
            initial_capital: 初始资金

        Returns:
            所有参数组合的回测结果 (按夏普比率排序)
        """
        import itertools

        # 生成所有参数组合
        keys = list(param_grid.keys())
        values = list(param_grid.values())
        combinations = [dict(zip(keys, combo)) for combo in itertools.product(*values)]

        total_combos = len(combinations)
        logger.info(f"参数优化 | {total_combos} 种组合 | {symbol} {interval}")

        results = []
        for idx, params in enumerate(combinations):
            logger.info(f"优化进度 | {idx+1}/{total_combos} | params={params}")
            try:
                report = await self.run(
                    strategy_class=strategy_class,
                    symbol=symbol,
                    interval=interval,
                    limit=limit,
                    strategy_params=params,
                    initial_capital=initial_capital,
                    use_cache=True,  # 优化时复用缓存
                )
                if "error" not in report:
                    results.append({
                        "params": params,
                        "total_return": report["total_return"],
                        "sharpe_ratio": report["sharpe_ratio"],
                        "max_drawdown": report["max_drawdown"],
                        "win_rate": report["win_rate"],
                        "profit_factor": report["profit_factor"],
                        "rating": report["rating"],
                        "total_trades": report["total_trades"],
                    })
            except Exception as e:
                logger.error(f"参数组合失败 | {params}: {e}")

        # 按夏普比率排序
        results.sort(key=lambda x: x["sharpe_ratio"], reverse=True)
        return results


# 全局单例
backtest_engine = BacktestEngine()
