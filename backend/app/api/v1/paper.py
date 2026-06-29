"""
模拟交易 API
"""
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional

from app.database.connection import get_db
from app.api.v1.user import get_current_user_dep
import app.services.paper_order_service as paper_svc

router = APIRouter()


class PaperInit(BaseModel):
    initial_capital: float = 100000.0


class PaperOrderCreate(BaseModel):
    symbol: str
    side: str  # buy / sell
    type: str  # market / limit
    quantity: float
    price: Optional[float] = None


class PaperReset(BaseModel):
    initial_capital: float = 100000.0


@router.post("/init")
async def init_paper_account(body: PaperInit, db: Session = Depends(get_db), current_user=Depends(get_current_user_dep)):
    """初始化模拟账户"""
    user_id = current_user.get("user_id", 1)
    account = paper_svc.get_or_create_account(db, user_id, body.initial_capital)
    return {
        "success": True,
        "account": {
            "user_id": account.user_id,
            "initial_capital": account.initial_capital,
            "current_cash": account.current_cash,
        },
    }


@router.get("/account")
async def get_paper_account(db: Session = Depends(get_db), current_user=Depends(get_current_user_dep)):
    """查询模拟账户信息"""
    user_id = current_user.get("user_id", 1)
    balance = paper_svc.get_balance(user_id)
    return balance


@router.post("/order")
async def create_paper_order(order: PaperOrderCreate, current_user=Depends(get_current_user_dep)):
    """模拟下单"""
    user_id = current_user.get("user_id", 1)
    try:
        result = paper_svc.place_order(
            symbol=order.symbol,
            side=order.side,
            order_type=order.type,
            quantity=order.quantity,
            price=order.price,
            user_id=user_id,
        )
        return {"success": True, "order": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/positions")
async def get_paper_positions(current_user=Depends(get_current_user_dep)):
    """查询模拟持仓"""
    user_id = current_user.get("user_id", 1)
    positions = paper_svc.get_positions(user_id)
    return {"positions": positions}


@router.get("/trades")
async def get_paper_trades(symbol: Optional[str] = None, limit: int = 50, current_user=Depends(get_current_user_dep)):
    """查询模拟成交记录"""
    user_id = current_user.get("user_id", 1)
    trades = paper_svc.get_trades(user_id, limit, symbol)
    return {"trades": trades}


@router.get("/orders")
async def get_paper_orders(symbol: Optional[str] = None, limit: int = 50, current_user=Depends(get_current_user_dep)):
    """查询模拟订单"""
    user_id = current_user.get("user_id", 1)
    orders = paper_svc.get_orders(user_id, symbol, limit)
    return {"orders": orders}


@router.post("/reset")
async def reset_paper_account(body: PaperReset, db: Session = Depends(get_db), current_user=Depends(get_current_user_dep)):
    """重置模拟账户"""
    user_id = current_user.get("user_id", 1)
    account = paper_svc.reset_account(db, user_id, body.initial_capital)
    return {
        "success": True,
        "account": {
            "user_id": account.user_id,
            "initial_capital": account.initial_capital,
            "current_cash": account.current_cash,
        },
    }
