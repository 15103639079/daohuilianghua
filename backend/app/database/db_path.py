"""数据库路径配置 - 数据存储到桌面的机械硬盘"""
import os

# 优先使用环境变量（Docker 挂载路径）
DATABASE_URL = os.environ.get("DATABASE_URL")
MARKET_DATABASE_URL = os.environ.get("MARKET_DATABASE_URL")

# B6: 始终确保 MARKET_DATABASE_URL 有值（即使 DATABASE_URL 从环境变量来）
if not MARKET_DATABASE_URL:
    MARKET_DATABASE_URL = "sqlite:///market_data.db"

if not DATABASE_URL:
    # 本地开发：外部硬盘路径
    EXTERNAL_DRIVE = "/Volumes/机械硬盘/daohui-data"

    # 数据库文件路径
    DATABASE_DIR = os.path.join(EXTERNAL_DRIVE, "database")
    MARKET_DATA_DIR = os.path.join(EXTERNAL_DRIVE, "market-data")
    LOG_DIR = os.path.join(EXTERNAL_DRIVE, "logs")
    BACKUP_DIR = os.path.join(EXTERNAL_DRIVE, "backups")

    try:
        # 确保目录存在
        os.makedirs(DATABASE_DIR, exist_ok=True)
        os.makedirs(MARKET_DATA_DIR, exist_ok=True)
        os.makedirs(LOG_DIR, exist_ok=True)
        os.makedirs(BACKUP_DIR, exist_ok=True)

        # SQLite 数据库路径
        MAIN_DB = os.path.join(DATABASE_DIR, "daohuilianghua.db")
        MARKET_DB = os.path.join(MARKET_DATA_DIR, "market_data.db")

        DATABASE_URL = f"sqlite:///{MAIN_DB}"
        MARKET_DATABASE_URL = f"sqlite:///{MARKET_DB}"
    except OSError:
        # B6: 外部硬盘不存在时回退到当前目录
        DATABASE_URL = "sqlite:///daohuilianghua.db"
        MARKET_DATABASE_URL = "sqlite:///market_data.db"
