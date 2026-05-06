"""
策略相关 API
"""
import sys
import os
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from enum import Enum
from app.core.logger import logger

router = APIRouter()

# 导入策略引擎
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "strategy-engine"))

from strategies.manager import strategy_manager
from strategies.registry import register_builtin_strategies

# 确保内置策略已注册
register_builtin_strategies()

# 运行中的策略实例: strategy_id -> {"instance": ..., "config": ..., "status": ...}
active_strategies: dict[str, dict] = {}


class StrategyStatus(str, Enum):
    RUNNING = "running"
    STOPPED = "stopped"
    PAUSED = "paused"


class StrategyConfig(BaseModel):
    name: str
    type: str  # ma, grid, rsi, etc.
    symbol: str
    params: dict


class StrategyResponse(BaseModel):
    id: str
    name: str
    type: str
    symbol: str
    status: StrategyStatus
    params: dict
    pnl: float
    created_at: str


@router.post("/create", response_model=StrategyResponse)
async def create_strategy(config: StrategyConfig):
    """创建策略"""
    # 检查策略类型
    available = strategy_manager.get_available_types()
    if config.type not in available:
        raise HTTPException(
            status_code=400,
            detail=f"未知策略类型: {config.type}，可用策略: {available}"
        )

    # 创建策略实例
    strategy_id = f"{config.type}_{config.symbol}"

    strategy = strategy_manager.create(
        strategy_type=config.type,
        strategy_id=strategy_id,
        symbol=config.symbol,
        params=config.params,
    )

    if not strategy:
        raise HTTPException(status_code=500, detail="策略创建失败")

    active_strategies[strategy_id] = {
        "instance": strategy,
        "config": config,
        "status": "stopped",
    }

    logger.info(f"策略已创建 | ID:{strategy_id} | 类型:{config.type}")

    return StrategyResponse(
        id=strategy_id,
        name=config.name,
        type=config.type,
        symbol=config.symbol,
        status=StrategyStatus.STOPPED,
        params=config.params,
        pnl=0.0,
        created_at=strategy.created_at.isoformat() if hasattr(strategy, "created_at") else "",
    )


@router.get("/list", response_model=List[StrategyResponse])
async def list_strategies():
    """查询所有策略"""
    result = []
    for strategy_id, data in active_strategies.items():
        strategy = data["instance"]
        config = data["config"]

        pnl = strategy.total_pnl if hasattr(strategy, "total_pnl") else 0.0
        created = strategy.created_at.isoformat() if hasattr(strategy, "created_at") else ""

        result.append(StrategyResponse(
            id=strategy_id,
            name=config.name,
            type=config.type,
            symbol=config.symbol,
            status=StrategyStatus(strategy.status),
            params=config.params,
            pnl=pnl,
            created_at=created,
        ))
    return result


@router.post("/{strategy_id}/start")
async def start_strategy(strategy_id: str):
    """启动策略"""
    if strategy_id not in active_strategies:
        raise HTTPException(status_code=404, detail="策略不存在")

    strategy = active_strategies[strategy_id]["instance"]
    strategy.start()
    active_strategies[strategy_id]["status"] = "running"

    logger.info(f"策略已启动 | ID:{strategy_id}")
    return {"message": f"策略 {strategy_id} 已启动"}


@router.post("/{strategy_id}/stop")
async def stop_strategy(strategy_id: str):
    """停止策略"""
    if strategy_id not in active_strategies:
        raise HTTPException(status_code=404, detail="策略不存在")

    strategy = active_strategies[strategy_id]["instance"]
    strategy.stop()
    active_strategies[strategy_id]["status"] = "stopped"

    logger.info(f"策略已停止 | ID:{strategy_id}")
    return {"message": f"策略 {strategy_id} 已停止"}


@router.put("/{strategy_id}/config")
async def update_strategy_config(strategy_id: str, config: StrategyConfig):
    """更新策略配置"""
    if strategy_id not in active_strategies:
        raise HTTPException(status_code=404, detail="策略不存在")

    data = active_strategies[strategy_id]
    strategy = data["instance"]
    strategy.update_params(config.params)
    data["config"] = config

    return {"message": f"策略 {strategy_id} 配置已更新"}


@router.delete("/{strategy_id}")
async def delete_strategy(strategy_id: str):
    """删除策略"""
    if strategy_id not in active_strategies:
        raise HTTPException(status_code=404, detail="策略不存在")

    strategy = active_strategies[strategy_id]["instance"]
    if strategy.status == "running":
        strategy.stop()

    del active_strategies[strategy_id]
    logger.info(f"策略已删除 | ID:{strategy_id}")
    return {"message": f"策略 {strategy_id} 已删除"}


@router.get("/types")
async def get_strategy_types():
    """获取可用策略类型"""
    types = strategy_manager.get_available_types()
    return {"types": types}