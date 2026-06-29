"""
回测模块

提供完整的策略回测与参数优化功能:

组件:
- engine: 回测引擎 (数据加载 → 模拟交易 → 绩效分析)
- data_loader: 历史数据加载器 (OKX API / 本地DB / 缓存)
- sim_exchange: 模拟交易所 (撮合引擎, 手续费, 滑点)
- analyzer: 绩效分析器 (夏普比率, 最大回撤, 胜率等)

用法:
    from backtest.engine import BacktestEngine

    engine = BacktestEngine(initial_capital=10000)
    result = await engine.run(
        strategy_class=MAStrategy,
        symbol="BTCUSDT",
        interval="1h",
        limit=300,
        strategy_params={"fast_period": 10, "slow_period": 30}
    )
"""
from .engine import BacktestEngine, backtest_engine
from .data_loader import HistoricalDataLoader, data_loader
from .sim_exchange import SimExchange
from .analyzer import PerformanceAnalyzer

__all__ = [
    "BacktestEngine",
    "backtest_engine",
    "HistoricalDataLoader",
    "data_loader",
    "SimExchange",
    "PerformanceAnalyzer",
]
