"""
系统配置
"""
from pydantic_settings import BaseSettings
from typing import Optional


WEAK_KEYS = {
    "your-secret-key-change-in-production",
    "daohui-secret-key-change-in-production",
    "",
    "<GENERATE_STRONG_KEY_HERE>",
}


class Settings(BaseSettings):
    """系统配置类"""

    # 应用配置
    APP_NAME: str = "道量化"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # API配置
    API_V1_PREFIX: str = "/api/v1"

    # 数据库配置
    DATABASE_URL: Optional[str] = None

    # Redis配置
    REDIS_URL: str = "redis://localhost:6379/0"

    # JWT配置
    SECRET_KEY: Optional[str] = None
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # 交易所API配置
    EXCHANGE_NAME: str = "okx"
    EXCHANGE_API_KEY: Optional[str] = None
    EXCHANGE_API_SECRET: Optional[str] = None
    EXCHANGE_TESTNET: bool = True

    # Binance API
    BINANCE_API_KEY: Optional[str] = None
    BINANCE_API_SECRET: Optional[str] = None

    # OKX API
    OKX_API_KEY: Optional[str] = None
    OKX_API_SECRET: Optional[str] = None
    OKX_PASSPHRASE: Optional[str] = None
    # OKX REST 域名：留空则由 exchange 服务自动尝试多个官方域名（解决部分地区无法访问 www.okx.com）
    OKX_API_HOSTNAME: Optional[str] = None
    # 例 http://127.0.0.1:7890 — 走本地代理访问 OKX
    OKX_HTTP_PROXY: Optional[str] = None
    # 为 True 时 ccxt/requests 会读取系统环境变量中的 HTTP(S)_PROXY（与 Clash/VPN 配合时常用）
    OKX_REQUESTS_TRUST_ENV: bool = True

    # 风控配置
    MAX_POSITION_PERCENT: float = 0.1
    MAX_LOSS_PERCENT: float = 0.05
    MAX_DAILY_TRADES: int = 50
    MAX_POSITION_SIZE: float = 0.3
    MAX_DAILY_LOSS: float = 5000.0
    MAX_DRAWDOWN: float = 0.15

    # 策略配置
    DEFAULT_STRATEGY: str = "ma_strategy"
    STRATEGY_INTERVAL: int = 60

    class Config:
        env_file = ".env"
        case_sensitive = True

    def model_post_init(self, __context) -> None:
        if not self.SECRET_KEY or self.SECRET_KEY in WEAK_KEYS:
            raise ValueError(
                "SECRET_KEY 未配置或使用弱密钥！请生成强密钥：openssl rand -hex 32"
            )


settings = Settings()
