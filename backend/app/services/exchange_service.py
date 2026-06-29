"""
交易所接口服务 - 基于 ccxt 实现真实交易
支持 Binance 现货和 OKX 现货
"""
import ccxt
from typing import Optional, List, Dict
from abc import ABC, abstractmethod
from app.core.config import settings
from app.core.logger import logger


def _okx_ccxt_connect_opts() -> dict:
    """OKX 公共连接相关 ccxt 参数（代理、信任系统代理）。"""
    out: dict = {}
    proxy = (getattr(settings, "OKX_HTTP_PROXY", None) or "").strip()
    if proxy:
        out["proxies"] = {"http": proxy, "https": proxy}
    if getattr(settings, "OKX_REQUESTS_TRUST_ENV", False):
        out["requests_trust_env"] = True
    return out


def _okx_pick_working_instance(base_config: dict) -> ccxt.okx:
    """
    选择可连通的 OKX REST 域名。默认依次尝试官方常用域名，避免仅 www.okx.com 被墙时 load_markets 失败。
    """
    explicit = (getattr(settings, "OKX_API_HOSTNAME", None) or "").strip()
    if explicit:
        candidates = [explicit]
    else:
        # 官方文档主域名为 www；部分地区对单域名不稳定，依次尝试常用 REST 域名（不含已下线的 aws.okx.com）
        candidates = ["www.okx.com", "my.okx.com", "app.okx.com"]

    ordered: List[str] = []
    seen: set = set()
    for h in candidates:
        if h and h not in seen:
            seen.add(h)
            ordered.append(h)

    last_exc: Optional[BaseException] = None
    for hostname in ordered:
        cfg = {**base_config, "hostname": hostname, "timeout": 12000}
        ex = ccxt.okx(cfg)
        try:
            ex.fetch_time()
            if hostname != ordered[0]:
                logger.info(f"OKX 已切换为可达 REST 域名: {hostname}")
            return ex
        except BaseException as e:
            last_exc = e
            logger.debug(f"OKX 域名 {hostname} 探测失败: {e}")
            continue

    logger.error(
        "OKX 所有域名均无法连接。请在 backend/.env 设置 OKX_HTTP_PROXY=http://127.0.0.1:7890（与本地代理端口一致），"
        "或确保已 export HTTPS_PROXY 且 OKX_REQUESTS_TRUST_ENV=true；也可尝试 OKX_API_HOSTNAME=my.okx.com。"
    )
    if last_exc is not None:
        raise last_exc
    raise RuntimeError("OKX 连接失败")


class ExchangeService(ABC):
    """交易所服务基类"""

    @abstractmethod
    async def get_balance(self) -> dict:
        """获取账户余额"""
        pass

    @abstractmethod
    async def place_order(self, symbol: str, side: str, order_type: str,
                         quantity: float, price: Optional[float] = None) -> dict:
        """下单"""
        pass

    @abstractmethod
    async def cancel_order(self, order_id: str, symbol: str) -> dict:
        """撤单"""
        pass

    @abstractmethod
    async def get_order_status(self, order_id: str, symbol: str) -> dict:
        """查询订单状态"""
        pass

    @abstractmethod
    async def get_open_orders(self, symbol: Optional[str] = None) -> List[dict]:
        """获取未完成订单"""
        pass

    @abstractmethod
    async def get_order_history(self, symbol: Optional[str] = None, limit: int = 50) -> List[dict]:
        """获取历史订单"""
        pass

    @abstractmethod
    async def get_positions(self) -> List[dict]:
        """获取持仓（现货为余额非零的币种）"""
        pass

    @abstractmethod
    async def get_my_trades(self, symbol: Optional[str] = None, limit: int = 50) -> List[dict]:
        """获取历史成交记录"""
        pass

    @abstractmethod
    async def get_ticker(self, symbol: str) -> Optional[dict]:
        """获取实时行情"""
        pass

    @abstractmethod
    async def fetch_ohlcv(self, symbol: str, timeframe: str = "1h", limit: int = 100) -> List[dict]:
        """获取K线数据"""
        pass

    @abstractmethod
    async def fetch_order_book(self, symbol: str, limit: int = 20) -> dict:
        """获取订单簿"""
        pass

    @abstractmethod
    async def get_markets(self) -> List[dict]:
        """获取所有交易对"""
        pass


class BinanceService(ExchangeService):
    """币安现货服务（基于 ccxt）"""

    def __init__(self, api_key: str = "", api_secret: str = "", testnet: bool = True):
        self.testnet = testnet
        options = {"defaultType": "spot"}

        if testnet:
            options["sandboxMode"] = True

        config: dict = {"options": options}
        if api_key and api_secret:
            config["apiKey"] = api_key
            config["secret"] = api_secret
        if testnet:
            config["urls"] = {
                "api": {
                    "public": "https://testnet.binance.vision/api",
                    "private": "https://testnet.binance.vision/api",
                }
            }

        self.exchange = ccxt.binance(config)
        self._markets_loaded = False

    async def _load_markets(self):
        """加载交易对信息 — 在线程池中执行以避免阻塞事件循环"""
        if not self._markets_loaded:
            import asyncio
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, self.exchange.load_markets)
            self._markets_loaded = True

    def _ccxt_symbol(self, symbol: str) -> str:
        """将前端格式 BTCUSDT 转为 ccxt 格式 BTC/USDT"""
        if "/" in symbol:
            return symbol
        if symbol.endswith("USDT"):
            base = symbol[:-4]
            return f"{base}/USDT"
        return symbol

    def _to_api_symbol(self, symbol: str) -> str:
        """将 ccxt 格式转回 API 格式"""
        return symbol.replace("/", "")

    async def get_balance(self) -> dict:
        """获取账户余额"""
        try:
            await self._load_markets()
            balance = self.exchange.fetch_balance()
            assets = []
            total_usdt = 0.0

            for currency, amount in balance["total"].items():
                if amount > 0:
                    # 获取该币种对 USDT 的价格
                    value = 0.0
                    try:
                        if currency == "USDT":
                            value = amount
                        else:
                            pair = f"{currency}/USDT"
                            ticker = self.exchange.fetch_ticker(pair)
                            value = amount * ticker["last"]
                    except Exception:
                        value = 0.0

                    total_usdt += value
                    assets.append({
                        "symbol": currency,
                        "quantity": round(amount, 8),
                        "free": round(balance["free"].get(currency, 0), 8),
                        "used": round(balance["used"].get(currency, 0), 8),
                        "value": round(value, 2),
                    })

            # 按价值排序
            assets.sort(key=lambda x: x["value"], reverse=True)

            return {
                "total_balance": round(total_usdt, 2),
                "available_balance": round(sum(a["free"] * (a["value"] / a["quantity"] if a["quantity"] > 0 else 1) for a in assets if a["symbol"] == "USDT") or sum(a["free"] for a in assets if a["symbol"] == "USDT"), 2),
                "frozen_balance": round(total_usdt - sum(a["free"] * (a["value"] / a["quantity"] if a["quantity"] > 0 else 1) for a in assets if a["symbol"] == "USDT"), 2) if total_usdt > 0 else 0,
                "currency": "USDT",
                "assets": assets,
            }
        except ccxt.BaseError as e:
            logger.error(f"获取余额失败: {e}")
            return {"total_balance": 0.0, "available_balance": 0.0, "frozen_balance": 0.0, "currency": "USDT", "assets": [], "error": str(e)}

    async def place_order(self, symbol: str, side: str, order_type: str,
                         quantity: float, price: Optional[float] = None) -> dict:
        """下单"""
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol)

            params: dict = {}
            order = self.exchange.create_order(
                symbol=ccxt_sym,
                type="market" if order_type == "market" else "limit",
                side=side,
                amount=quantity,
                price=price,
                params=params,
            )

            logger.info(f"下单成功 | {symbol} {side} {order_type} qty={quantity} price={price}")

            return {
                "order_id": order.get("id", ""),
                "client_order_id": order.get("clientOrderId", ""),
                "symbol": symbol,
                "side": order.get("side", side),
                "type": order.get("type", order_type),
                "quantity": order.get("amount", quantity),
                "price": order.get("price", price),
                "filled": order.get("filled", 0),
                "remaining": order.get("remaining", 0),
                "status": order.get("status", "pending"),
                "fee": order.get("fee", {}),
                "timestamp": order.get("timestamp"),
            }
        except ccxt.BaseError as e:
            logger.error(f"下单失败: {e}")
            raise

    async def cancel_order(self, order_id: str, symbol: str) -> dict:
        """撤单"""
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol)
            result = self.exchange.cancel_order(order_id, ccxt_sym)
            logger.info(f"撤单成功 | 订单ID:{order_id}")
            return {
                "order_id": order_id,
                "symbol": symbol,
                "status": result.get("status", "cancelled"),
            }
        except ccxt.BaseError as e:
            logger.error(f"撤单失败: {e}")
            raise

    async def get_order_status(self, order_id: str, symbol: str) -> dict:
        """查询订单状态"""
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol)
            order = self.exchange.fetch_order(order_id, ccxt_sym)
            return {
                "order_id": order.get("id", ""),
                "symbol": symbol,
                "side": order.get("side"),
                "type": order.get("type"),
                "quantity": order.get("amount"),
                "price": order.get("price"),
                "filled": order.get("filled", 0),
                "remaining": order.get("remaining", 0),
                "status": order.get("status"),
                "fee": order.get("fee", {}),
                "timestamp": order.get("timestamp"),
            }
        except ccxt.BaseError as e:
            logger.error(f"查询订单失败: {e}")
            raise

    async def get_open_orders(self, symbol: Optional[str] = None) -> List[dict]:
        """获取未完成订单"""
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol) if symbol else None
            orders = self.exchange.fetch_open_orders(ccxt_sym)
            return [
                {
                    "order_id": o.get("id"),
                    "client_order_id": o.get("clientOrderId"),
                    "symbol": self._to_api_symbol(o.get("symbol", "")),
                    "side": o.get("side"),
                    "type": o.get("type"),
                    "quantity": o.get("amount"),
                    "price": o.get("price"),
                    "filled": o.get("filled", 0),
                    "remaining": o.get("remaining", 0),
                    "status": o.get("status"),
                    "timestamp": o.get("timestamp"),
                }
                for o in orders
            ]
        except ccxt.BaseError as e:
            logger.error(f"获取未完成订单失败: {e}")
            return []

    async def get_order_history(self, symbol: Optional[str] = None, limit: int = 50) -> List[dict]:
        """获取历史订单"""
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol) if symbol else None
            orders = self.exchange.fetch_orders(ccxt_sym, limit=limit)
            return [
                {
                    "order_id": o.get("id"),
                    "client_order_id": o.get("clientOrderId"),
                    "symbol": self._to_api_symbol(o.get("symbol", "")),
                    "side": o.get("side"),
                    "type": o.get("type"),
                    "quantity": o.get("amount"),
                    "price": o.get("price"),
                    "filled": o.get("filled", 0),
                    "remaining": o.get("remaining", 0),
                    "status": o.get("status"),
                    "fee": o.get("fee", {}),
                    "timestamp": o.get("timestamp"),
                }
                for o in orders[-limit:] if orders
            ]
        except ccxt.BaseError as e:
            logger.error(f"获取历史订单失败: {e}")
            return []

    async def get_positions(self) -> List[dict]:
        """获取持仓（现货余额非零的币种）"""
        try:
            await self._load_markets()
            balance = self.exchange.fetch_balance()
            positions = []

            for currency, amount in balance["total"].items():
                if amount > 0 and currency != "USDT":
                    try:
                        pair = f"{currency}/USDT"
                        ticker = self.exchange.fetch_ticker(pair)
                        current_price = ticker["last"]
                        value = amount * current_price
                        # 获取 24h 涨跌幅
                        change_pct = ticker.get("percentage", 0) or 0

                        positions.append({
                            "symbol": f"{currency}USDT",
                            "name": currency,
                            "quantity": round(amount, 8),
                            "avg_price": 0.0,  # 现货无持仓均价，需从成交记录计算
                            "current_price": round(current_price, 2),
                            "value": round(value, 2),
                            "change_24h": round(change_pct, 2),
                        })
                    except Exception:
                        positions.append({
                            "symbol": f"{currency}USDT",
                            "name": currency,
                            "quantity": round(amount, 8),
                            "avg_price": 0.0,
                            "current_price": 0.0,
                            "value": 0.0,
                            "change_24h": 0.0,
                        })

            # 添加 USDT
            usdt_amount = balance["total"].get("USDT", 0)
            if usdt_amount > 0:
                positions.append({
                    "symbol": "USDT",
                    "name": "USDT",
                    "quantity": round(usdt_amount, 2),
                    "avg_price": 1.0,
                    "current_price": 1.0,
                    "value": round(usdt_amount, 2),
                    "change_24h": 0.0,
                })

            return positions
        except ccxt.BaseError as e:
            logger.error(f"获取持仓失败: {e}")
            return []

    async def get_my_trades(self, symbol: Optional[str] = None, limit: int = 50) -> List[dict]:
        """获取历史成交记录"""
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol) if symbol else None
            trades = self.exchange.fetch_my_trades(ccxt_sym, limit=limit)
            return [
                {
                    "trade_id": t.get("id", ""),
                    "order_id": t.get("order", ""),
                    "symbol": self._to_api_symbol(t.get("symbol", "")),
                    "side": t.get("side"),
                    "quantity": t.get("amount"),
                    "price": t.get("price"),
                    "cost": t.get("cost"),
                    "fee": t.get("fee", {}),
                    "timestamp": t.get("timestamp"),
                }
                for t in trades[-limit:] if trades
            ]
        except ccxt.BaseError as e:
            logger.error(f"获取成交记录失败: {e}")
            return []

    async def get_ticker(self, symbol: str) -> Optional[dict]:
        """获取实时行情"""
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol)
            ticker = self.exchange.fetch_ticker(ccxt_sym)
            return {
                "symbol": symbol,
                "price": ticker.get("last"),
                "bid": ticker.get("bid"),
                "ask": ticker.get("ask"),
                "high_24h": ticker.get("high"),
                "low_24h": ticker.get("low"),
                "volume_24h": ticker.get("baseVolume"),
                "quote_volume_24h": ticker.get("quoteVolume"),
                "price_change": ticker.get("change"),
                "price_change_percent": ticker.get("percentage"),
                "timestamp": ticker.get("timestamp"),
            }
        except ccxt.BaseError as e:
            logger.error(f"获取行情失败: {e}")
            return None

    async def fetch_ohlcv(self, symbol: str, timeframe: str = "1h", limit: int = 100) -> List[dict]:
        """获取K线数据"""
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol)
            ohlcv = self.exchange.fetch_ohlcv(ccxt_sym, timeframe=timeframe, limit=limit)
            return [
                {
                    "time": candle[0],
                    "open": candle[1],
                    "high": candle[2],
                    "low": candle[3],
                    "close": candle[4],
                    "volume": candle[5],
                }
                for candle in ohlcv
            ]
        except ccxt.BaseError as e:
            logger.error(f"获取K线失败: {e}")
            return []

    async def fetch_order_book(self, symbol: str, limit: int = 20) -> dict:
        """获取订单簿"""
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol)
            book = self.exchange.fetch_order_book(ccxt_sym, limit=limit)
            return {
                "symbol": symbol,
                "bids": [{"price": float(b[0]), "amount": float(b[1])} for b in book.get("bids", [])],
                "asks": [{"price": float(a[0]), "amount": float(a[1])} for a in book.get("asks", [])],
                "timestamp": book.get("timestamp"),
            }
        except ccxt.BaseError as e:
            logger.error(f"获取订单簿失败: {e}")
            return {"symbol": symbol, "bids": [], "asks": [], "timestamp": None}

    async def get_markets(self) -> List[dict]:
        """获取所有交易对"""
        try:
            await self._load_markets()
            markets = self.exchange.markets
            result = []
            for sym, info in markets.items():
                if info.get("quote") == "USDT" and info.get("active", False) and info.get("spot", False):
                    result.append({
                        "symbol": sym.replace("/", ""),
                        "base": info.get("base"),
                        "quote": info.get("quote"),
                        "active": info.get("active"),
                        "type": info.get("type"),
                        "precision": info.get("precision", {}),
                        "limits": info.get("limits", {}),
                    })
            return result
        except ccxt.BaseError as e:
            logger.error(f"获取交易对失败: {e}")
            return []


class OKXService(ExchangeService):
    """OKX 现货服务（基于 ccxt）"""

    def __init__(self, api_key: str = "", api_secret: str = "", passphrase: str = "", testnet: bool = True):
        options = {"defaultType": "spot"}
        config: dict = {"options": options, "enableRateLimit": True}
        if api_key and api_secret:
            config["apiKey"] = api_key
            config["secret"] = api_secret
            config["password"] = passphrase
        if testnet:
            config["sandboxMode"] = True

        config.update(_okx_ccxt_connect_opts())
        self.exchange = _okx_pick_working_instance(config)
        self._markets_loaded = False

    async def _load_markets(self):
        """加载交易对信息 — 在线程池中执行以避免阻塞事件循环"""
        if not self._markets_loaded:
            import asyncio
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, self.exchange.load_markets)
            self._markets_loaded = True

    def _ccxt_symbol(self, symbol: str) -> str:
        if "/" in symbol:
            return symbol
        if symbol.endswith("USDT"):
            return f"{symbol[:-4]}/USDT"
        return symbol

    async def get_balance(self) -> dict:
        try:
            await self._load_markets()
            balance = self.exchange.fetch_balance()
            assets = []
            total_usdt = 0.0
            for currency, amount in balance["total"].items():
                if amount > 0:
                    value = 0.0
                    try:
                        if currency == "USDT":
                            value = amount
                        else:
                            ticker = self.exchange.fetch_ticker(f"{currency}/USDT")
                            value = amount * ticker["last"]
                    except Exception:
                        pass
                    total_usdt += value
                    assets.append({"symbol": currency, "quantity": round(amount, 8), "free": round(balance["free"].get(currency, 0), 8), "used": round(balance["used"].get(currency, 0), 8), "value": round(value, 2)})
            assets.sort(key=lambda x: x["value"], reverse=True)
            return {"total_balance": round(total_usdt, 2), "available_balance": round(total_usdt, 2), "frozen_balance": 0, "currency": "USDT", "assets": assets}
        except ccxt.BaseError as e:
            logger.error(f"OKX获取余额失败: {e}")
            return {"total_balance": 0.0, "available_balance": 0.0, "frozen_balance": 0.0, "currency": "USDT", "assets": [], "error": str(e)}

    async def place_order(self, symbol: str, side: str, order_type: str, quantity: float, price: Optional[float] = None) -> dict:
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol)
            order = self.exchange.create_order(symbol=ccxt_sym, type="market" if order_type == "market" else "limit", side=side, amount=quantity, price=price)
            return {"order_id": order.get("id", ""), "symbol": symbol, "side": order.get("side", side), "type": order.get("type", order_type), "quantity": order.get("amount", quantity), "price": order.get("price", price), "filled": order.get("filled", 0), "remaining": order.get("remaining", 0), "status": order.get("status", "pending"), "fee": order.get("fee", {}), "timestamp": order.get("timestamp")}
        except ccxt.BaseError as e:
            logger.error(f"OKX下单失败: {e}")
            raise

    async def cancel_order(self, order_id: str, symbol: str) -> dict:
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol)
            result = self.exchange.cancel_order(order_id, ccxt_sym)
            return {"order_id": order_id, "symbol": symbol, "status": result.get("status", "cancelled")}
        except ccxt.BaseError as e:
            logger.error(f"OKX撤单失败: {e}")
            raise

    async def get_order_status(self, order_id: str, symbol: str) -> dict:
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol)
            order = self.exchange.fetch_order(order_id, ccxt_sym)
            return {"order_id": order.get("id", ""), "symbol": symbol, "side": order.get("side"), "type": order.get("type"), "quantity": order.get("amount"), "price": order.get("price"), "filled": order.get("filled", 0), "remaining": order.get("remaining", 0), "status": order.get("status"), "fee": order.get("fee", {}), "timestamp": order.get("timestamp")}
        except ccxt.BaseError as e:
            logger.error(f"OKX查询订单失败: {e}")
            raise

    async def get_open_orders(self, symbol: Optional[str] = None) -> List[dict]:
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol) if symbol else None
            orders = self.exchange.fetch_open_orders(ccxt_sym)
            return [{"order_id": o.get("id"), "symbol": o.get("symbol", "").replace("/", ""), "side": o.get("side"), "type": o.get("type"), "quantity": o.get("amount"), "price": o.get("price"), "filled": o.get("filled", 0), "remaining": o.get("remaining", 0), "status": o.get("status"), "timestamp": o.get("timestamp")} for o in orders]
        except ccxt.BaseError as e:
            logger.error(f"OKX获取未完成订单失败: {e}")
            return []

    async def get_order_history(self, symbol: Optional[str] = None, limit: int = 50) -> List[dict]:
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol) if symbol else None
            orders = self.exchange.fetch_orders(ccxt_sym, limit=limit)
            return [{"order_id": o.get("id"), "symbol": o.get("symbol", "").replace("/", ""), "side": o.get("side"), "type": o.get("type"), "quantity": o.get("amount"), "price": o.get("price"), "filled": o.get("filled", 0), "remaining": o.get("remaining", 0), "status": o.get("status"), "fee": o.get("fee", {}), "timestamp": o.get("timestamp")} for o in (orders[-limit:] if orders else [])]
        except ccxt.BaseError as e:
            logger.error(f"OKX获取历史订单失败: {e}")
            return []

    async def get_positions(self) -> List[dict]:
        try:
            await self._load_markets()
            balance = self.exchange.fetch_balance()
            positions = []
            for currency, amount in balance["total"].items():
                if amount > 0 and currency != "USDT":
                    try:
                        ticker = self.exchange.fetch_ticker(f"{currency}/USDT")
                        positions.append({"symbol": f"{currency}USDT", "name": currency, "quantity": round(amount, 8), "avg_price": 0.0, "current_price": round(ticker["last"], 2), "value": round(amount * ticker["last"], 2), "change_24h": round(ticker.get("percentage", 0) or 0, 2)})
                    except Exception:
                        positions.append({"symbol": f"{currency}USDT", "name": currency, "quantity": round(amount, 8), "avg_price": 0.0, "current_price": 0.0, "value": 0.0, "change_24h": 0.0})
            usdt_amount = balance["total"].get("USDT", 0)
            if usdt_amount > 0:
                positions.append({"symbol": "USDT", "name": "USDT", "quantity": round(usdt_amount, 2), "avg_price": 1.0, "current_price": 1.0, "value": round(usdt_amount, 2), "change_24h": 0.0})
            return positions
        except ccxt.BaseError as e:
            logger.error(f"OKX获取持仓失败: {e}")
            return []

    async def get_my_trades(self, symbol: Optional[str] = None, limit: int = 50) -> List[dict]:
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol) if symbol else None
            trades = self.exchange.fetch_my_trades(ccxt_sym, limit=limit)
            return [{"trade_id": t.get("id", ""), "order_id": t.get("order", ""), "symbol": t.get("symbol", "").replace("/", ""), "side": t.get("side"), "quantity": t.get("amount"), "price": t.get("price"), "cost": t.get("cost"), "fee": t.get("fee", {}), "timestamp": t.get("timestamp")} for t in (trades[-limit:] if trades else [])]
        except ccxt.BaseError as e:
            logger.error(f"OKX获取成交记录失败: {e}")
            return []

    async def get_ticker(self, symbol: str) -> Optional[dict]:
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol)
            ticker = self.exchange.fetch_ticker(ccxt_sym)
            return {"symbol": symbol, "price": ticker.get("last"), "bid": ticker.get("bid"), "ask": ticker.get("ask"), "high_24h": ticker.get("high"), "low_24h": ticker.get("low"), "volume_24h": ticker.get("baseVolume"), "quote_volume_24h": ticker.get("quoteVolume"), "price_change": ticker.get("change"), "price_change_percent": ticker.get("percentage"), "timestamp": ticker.get("timestamp")}
        except ccxt.BaseError as e:
            logger.error(f"OKX获取行情失败: {e}")
            return None

    async def fetch_ohlcv(self, symbol: str, timeframe: str = "1h", limit: int = 100) -> List[dict]:
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol)
            ohlcv = self.exchange.fetch_ohlcv(ccxt_sym, timeframe=timeframe, limit=limit)
            return [{"time": c[0], "open": c[1], "high": c[2], "low": c[3], "close": c[4], "volume": c[5]} for c in ohlcv]
        except ccxt.BaseError as e:
            logger.error(f"OKX获取K线失败: {e}")
            return []

    async def fetch_order_book(self, symbol: str, limit: int = 20) -> dict:
        try:
            await self._load_markets()
            ccxt_sym = self._ccxt_symbol(symbol)
            book = self.exchange.fetch_order_book(ccxt_sym, limit=limit)
            return {"symbol": symbol, "bids": [{"price": float(b[0]), "amount": float(b[1])} for b in book.get("bids", [])], "asks": [{"price": float(a[0]), "amount": float(a[1])} for a in book.get("asks", [])], "timestamp": book.get("timestamp")}
        except ccxt.BaseError as e:
            logger.error(f"OKX获取订单簿失败: {e}")
            return {"symbol": symbol, "bids": [], "asks": [], "timestamp": None}

    async def get_markets(self) -> List[dict]:
        try:
            await self._load_markets()
            markets = self.exchange.markets
            return [{"symbol": sym.replace("/", ""), "base": info.get("base"), "quote": info.get("quote"), "active": info.get("active"), "type": info.get("type"), "precision": info.get("precision", {}), "limits": info.get("limits", {})} for sym, info in markets.items() if info.get("quote") == "USDT" and info.get("active", False) and info.get("spot", False)]
        except ccxt.BaseError as e:
            logger.error(f"OKX获取交易对失败: {e}")
            return []


def get_exchange_service(exchange: str, api_key: str = "", api_secret: str = "", testnet: bool = True, passphrase: str = "") -> ExchangeService:
    """获取交易所服务实例"""
    if exchange.lower() == "binance":
        return BinanceService(api_key, api_secret, testnet=testnet)
    elif exchange.lower() == "okx":
        return OKXService(api_key, api_secret, passphrase=passphrase, testnet=testnet)
    else:
        raise ValueError(f"不支持的交易所: {exchange}")
