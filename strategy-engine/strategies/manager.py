"""
策略管理器 - 动态加载和管理策略
"""
import importlib
import os
from typing import Type
from pathlib import Path
from logger import logger


class StrategyManager:
    """
    策略管理器

    职责：
    - 扫描和加载策略模块
    - 创建策略实例
    - 管理策略注册表
    """

    def __init__(self):
        # 策略注册表: strategy_type -> strategy_class
        self._registry: dict[str, Type] = {}

    def register(self, strategy_type: str, strategy_class: Type):
        """注册策略类"""
        self._registry[strategy_type] = strategy_class
        logger.info(f"策略已注册 | 类型:{strategy_type}")

    def unregister(self, strategy_type: str):
        """注销策略类"""
        self._registry.pop(strategy_type, None)

    def create(self, strategy_type: str, strategy_id: str, symbol: str,
               params: dict | None = None) -> object | None:
        """
        创建策略实例

        Args:
            strategy_type: 策略类型名称
            strategy_id: 策略实例ID
            symbol: 交易对
            params: 策略参数

        Returns:
            策略实例，失败返回 None
        """
        strategy_class = self._registry.get(strategy_type)
        if not strategy_class:
            logger.error(f"未知策略类型 | 类型:{strategy_type}")
            return None

        try:
            strategy = strategy_class(strategy_id, symbol, params or {})
            logger.info(f"策略实例已创建 | ID:{strategy_id} | 类型:{strategy_type}")
            return strategy
        except Exception as e:
            logger.error(f"策略创建失败 | 类型:{strategy_type} | 错误:{e}")
            return None

    def get_available_types(self) -> list[str]:
        """获取可用的策略类型"""
        return list(self._registry.keys())

    def load_from_directory(self, directory: str):
        """
        从目录自动加载策略模块

        Args:
            directory: 策略文件目录
        """
        strategy_dir = Path(directory)
        if not strategy_dir.exists():
            logger.warning(f"策略目录不存在 | 路径:{directory}")
            return

        for py_file in strategy_dir.glob("*.py"):
            if py_file.name.startswith("_"):
                continue

            module_name = py_file.stem
            try:
                spec = importlib.util.spec_from_file_location(module_name, py_file)
                if spec and spec.loader:
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)

                    # 查找策略类
                    for attr_name in dir(module):
                        attr = getattr(module, attr_name)
                        if (isinstance(attr, type)
                                and attr_name.endswith("Strategy")
                                and attr_name != "BaseStrategy"):
                            # 使用文件名作为策略类型
                            strategy_type = module_name
                            self.register(strategy_type, attr)
                            logger.info(f"策略已自动加载 | 类型:{strategy_type}")

            except Exception as e:
                logger.error(f"加载策略失败 | 文件:{py_file.name} | 错误:{e}")

    def get_strategy_info(self, strategy_type: str) -> dict | None:
        """获取策略类型信息"""
        strategy_class = self._registry.get(strategy_type)
        if not strategy_class:
            return None

        return {
            "type": strategy_type,
            "class": strategy_class.__name__,
            "module": strategy_class.__module__,
        }


# 全局单例
strategy_manager = StrategyManager()
