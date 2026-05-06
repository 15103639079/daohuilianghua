"""
统一数据模型 - 参考 vnpy TickData / BarData
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class TickData:
    """Tick 行情数据"""
    symbol: str = ""
    exchange: str = ""
    datetime: datetime = field(default_factory=datetime.now)

    name: str = ""
    volume: float = 0
    turnover: float = 0
    open_interest: float = 0
    last_price: float = 0
    last_volume: float = 0
    limit_up: float = 0
    limit_down: float = 0

    open_price: float = 0
    high_price: float = 0
    low_price: float = 0
    pre_close: float = 0

    bid_price_1: float = 0
    bid_price_2: float = 0
    bid_price_3: float = 0
    bid_price_4: float = 0
    bid_price_5: float = 0

    ask_price_1: float = 0
    ask_price_2: float = 0
    ask_price_3: float = 0
    ask_price_4: float = 0
    ask_price_5: float = 0

    bid_volume_1: float = 0
    bid_volume_2: float = 0
    bid_volume_3: float = 0
    bid_volume_4: float = 0
    bid_volume_5: float = 0

    ask_volume_1: float = 0
    ask_volume_2: float = 0
    ask_volume_3: float = 0
    ask_volume_4: float = 0
    ask_volume_5: float = 0

    def __post_init__(self):
        if not self.datetime:
            self.datetime = datetime.now()

    @property
    def mid_price(self) -> float:
        """中间价"""
        if self.bid_price_1 > 0 and self.ask_price_1 > 0:
            return (self.bid_price_1 + self.ask_price_1) / 2
        return self.last_price


@dataclass
class BarData:
    """K线数据 (OHLCV)"""
    symbol: str = ""
    exchange: str = ""
    datetime: datetime = field(default_factory=datetime.now)
    interval: str = "1m"  # 1m, 5m, 15m, 1h, 4h, 1d

    open_price: float = 0
    high_price: float = 0
    low_price: float = 0
    close_price: float = 0
    volume: float = 0
    turnover: float = 0
    open_interest: float = 0

    def __post_init__(self):
        if not self.datetime:
            self.datetime = datetime.now()

    @property
    def is_bullish(self) -> bool:
        return self.close_price >= self.open_price

    @property
    def range(self) -> float:
        return self.high_price - self.low_price

    @property
    def mid_price(self) -> float:
        return (self.high_price + self.low_price) / 2


@dataclass
class OrderBookData:
    """订单簿数据"""
    symbol: str = ""
    datetime: datetime = field(default_factory=datetime.now)

    bids: list[tuple[float, float]] = field(default_factory=list)  # [(price, volume), ...]
    asks: list[tuple[float, float]] = field(default_factory=list)

    @property
    def bid_price(self) -> float:
        return self.bids[0][0] if self.bids else 0

    @property
    def ask_price(self) -> float:
        return self.asks[0][0] if self.asks else 0

    @property
    def spread(self) -> float:
        if self.bid_price > 0 and self.ask_price > 0:
            return self.ask_price - self.bid_price
        return 0


@dataclass
class TradeData:
    """成交数据"""
    symbol: str = ""
    trade_id: str = ""
    datetime: datetime = field(default_factory=datetime.now)

    price: float = 0
    volume: float = 0
    direction: str = ""  # buy/sell
    buyer: str = ""
    seller: str = ""
