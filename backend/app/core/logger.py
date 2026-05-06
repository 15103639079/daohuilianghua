"""
日志系统
"""
import logging
import sys
from pathlib import Path
from loguru import logger

# 移除默认 handler
logger.remove()

# 控制台输出
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
    level="DEBUG",
    colorize=True
)

# 文件输出
log_path = Path("logs")
log_path.mkdir(exist_ok=True)

logger.add(
    log_path / "app_{time:YYYY-MM-DD}.log",
    rotation="00:00",
    retention="30 days",
    compression="zip",
    level="INFO",
    encoding="utf-8"
)

# 交易日志单独记录
logger.add(
    log_path / "trading_{time:YYYY-MM-DD}.log",
    rotation="00:00",
    retention="90 days",
    compression="zip",
    level="INFO",
    encoding="utf-8",
    filter=lambda record: "trading" in record["extra"]
)

__all__ = ["logger"]