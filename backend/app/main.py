"""
道量化 - 后端主入口
"""
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.logger import logger
from app.database.connection import init_db
from app.api.v1 import user, trading, strategy, account, data, dashboard, market, portfolio, exchange

app = FastAPI(
    title="道量化 API",
    description="专业级加密货币量化交易系统",
    version="1.0.0"
)

# CORS 配置 - 生产环境应限定具体域名
allowed_origins = [
    "http://localhost:3000",
    "http://localhost:3001",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:3001",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(user.router, prefix="/api/v1/user", tags=["用户"])
app.include_router(trading.router, prefix="/api/v1/trading", tags=["交易"])
app.include_router(strategy.router, prefix="/api/v1/strategy", tags=["策略"])
app.include_router(account.router, prefix="/api/v1/account", tags=["账户"])
app.include_router(data.router, prefix="/api/v1/data", tags=["数据"])
app.include_router(dashboard.router, prefix="/api/v1/dashboard", tags=["仪表盘"])
app.include_router(market.router, prefix="/api/v1/market", tags=["行情"])
app.include_router(portfolio.router, prefix="/api/v1/portfolio", tags=["资产"])
app.include_router(exchange.router, prefix="/api/v1/exchange", tags=["交易所"])


@app.on_event("startup")
async def startup_event():
    """应用启动时执行"""
    logger.info("🚀 道量化系统启动")
    try:
        init_db()
        logger.info("📦 数据库已初始化")
    except Exception as e:
        logger.warning(f"数据库初始化跳过: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时执行"""
    logger.info("👋 道量化系统关闭")


@app.get("/")
async def root():
    return {
        "name": "道量化",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.websocket("/ws/market")
async def websocket_market(websocket: WebSocket):
    """WebSocket - 实时行情推送（改进版：从交易所获取真实数据）"""
    await websocket.accept()
    try:
        import asyncio
        from app.services.order_service import get_order_service
        service = get_order_service(exchange="binance")
        symbols = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT"]
        while True:
            for sym in symbols:
                ticker = await service.exchange_service.get_ticker(sym)
                if ticker:
                    await websocket.send_json({
                        "type": "price",
                        "symbol": sym,
                        "price": ticker.get("price"),
                        "change_pct": ticker.get("price_change_percent", 0),
                        "high_24h": ticker.get("high_24h", 0),
                        "low_24h": ticker.get("low_24h", 0),
                        "volume_24h": ticker.get("volume_24h", 0),
                    })
                await asyncio.sleep(0.5)
    except Exception:
        pass
    finally:
        await websocket.close()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
