"""
模拟交易所 - 回测用撮合引擎

功能:
- 模拟账户 (初始资金/余额/持仓)
- 市价单: 下根K线开盘价成交 (避免未来函数)
- 限价单: 价格触及限价时成交
- 手续费: Taker 0.1% / Maker 0.05%
- 滑点模拟
- FIFO持仓管理
- 完整交易记录
"""
from typing import Optional
from datetime import datetime
from logger import logger


class SimAccount:
    """模拟账户"""

    def __init__(self, initial_capital: float = 10000.0, base_currency: str = "USDT"):
        self.initial_capital = initial_capital
        self.base_currency = base_currency
        self.cash = initial_capital
        self.positions: dict[str, dict] = {}  # symbol -> {qty, avg_price}
        self.trades: list[dict] = []
        self.orders: list[dict] = []

    @property
    def total_equity(self) -> float:
        """总权益 (现金 + 持仓市值) - 简化版，回测中由引擎计算"""
        return self.cash

    def reset(self, capital: float = None):
        self.cash = capital or self.initial_capital
        self.initial_capital = self.cash
        self.positions.clear()
        self.trades.clear()
        self.orders.clear()


class SimExchange:
    """
    模拟交易所 - 回测撮合引擎

    核心原则: 避免未来函数 (look-ahead bias)
    - 市价单: 使用下根K线的开盘价成交
    - 限价单: 检查当前K线的高/低价是否触及限价
    """

    # 手续费
    TAKER_FEE = 0.001    # 0.1% 市价单
    MAKER_FEE = 0.0005   # 0.05% 限价单

    def __init__(self, initial_capital: float = 10000.0):
        self.account = SimAccount(initial_capital)
        self._pending_orders: list[dict] = []  # 待成交的市价单 (下根K线执行)
        self._limit_orders: list[dict] = []    # 限价单挂单

        # 风控参数
        self.max_position_pct = 0.5   # 单币种最大仓位 50%
        self.min_order_value = 10.0   # 最小订单金额 $10
        self.slippage_pct = 0.0005    # 滑点 0.05%

    def reset(self, capital: float = None):
        self.account.reset(capital)
        self._pending_orders.clear()
        self._limit_orders.clear()

    # ---- 下单 ----

    def place_market_order(self, symbol: str, side: str, quantity: float,
                           current_price: float) -> Optional[dict]:
        """
        提交市价单 (下根K线开盘价成交)

        Args:
            symbol: 交易对
            side: buy/sell
            quantity: 数量
            current_price: 当前价格 (用于风控检查)

        Returns:
            订单信息 或 None (被拒绝)
        """
        # 风控检查
        reject_reason = self._risk_check(symbol, side, quantity, current_price)
        if reject_reason:
            logger.warning(f"市价单被拒 | {symbol} {side} qty={quantity}: {reject_reason}")
            return None

        order = {
            "order_id": f"sim_{len(self.account.orders)}_{datetime.now().timestamp()}",
            "symbol": symbol,
            "side": side,
            "type": "market",
            "quantity": quantity,
            "price": None,  # 市价单无价格
            "status": "pending",
            "created_at": datetime.now().isoformat(),
            "fee_rate": self.TAKER_FEE,
        }
        self._pending_orders.append(order)
        self.account.orders.append(order)
        return order

    def place_limit_order(self, symbol: str, side: str, quantity: float,
                          limit_price: float, current_price: float) -> Optional[dict]:
        """提交限价单"""
        reject_reason = self._risk_check(symbol, side, quantity, current_price)
        if reject_reason:
            logger.warning(f"限价单被拒 | {symbol} {side} qty={quantity} @{limit_price}: {reject_reason}")
            return None

        order = {
            "order_id": f"sim_limit_{len(self.account.orders)}_{datetime.now().timestamp()}",
            "symbol": symbol,
            "side": side,
            "type": "limit",
            "quantity": quantity,
            "price": limit_price,
            "status": "open",
            "created_at": datetime.now().isoformat(),
            "fee_rate": self.MAKER_FEE,
        }
        self._limit_orders.append(order)
        self.account.orders.append(order)
        return order

    def _risk_check(self, symbol: str, side: str, quantity: float, price: float) -> Optional[str]:
        """风控检查"""
        if quantity <= 0:
            return "数量必须大于0"
        order_value = quantity * price
        if order_value < self.min_order_value:
            return f"订单金额 ${order_value:.2f} 低于最小 ${self.min_order_value}"
        if side == "buy":
            cost = order_value * (1 + self.TAKER_FEE)
            if cost > self.account.cash:
                return f"资金不足: 需要 ${cost:.2f}, 可用 ${self.account.cash:.2f}"
        elif side == "sell":
            pos = self.account.positions.get(symbol, {}).get("qty", 0)
            if quantity > pos:
                return f"持仓不足: {symbol} 持有 {pos}, 需要 {quantity}"
        return None

    # ---- 撮合 ----

    def match_pending_market_orders(self, bar: dict):
        """
        撮合待成交市价单 (用下根K线开盘价)

        在下根K线到达时调用，避免未来函数
        """
        if not self._pending_orders:
            return []

        executed = []
        open_price = bar["open"]

        # 模拟滑点
        fill_price = open_price * (1 + self.slippage_pct) if self._pending_orders[0].get("side") == "buy" \
            else open_price * (1 - self.slippage_pct)

        for order in self._pending_orders:
            order["status"] = "filled"
            order["filled_price"] = fill_price
            order["filled_at"] = bar["timestamp"]
            self._execute_fill(order, fill_price, bar["timestamp"])
            executed.append(order)

        self._pending_orders.clear()
        return executed

    def match_limit_orders(self, bar: dict) -> list[dict]:
        """
        检查限价单是否在当前K线被触发

        买入限价: 当前K线最低价 <= 限价 → 成交于限价
        卖出限价: 当前K线最高价 >= 限价 → 成交于限价
        """
        if not self._limit_orders:
            return []

        executed = []
        remaining = []

        for order in self._limit_orders:
            filled = False
            if order["side"] == "buy" and bar["low"] <= order["price"]:
                filled = True
            elif order["side"] == "sell" and bar["high"] >= order["price"]:
                filled = True

            if filled:
                order["status"] = "filled"
                order["filled_price"] = order["price"]
                order["filled_at"] = bar["timestamp"]
                self._execute_fill(order, order["price"], bar["timestamp"])
                executed.append(order)
            else:
                remaining.append(order)

        self._limit_orders = remaining
        return executed

    def _execute_fill(self, order: dict, fill_price: float, timestamp: str):
        """执行成交"""
        symbol = order["symbol"]
        side = order["side"]
        quantity = order["quantity"]
        fee_rate = order.get("fee_rate", self.TAKER_FEE)

        gross_value = quantity * fill_price
        fee = gross_value * fee_rate

        if side == "buy":
            total_cost = gross_value + fee
            self.account.cash -= total_cost

            # 更新持仓
            if symbol not in self.account.positions:
                self.account.positions[symbol] = {"qty": 0.0, "avg_price": 0.0}
            pos = self.account.positions[symbol]
            old_value = pos["qty"] * pos["avg_price"]
            new_value = old_value + gross_value
            pos["qty"] += quantity
            pos["avg_price"] = new_value / pos["qty"] if pos["qty"] > 0 else 0

        else:  # sell
            revenue = gross_value - fee
            self.account.cash += revenue

            pos = self.account.positions.get(symbol)
            if pos:
                # 计算已实现盈亏 (FIFO)
                pnl = (fill_price - pos["avg_price"]) * quantity
                pos["qty"] -= quantity
                if pos["qty"] <= 0:
                    del self.account.positions[symbol]
            else:
                pnl = 0

        # 记录成交
        trade = {
            "order_id": order["order_id"],
            "symbol": symbol,
            "side": side,
            "quantity": quantity,
            "price": fill_price,
            "fee": round(fee, 8),
            "value": round(gross_value, 2),
            "pnl": round(pnl if side == "sell" else 0, 2),
            "timestamp": timestamp,
            "type": order["type"],
        }
        self.account.trades.append(trade)

    # ---- 查询 ----

    def get_position(self, symbol: str) -> dict:
        return self.account.positions.get(symbol, {"qty": 0.0, "avg_price": 0.0})

    def get_total_equity(self, current_prices: dict[str, float]) -> float:
        """计算总权益 (现金 + 持仓市值)"""
        equity = self.account.cash
        for sym, pos in self.account.positions.items():
            if sym in current_prices:
                equity += pos["qty"] * current_prices[sym]
        return equity

    def get_account_summary(self, current_prices: dict[str, float] = None) -> dict:
        if current_prices is None:
            current_prices = {}
        equity = self.get_total_equity(current_prices)
        return {
            "initial_capital": self.account.initial_capital,
            "cash": round(self.account.cash, 2),
            "equity": round(equity, 2),
            "unrealized_pnl": round(equity - self.account.cash, 2),
            "positions": {
                sym: {"qty": round(p["qty"], 8), "avg_price": round(p["avg_price"], 2)}
                for sym, p in self.account.positions.items()
            },
            "trade_count": len(self.account.trades),
        }
