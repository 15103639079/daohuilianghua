"""
策略注册表 - 自动注册已定义的策略
"""
from strategies.manager import strategy_manager
from logger import logger


def register_builtin_strategies():
    """注册内置策略"""
    try:
        from app.strategies.ma_strategy import MAStrategy
        strategy_manager.register("ma_strategy", MAStrategy)
        logger.info("内置策略已注册: ma_strategy")
    except ImportError:
        logger.warning("ma_strategy 导入失败")

    try:
        from app.strategies.grid_strategy import GridStrategy
        strategy_manager.register("grid_strategy", GridStrategy)
        logger.info("内置策略已注册: grid_strategy")
    except ImportError:
        logger.warning("grid_strategy 导入失败")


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
