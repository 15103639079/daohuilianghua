"""
策略注册表 - 自动注册已定义的策略
"""
import sys
import os
import importlib
# B11: 添加 backend/app 目录到 sys.path 以导入策略
_backend_path = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "backend", "app")
)
if _backend_path not in sys.path:
    sys.path.insert(0, _backend_path)

from strategies.manager import strategy_manager
from logger import logger


def register_builtin_strategies():
    """注册内置策略"""
    # 通过完整文件路径直接加载策略，避免 sys.path 包名冲突
    ma_path = os.path.join(_backend_path, "strategies", "ma_strategy.py")
    if os.path.exists(ma_path):
        try:
            spec = importlib.util.spec_from_file_location("app.strategies.ma_strategy", ma_path)
            ma_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(ma_module)
            strategy_manager.register("ma_strategy", ma_module.MAStrategy)
            logger.info("内置策略已注册: ma_strategy")
        except Exception as e:
            logger.warning(f"ma_strategy 注册失败: {e}")

    grid_path = os.path.join(_backend_path, "strategies", "grid_strategy.py")
    if os.path.exists(grid_path):
        try:
            spec = importlib.util.spec_from_file_location("app.strategies.grid_strategy", grid_path)
            grid_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(grid_module)
            strategy_manager.register("grid_strategy", grid_module.GridStrategy)
            logger.info("内置策略已注册: grid_strategy")
        except Exception as e:
            logger.warning(f"grid_strategy 注册失败: {e}")

    rsi_path = os.path.join(_backend_path, "strategies", "rsi_strategy.py")
    if os.path.exists(rsi_path):
        try:
            spec = importlib.util.spec_from_file_location("app.strategies.rsi_strategy", rsi_path)
            rsi_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(rsi_module)
            strategy_manager.register("rsi_strategy", rsi_module.RSIStrategy)
            logger.info("内置策略已注册: rsi_strategy")
        except Exception as e:
            logger.warning(f"rsi_strategy 注册失败: {e}")

    bb_path = os.path.join(_backend_path, "strategies", "bollinger_strategy.py")
    if os.path.exists(bb_path):
        try:
            spec = importlib.util.spec_from_file_location("app.strategies.bollinger_strategy", bb_path)
            bb_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(bb_module)
            strategy_manager.register("bollinger_strategy", bb_module.BollingerStrategy)
            logger.info("内置策略已注册: bollinger_strategy")
        except Exception as e:
            logger.warning(f"bollinger_strategy 注册失败: {e}")

    mom_path = os.path.join(_backend_path, "strategies", "momentum_strategy.py")
    if os.path.exists(mom_path):
        try:
            spec = importlib.util.spec_from_file_location("app.strategies.momentum_strategy", mom_path)
            mom_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mom_module)
            strategy_manager.register("momentum_strategy", mom_module.MomentumStrategy)
            logger.info("内置策略已注册: momentum_strategy")
        except Exception as e:
            logger.warning(f"momentum_strategy 注册失败: {e}")


def register_strategies_from_directory(directory: str = "strategies"):
    """从目录加载策略"""
    strategy_manager.load_from_directory(directory)


def init_strategies(strategy_dir: str | None = None):
    """初始化所有策略"""
    register_builtin_strategies()

    if strategy_dir:
        register_strategies_from_directory(strategy_dir)

    available = strategy_manager.get_available_types()
    logger.info(f"可用策略: {available}")
