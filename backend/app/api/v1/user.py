"""
用户相关 API
"""
from fastapi import APIRouter, HTTPException, Depends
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


def get_current_user(db: Session = Depends(get_db)):
    """JWT依赖 - 获取当前用户"""
    from fastapi import Header
    def _get_current_user(authorization: str = Header(None)):
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="未提供认证令牌")
        token = authorization.replace("Bearer ", "")
        payload = decode_access_token(token)
        if not payload:
            raise HTTPException(status_code=401, detail="令牌无效")
        return payload
    return _get_current_user


@router.post("/login")
async def login(user: UserLogin, db: Session = Depends(get_db)):
    """用户登录"""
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
async def get_current_user_info(db: Session = Depends(get_db)):
    """获取当前用户信息 - 简化版"""
    return {"id": 1, "username": "demo", "email": "demo@example.com"}
