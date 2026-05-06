"""
数据服务配置
"""
from pydantic_settings import BaseSettings


class DataSettings(BaseSettings):
    """数据服务配置"""

    # 交易所
    EXCHANGE: str = "binance"
    TESTNET: bool = True

    # WebSocket
    WS_RECONNECT_INTERVAL: int = 5  # 重连间隔（秒）
    WS_HEARTBEAT_INTERVAL: int = 30  # 心跳间隔

    # 行情采集
    DEFAULT_SYMBOLS: list[str] = ["BTCUSDT", "ETHUSDT"]
    DEFAULT_TIMEFRAMES: list[str] = ["1m", "5m", "1h"]

    # 数据缓存
    CACHE_MAX_SIZE: int = 10000  # 最大缓存 K 线条数
    CACHE_TTL_SECONDS: int = 300  # 缓存过期时间

    # REST API
    REQUEST_TIMEOUT: int = 10
    RATE_LIMIT_DELAY: float = 0.2  # 请求间隔

    # 存储
    STORAGE_TYPE: str = "sqlite"  # sqlite / postgresql
    SQLITE_PATH: str = "./data/market_data.db"

    class Config:
        env_file = ".env"
        case_sensitive = True


data_settings = DataSettings()
