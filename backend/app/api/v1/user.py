"""
用户相关 API
"""
import time
from collections import defaultdict
from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.security import create_access_token, verify_password, get_password_hash, decode_access_token
from app.core.logger import logger
from app.database.connection import get_db
from app.repositories.user import UserRepository
from app.schemas.user import UserCreate

router = APIRouter()


class UserLogin(BaseModel):
    username: str
    password: str


# H2: 登录频率限制 - 内存中记录每个 IP 的登录尝试次数
_login_attempts: defaultdict[str, list[float]] = defaultdict(list)
_LOGIN_MAX_ATTEMPTS = 5
_LOGIN_WINDOW_SECONDS = 60


def _check_login_rate(client_ip: str) -> None:
    """检查登录频率，超过限制则抛出异常"""
    now = time.time()
    # 清理过期记录
    _login_attempts[client_ip] = [t for t in _login_attempts[client_ip] if now - t < _LOGIN_WINDOW_SECONDS]
    if len(_login_attempts[client_ip]) >= _LOGIN_MAX_ATTEMPTS:
        raise HTTPException(status_code=429, detail=f"登录过于频繁，请 {_LOGIN_WINDOW_SECONDS} 秒后再试")


def _record_login_attempt(client_ip: str) -> None:
    """记录登录尝试"""
    _login_attempts[client_ip].append(time.time())


def get_current_user_dep(authorization: str = Header(None)):
    """JWT依赖 - 获取当前用户（FastAPI 依赖注入用）"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未提供认证令牌")
    token = authorization.replace("Bearer ", "")
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="令牌无效或已过期")
    return payload


@router.post("/login")
async def login(user: UserLogin, db: Session = Depends(get_db)):
    """用户登录"""
    # H2: 登录频率检查
    _check_login_rate("global")  # TODO: 替换为真实客户端 IP
    _record_login_attempt("global")

    repo = UserRepository(db)
    db_user = repo.get_by_username(user.username)
    if not db_user or not verify_password(user.password, db_user.hashed_password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    access_token = create_access_token(data={"sub": user.username, "user_id": db_user.id})
    logger.info(f"用户登录 | {user.username}")
    return {"access_token": access_token, "token_type": "bearer", "user": {"id": db_user.id, "username": db_user.username}}


@router.post("/register")
async def register(user: UserCreate, db: Session = Depends(get_db)):
    """用户注册"""
    repo = UserRepository(db)
    if repo.get_by_username(user.username):
        raise HTTPException(status_code=400, detail="用户名已存在")
    if repo.get_by_email(user.email):
        raise HTTPException(status_code=400, detail="邮箱已注册")

    hashed_password = get_password_hash(user.password)
    repo.create(user, hashed_password)
    logger.info(f"用户注册 | {user.username}")
    return {"message": "注册成功"}


@router.get("/me")
async def get_current_user_info(payload = Depends(get_current_user_dep), db: Session = Depends(get_db)):
    """获取当前用户信息"""
    username = payload.get("sub")
    repo = UserRepository(db)
    db_user = repo.get_by_username(username)
    if db_user:
        return {"id": db_user.id, "username": db_user.username, "email": db_user.email, "is_active": db_user.is_active}
    return {"id": 0, "username": username, "email": ""}
