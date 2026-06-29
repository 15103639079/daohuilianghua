"""
回测 API - 策略回测与参数优化

端点:
  POST /backtest/run          - 运行单次回测
  POST /backtest/optimize     - 参数网格搜索优化
  GET  /backtest/data/{symbol} - 获取可用历史数据信息
  GET  /backtest/results       - 查询历史回测结果
"""
import sys
import os
import uuid
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

from app.api.v1.user import get_current_user_dep

router = APIRouter()

# 添加 strategy-engine 到 path
_engine_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "strategy-engine")
if _engine_path not in sys.path:
    sys.path.insert(0, _engine_path)

from strategies.registry import strategy_manager, register_builtin_strategies
from backtest.engine import BacktestEngine
from backtest.data_loader import data_loader

# 确保策略已注册
register_builtin_strategies()

# 存储回测结果 (内存中)
_backtest_results: dict[str, dict] = {}


class BacktestRequest(BaseModel):
    strategy_type: str  # ma_strategy, rsi_strategy, grid_strategy 等
    symbol: str = "BTCUSDT"
    interval: str = "1h"  # 1m, 5m, 15m, 1h, 4h, 1d
    limit: int = 300
    initial_capital: float = 10000.0
    params: dict = {}


class OptimizeRequest(BaseModel):
    strategy_type: str
    symbol: str = "BTCUSDT"
    interval: str = "1h"
    limit: int = 300
    initial_capital: float = 10000.0
    param_grid: dict  # {"fast_period": [5,10,15], "slow_period": [20,30,40]}


@router.post("/run")
async def run_backtest(req: BacktestRequest):
    """运行单次回测"""
    # 检查策略是否存在
    available = strategy_manager.get_available_types()
    if req.strategy_type not in available:
        raise HTTPException(
            status_code=400,
            detail=f"未知策略: {req.strategy_type}，可用: {available}"
        )

    strategy_class = strategy_manager._registry.get(req.strategy_type)
    if not strategy_class:
        raise HTTPException(status_code=500, detail="策略类获取失败")

    # 创建引擎并运行
    engine = BacktestEngine(initial_capital=req.initial_capital)

    try:
        result = await engine.run(
            strategy_class=strategy_class,
            symbol=req.symbol,
            interval=req.interval,
            limit=req.limit,
            strategy_params=req.params,
            initial_capital=req.initial_capital,
        )

        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])

        # 保存结果
        result_id = str(uuid.uuid4())[:8]
        result["id"] = result_id
        result["strategy_type"] = req.strategy_type
        result["params"] = req.params
        result["created_at"] = datetime.now().isoformat()
        _backtest_results[result_id] = result

        # limit the cached results to 100
        if len(_backtest_results) > 100:
            oldest = list(_backtest_results.keys())[0]
            del _backtest_results[oldest]

        return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"回测失败: {str(e)}")


@router.post("/optimize")
async def optimize_strategy(req: OptimizeRequest):
    """参数网格搜索优化"""
    available = strategy_manager.get_available_types()
    if req.strategy_type not in available:
        raise HTTPException(
            status_code=400,
            detail=f"未知策略: {req.strategy_type}，可用: {available}"
        )

    strategy_class = strategy_manager._registry.get(req.strategy_type)
    if not strategy_class:
        raise HTTPException(status_code=500, detail="策略类获取失败")

    engine = BacktestEngine(initial_capital=req.initial_capital)

    try:
        results = await engine.run_optimization(
            strategy_class=strategy_class,
            symbol=req.symbol,
            interval=req.interval,
            limit=req.limit,
            param_grid=req.param_grid,
            initial_capital=req.initial_capital,
        )

        return {
            "strategy_type": req.strategy_type,
            "symbol": req.symbol,
            "interval": req.interval,
            "total_combinations": len(req.param_grid.get(list(req.param_grid.keys())[0] if req.param_grid else "", [])) ** len(req.param_grid) if req.param_grid else 0,
            "results": results,
            "best": results[0] if results else None,
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"优化失败: {str(e)}")


@router.get("/data/{symbol}")
async def get_data_info(symbol: str, interval: str = Query(default="1h")):
    """获取可用历史数据的信息 (不实际加载全部数据)"""
    bars = await data_loader.load(symbol, interval, limit=5, force_refresh=False)
    count = len(bars)
    info = {
        "symbol": symbol,
        "interval": interval,
        "available": count > 0,
        "sample_count": count,
    }
    if bars:
        info["first_bar"] = bars[0]["timestamp"]
        info["last_bar"] = bars[-1]["timestamp"]
        info["latest_price"] = bars[-1]["close"]
    return info


@router.get("/results")
async def get_backtest_results(limit: int = Query(default=20)):
    """获取历史回测结果列表"""
    results = list(_backtest_results.values())
    results.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return {
        "total": len(results),
        "results": results[:limit],
    }


@router.get("/results/{result_id}")
async def get_backtest_result(result_id: str):
    """获取单个回测结果详情"""
    result = _backtest_results.get(result_id)
    if not result:
        raise HTTPException(status_code=404, detail="回测结果不存在")
    return result


@router.get("/strategies")
async def get_backtest_strategies():
    """获取可用于回测的策略列表及建议参数"""
    available = strategy_manager.get_available_types()
    default_params = {
        "ma_strategy": {
            "description": "双均线金叉死叉策略",
            "params": {"fast_period": 10, "slow_period": 30, "quantity": 0.01},
            "param_grid": {
                "fast_period": [5, 10, 15, 20],
                "slow_period": [20, 30, 40, 60],
                "quantity": [0.01],
            },
        },
        "grid_strategy": {
            "description": "网格交易策略",
            "params": {"grid_size": 10, "grid_spacing": 0.01, "quantity_per_grid": 0.01},
            "param_grid": {
                "grid_size": [5, 10, 20],
                "grid_spacing": [0.005, 0.01, 0.02],
                "quantity_per_grid": [0.01],
            },
        },
        "rsi_strategy": {
            "description": "RSI 超卖反弹策略",
            "params": {"rsi_period": 14, "oversold": 30, "overbought": 70, "quantity": 0.01},
            "param_grid": {
                "rsi_period": [7, 14, 21],
                "oversold": [20, 25, 30, 35],
                "overbought": [65, 70, 75, 80],
                "quantity": [0.01],
            },
        },
        "bollinger_strategy": {
            "description": "布林带均值回归策略",
            "params": {"bb_period": 20, "bb_std": 2.0, "quantity": 0.01},
            "param_grid": {
                "bb_period": [10, 20, 30],
                "bb_std": [1.5, 2.0, 2.5],
                "quantity": [0.01],
            },
        },
        "momentum_strategy": {
            "description": "动量突破策略",
            "params": {"lookback": 20, "atr_period": 14, "atr_stop_mult": 2.0, "quantity": 0.01},
            "param_grid": {
                "lookback": [10, 20, 30, 50],
                "atr_stop_mult": [1.5, 2.0, 2.5, 3.0],
                "quantity": [0.01],
            },
        },
    }
    return {
        "strategies": [
            {"type": t, **(default_params.get(t, {"description": "", "params": {}, "param_grid": {}}))}
            for t in available
        ]
    }
