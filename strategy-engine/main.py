"""
道量化 - 策略引擎入口
"""
import asyncio
import sys
import os

# 添加项目根目录到 path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from logger import logger
from engine.event import EventEngine
from engine.main import MainEngine
from strategies.registry import init_strategies


async def main():
    """主函数"""
    logger.info("=" * 50)
    logger.info("道量化 - 策略引擎")
    logger.info("=" * 50)

    # 初始化策略
    init_strategies(
        strategy_dir=os.path.join(os.path.dirname(__file__), "..", "backend", "app", "strategies")
    )

    # 创建主引擎
    engine = MainEngine()

    try:
        # 启动引擎
        await engine.start()
        logger.info("策略引擎运行中... (Ctrl+C 停止)")

        # 保持运行
        while True:
            await asyncio.sleep(1)

    except KeyboardInterrupt:
        logger.info("收到停止信号")
    finally:
        await engine.stop()
        logger.info("策略引擎已退出")


if __name__ == "__main__":
    asyncio.run(main())
