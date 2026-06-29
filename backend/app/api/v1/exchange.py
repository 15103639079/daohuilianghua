"""
交易所管理 API - API Key 配置与测试
"""
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
import os
import re

from app.core.config import settings
from app.core.logger import logger
from app.services.exchange_service import get_exchange_service
from app.api.v1.user import get_current_user_dep

router = APIRouter()


class ExchangeConfig(BaseModel):
    exchange: str = "okx"
    api_key: Optional[str] = None
    api_secret: Optional[str] = None
    passphrase: Optional[str] = None
    testnet: bool = True


@router.get("/config")
async def get_exchange_config(current_user=Depends(get_current_user_dep)):
    """获取当前交易所配置（隐藏密钥）"""
    return {
        "exchange": settings.EXCHANGE_NAME,
        "testnet": settings.EXCHANGE_TESTNET,
        "api_key_set": bool(settings.OKX_API_KEY),
        "api_secret_set": bool(settings.OKX_API_SECRET),
        "passphrase_set": bool(settings.OKX_PASSPHRASE),
        "api_key_preview": f"***{settings.OKX_API_KEY[-4:]}" if settings.OKX_API_KEY and len(settings.OKX_API_KEY) >= 4 else "未设置",
    }


@router.post("/test")
async def test_exchange_connection(config: Optional[ExchangeConfig] = None, current_user=Depends(get_current_user_dep)):
    """测试交易所连接"""
    if config is None:
        exchange_name = settings.EXCHANGE_NAME
        api_key = settings.OKX_API_KEY or ""
        api_secret = settings.OKX_API_SECRET or ""
        passphrase = settings.OKX_PASSPHRASE or ""
        testnet = settings.EXCHANGE_TESTNET
    else:
        exchange_name = config.exchange
        api_key = config.api_key or ""
        api_secret = config.api_secret or ""
        passphrase = config.passphrase or ""
        testnet = config.testnet

    try:
        service = get_exchange_service(exchange_name, api_key, api_secret, testnet=testnet, passphrase=passphrase)

        # 测试加载市场数据
        service.exchange.load_markets()

        # 如果有 API Key，尝试获取余额
        balance_info = None
        if api_key and api_secret:
            try:
                balance = service.exchange.fetch_balance()
                total = sum(v for v in balance["total"].values() if v > 0)
                balance_info = total
            except Exception as e:
                logger.warning(f"获取余额失败: {e}")

        return {
            "success": True,
            "message": f"{exchange_name} 连接成功" + (" (测试网)" if testnet else " (正式网)"),
            "exchange": exchange_name,
            "testnet": testnet,
            "balance": balance_info,
            "markets_loaded": len(service.exchange.markets),
        }
    except Exception as e:
        msg = str(e)
        if exchange_name.lower() == "okx":
            msg += (
                " | 若在国内网络：请在 backend/.env 配置 OKX_HTTP_PROXY=http://127.0.0.1:7890（Clash 等 HTTP 代理端口），"
                "或启动终端前 export HTTPS_PROXY=...（默认已开启 OKX_REQUESTS_TRUST_ENV 读取系统代理）。"
                "仍失败可尝试 OKX_API_HOSTNAME=my.okx.com 或 app.okx.com。"
            )
        return {
            "success": False,
            "message": f"连接失败: {msg}",
            "exchange": exchange_name,
        }


@router.post("/config")
async def update_exchange_config(config: ExchangeConfig, current_user=Depends(get_current_user_dep)):
    """更新交易所配置（写入 .env 文件）"""
    env_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env")
    )
    # 防止路径穿越：确保 .env 在项目目录内
    project_root = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..")
    )
    if not env_path.startswith(project_root):
        raise HTTPException(status_code=400, detail="无效的 .env 路径")

    lines = []
    if os.path.exists(env_path):
        with open(env_path, "r") as f:
            lines = f.readlines()
    else:
        raise HTTPException(status_code=500, detail="未找到 .env 文件")

    def _sanitize_env_value(value: str) -> str:
        """消毒环境变量值：移除换行符和等号，防止破坏 .env 格式"""
        if not value:
            return ""
        return value.replace("\n", "").replace("\r", "").replace("=", "").strip()

    new_lines = []
    for line in lines:
        if line.startswith("OKX_API_KEY="):
            new_lines.append(f"OKX_API_KEY={_sanitize_env_value(config.api_key)}\n")
        elif line.startswith("OKX_API_SECRET="):
            new_lines.append(f"OKX_API_SECRET={_sanitize_env_value(config.api_secret)}\n")
        elif line.startswith("OKX_PASSPHRASE="):
            new_lines.append(f"OKX_PASSPHRASE={_sanitize_env_value(config.passphrase)}\n")
        elif line.startswith("EXCHANGE_NAME="):
            new_lines.append(f"EXCHANGE_NAME={_sanitize_env_value(config.exchange)}\n")
        elif line.startswith("EXCHANGE_TESTNET="):
            new_lines.append(f"EXCHANGE_TESTNET={'true' if config.testnet else 'false'}\n")
        else:
            new_lines.append(line)

    with open(env_path, "w") as f:
        f.writelines(new_lines)

    logger.info("交易所配置已更新")
    return {"success": True, "message": "配置已更新，请重启服务生效"}
