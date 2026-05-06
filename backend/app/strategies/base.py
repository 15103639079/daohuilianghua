"""
策略基类
"""
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
from datetime import datetime
from app.core.logger import logger


class BaseStrategy(ABC):
    """
    策略基类
    
    所有策略必须继承此类并实现 execute 方法
    """
    
    def __init__(self, strategy_id: str, symbol: str, params: dict):
        self.strategy_id = strategy_id
        self.symbol = symbol
        self.params = params
        self.status = "stopped"
        self.created_at = datetime.now()
        self.total_pnl = 0.0
    
    @abstractmethod
    async def execute(self, market_data: dict) -> Optional[dict]:
        """
        执行策略
        
        Args:
            market_data: 市场数据
        
        Returns:
            交易信号，格式: {"action": "buy"|"sell", "quantity": 0.01, "price": 65000}
            如果没有信号返回 None
        """
        pass
    
    def start(self):
        """启动策略"""
        self.status = "running"
        logger.info(f"策略启动 | ID:{self.strategy_id} | 交易对:{self.symbol}")
    
    def stop(self):
        """停止策略"""
        self.status = "stopped"
        logger.info(f"策略停止 | ID:{self.strategy_id}")
    
    def pause(self):
        """暂停策略"""
        self.status = "paused"
        logger.info(f"策略暂停 | ID:{self.strategy_id}")
    
    def update_params(self, new_params: dict):
        """更新策略参数"""
        self.params.update(new_params)
        logger.info(f"策略参数更新 | ID:{self.strategy_id} | 新参数:{new_params}")
    
    def get_info(self) -> Dict[str, Any]:
        """获取策略信息"""
        return {
            "strategy_id": self.strategy_id,
            "symbol": self.symbol,
            "params": self.params,
            "status": self.status,
            "total_pnl": self.total_pnl,
            "created_at": self.created_at.isoformat()
        }