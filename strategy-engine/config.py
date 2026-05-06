"""
策略引擎配置
"""
from pydantic_settings import BaseSettings


class EngineSettings(BaseSettings):
    """引擎配置"""

    # 事件引擎
    EVENT_INTERVAL: int = 1  # 定时器间隔（秒）

    # 数据服务
    DATA_SOURCE: str = "binance"  # 数据源
    DATA_INTERVAL: int = 60  # 行情获取间隔（秒）

    # 风控
    MAX_POSITION_SIZE: float = 0.1
    MAX_DAILY_LOSS: float = 0.05
    MAX_DRAWDOWN: float = 0.2
    MAX_DAILY_TRADES: int = 100
    MAX_OPEN_ORDERS: int = 20

    # 回测
    BACKTEST_INITIAL_CAPITAL: float = 10000.0

    class Config:
        env_file = ".env"
        case_sensitive = True


engine_settings = EngineSettings()
