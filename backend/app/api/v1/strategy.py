"""
策略相关 API
"""
import sys
import os
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional, List
from enum import Enum
from app.core.logger import logger
from app.database.connection import get_db
from app.repositories.strategy import StrategyRepository
from app.api.v1.user import get_current_user_dep

router = APIRouter()

# 导入策略引擎
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "strategy-engine"))

from strategies.manager import strategy_manager
from strategies.registry import register_builtin_strategies

# 确保内置策略已注册
register_builtin_strategies()

# I6: 持久化策略存储
_strategy_repo: Optional[StrategyRepository] = None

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


def get_strategy_repo(db) -> StrategyRepository:
    global _strategy_repo
    if _strategy_repo is None:
        _strategy_repo = StrategyRepository(db)
    return _strategy_repo


@router.post("/create", response_model=StrategyResponse)
async def create_strategy(config: StrategyConfig, db=Depends(get_db), current_user=Depends(get_current_user_dep)):
    """创建策略"""
    user_id = current_user.get("user_id", 1)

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
        "user_id": user_id,
        "status": "stopped",
    }

    # I6: 持久化到数据库
    try:
        repo = get_strategy_repo(db)
        repo.save(strategy_id, config.name, config.type, config.symbol, config.params)
    except Exception as e:
        logger.warning(f"策略持久化失败: {e}")

    logger.info(f"策略已创建 | ID:{strategy_id} | 类型:{config.type} | user_id:{user_id}")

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
async def list_strategies(db=Depends(get_db), current_user=Depends(get_current_user_dep)):
    """查询所有策略"""
    user_id = current_user.get("user_id", 1)

    # I6: 启动时从数据库加载持久化的策略
    try:
        repo = get_strategy_repo(db)
        saved = repo.list_all()
        for s in saved:
            sid = s.get("id")
            if sid and sid not in active_strategies:
                cfg = StrategyConfig(name=s["name"], type=s["type"], symbol=s["symbol"], params=s.get("params", {}))
                strat = strategy_manager.create(
                    strategy_type=cfg.type,
                    strategy_id=sid,
                    symbol=cfg.symbol,
                    params=cfg.params,
                )
                if strat:
                    active_strategies[sid] = {
                        "instance": strat,
                        "config": cfg,
                        "user_id": user_id,
                        "status": s.get("status", "stopped"),
                    }
    except Exception as e:
        logger.warning(f"加载持久化策略失败: {e}")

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
async def delete_strategy(strategy_id: str, db=Depends(get_db)):
    """删除策略"""
    if strategy_id not in active_strategies:
        raise HTTPException(status_code=404, detail="策略不存在")

    strategy = active_strategies[strategy_id]["instance"]
    if strategy.status == "running":
        strategy.stop()

    del active_strategies[strategy_id]

    # I6: 从数据库中删除
    try:
        repo = get_strategy_repo(db)
        repo.delete_by_id(strategy_id)
    except Exception as e:
        logger.warning(f"删除持久化策略失败: {e}")

    logger.info(f"策略已删除 | ID:{strategy_id}")
    return {"message": f"策略 {strategy_id} 已删除"}


@router.get("/types")
async def get_strategy_types():
    """获取可用策略类型"""
    types = strategy_manager.get_available_types()
    return {"types": types}


@router.get("/engine/status")
async def get_engine_status():
    """获取策略引擎运行状态"""
    try:
        from app.services.strategy_engine import strategy_engine
        return strategy_engine.get_engine_stats()
    except Exception as e:
        return {"error": str(e)}
