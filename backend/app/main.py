"""
道量化 - 后端主入口
"""
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
import json
from app.core.config import settings
from app.core.logger import logger
from app.database.connection import init_db
from app.api.v1 import user, trading, strategy, account, data, dashboard, market, portfolio, exchange, paper, backtest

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
    allow_origins=allowed_origins,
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
app.include_router(paper.router, prefix="/api/v1/paper", tags=["模拟交易"])
app.include_router(backtest.router, prefix="/api/v1/backtest", tags=["回测"])


# ---- OKX WebSocket 实时行情 ----
_okx_ws_clients: list[WebSocket] = []
# K线订阅: {client_websocket: {symbol_interval_set}}
_kline_subscriptions: dict[WebSocket, set[str]] = {}


def _broadcast_okx_price(ticker: dict):
    """将 OKX 实时价格广播给所有 WebSocket 客户端"""
    price = ticker.get("price", 0)
    open_24h = ticker.get("open_24h", 0)
    change_pct = round((price - open_24h) / open_24h * 100, 2) if open_24h > 0 else ticker.get("price_change_pct", 0)

    msg = {
        "type": "price",
        "symbol": ticker["symbol"],
        "price": ticker["price"],
        "bid": ticker["bid"],
        "ask": ticker["ask"],
        "open_24h": open_24h,
        "change_pct": change_pct,
        "high_24h": ticker["high_24h"],
        "low_24h": ticker["low_24h"],
        "volume_24h": ticker["volume_24h"],
    }

    dead = []
    for ws in _okx_ws_clients:
        import asyncio
        try:
            asyncio.get_running_loop().create_task(ws.send_json(msg))
        except Exception:
            dead.append(ws)
    for d in dead:
        if d in _okx_ws_clients:
            _okx_ws_clients.remove(d)


def _broadcast_kline(kline: dict):
    """将 OKX K 线数据推送给订阅的客户端"""
    from app.services.okx_realtime import get_okx_service
    okx_svc = get_okx_service()

    sub_key = f"{kline['symbol']}_{kline['interval']}"
    msg = {
        "type": "kline",
        "symbol": kline["symbol"],
        "interval": kline["interval"],
        "data": {
            "time": kline["time"],
            "open": kline["open"],
            "high": kline["high"],
            "low": kline["low"],
            "close": kline["close"],
            "volume": kline["volume"],
        },
    }

    dead = []
    for ws, subs in _kline_subscriptions.items():
        if sub_key in subs:
            import asyncio
            try:
                asyncio.get_running_loop().create_task(ws.send_json(msg))
            except Exception:
                dead.append(ws)
    for d in dead:
        if d in _okx_ws_clients:
            _okx_ws_clients.remove(d)
        _kline_subscriptions.pop(d, None)


def _broadcast_orderbook(data: dict):
    """将 OKX 订单簿数据推送给订阅的客户端"""
    msg = {
        "type": "orderbook",
        "symbol": data["symbol"],
        "bids": data["bids"],
        "asks": data["asks"],
    }

    import asyncio
    for ws in list(_okx_ws_clients):
        try:
            asyncio.get_running_loop().create_task(ws.send_json(msg))
        except Exception:
            pass


def _broadcast_trade(data: dict):
    """将 OKX 最近成交推送给客户端"""
    msg = {
        "type": "trade",
        "symbol": data["symbol"],
        "side": data["side"],
        "price": data["price"],
        "quantity": data["quantity"],
        "timestamp": data["timestamp"],
    }

    import asyncio
    for ws in list(_okx_ws_clients):
        try:
            asyncio.get_running_loop().create_task(ws.send_json(msg))
        except Exception:
            pass


@app.on_event("startup")
async def startup_event():
    """应用启动时执行"""
    logger.info("🚀 道量化系统启动")
    try:
        init_db()
        logger.info("📦 数据库已初始化")
    except Exception as e:
        logger.warning(f"数据库初始化跳过: {e}")

    # 启动 OKX WebSocket 实时行情
    try:
        from app.services.okx_realtime import get_okx_service
        okx_svc = get_okx_service()
        okx_svc.on_broadcast(_broadcast_okx_price)
        okx_svc.on_kline(_broadcast_kline)
        okx_svc.on_orderbook(_broadcast_orderbook)
        okx_svc.on_trade(_broadcast_trade)
        await okx_svc.start()
        logger.info("📡 OKX WebSocket 实时行情已启动")
    except Exception as e:
        logger.warning(f"OKX WebSocket 启动失败: {e}")

    # 启动策略执行引擎
    try:
        from app.services.strategy_engine import strategy_engine
        await strategy_engine.start()
    except Exception as e:
        logger.warning(f"策略执行引擎启动失败: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时执行"""
    logger.info("👋 道量化系统关闭")
    try:
        from app.services.okx_realtime import get_okx_service, _okx_service
        if _okx_service:
            await _okx_service.stop()
    except Exception:
        pass
    # 停止策略执行引擎
    try:
        from app.services.strategy_engine import strategy_engine
        await strategy_engine.stop()
    except Exception:
        pass


@app.get("/")
async def root():
    from app.services.okx_realtime import get_okx_service
    okx_svc = get_okx_service()
    return {
        "name": "道量化",
        "version": "1.0.0",
        "status": "running",
        "okx_realtime": okx_svc.get_status(),
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.websocket("/ws/market")
async def websocket_market(websocket: WebSocket):
    """WebSocket - OKX 实时行情 + K 线推送"""
    await websocket.accept()
    _okx_ws_clients.append(websocket)
    _kline_subscriptions[websocket] = set()

    # 连接后立即推送当前缓存的所有价格
    try:
        from app.services.okx_realtime import get_okx_service
        okx_svc = get_okx_service()
        for ticker in okx_svc.get_all_prices():
            await websocket.send_json({
                "type": "price",
                "symbol": ticker["symbol"],
                "price": ticker["price"],
                "bid": ticker["bid"],
                "ask": ticker["ask"],
                "open_24h": ticker.get("open_24h", 0),
                "change_pct": ticker.get("price_change_pct", 0),
                "high_24h": ticker["high_24h"],
                "low_24h": ticker["low_24h"],
                "volume_24h": ticker["volume_24h"],
            })
    except Exception:
        pass

    try:
        import asyncio
        while True:
            # 接收客户端消息：订阅 K 线请求
            try:
                raw = await asyncio.wait_for(websocket.receive_text(), timeout=30)
                try:
                    msg = json.loads(raw)
                    if msg.get("op") == "subscribe_kline":
                        symbol = msg.get("symbol", "")
                        interval = msg.get("interval", "1h")
                        # OKX 格式 symbol
                        okx_sym = symbol.replace("USDT", "-USDT") if "USDT" in symbol and "-" not in symbol else symbol
                        cache_key = f"{okx_sym}_{interval}"
                        _kline_subscriptions[websocket].add(cache_key)

                        # 推送当前缓存的 K 线数据（优先 OKX REST API）
                        try:
                            klines = okx_svc.get_klines(symbol, interval)
                            if not klines:
                                # 缓存为空时，通过 OKX 公开 REST API 快速获取
                                klines = okx_svc.fetch_klines_rest(symbol, interval, 100)
                            if klines:
                                await websocket.send_json({
                                    "type": "kline_history",
                                    "symbol": symbol,
                                    "interval": interval,
                                    "data": [
                                        {
                                            "time": k["time"],
                                            "open": k["open"],
                                            "high": k["high"],
                                            "low": k["low"],
                                            "close": k["close"],
                                            "volume": k["volume"],
                                        }
                                        for k in klines
                                    ],
                                })
                        except Exception:
                            pass
                except json.JSONDecodeError:
                    pass  # 忽略非 JSON 消息（心跳等）
            except asyncio.TimeoutError:
                # 心跳超时，保持连接
                continue
    except Exception:
        pass
    finally:
        if websocket in _okx_ws_clients:
            _okx_ws_clients.remove(websocket)
        _kline_subscriptions.pop(websocket, None)
        try:
            await websocket.close()
        except Exception:
            pass


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
