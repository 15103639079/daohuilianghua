"""
币安 WebSocket 行情采集
"""
import asyncio
import json
from websockets import connect
from logger import logger


class BinanceWebSocketCollector:
    """币安 WebSocket 行情采集器"""
    
    WS_URL = "wss://stream.binance.com:9443/ws"
    
    def __init__(self, symbols: list):
        self.symbols = symbols  # ["btcusdt", "ethusdt"]
        self.ws = None
        self.callbacks = []  # 数据回调函数列表
    
    def add_callback(self, callback):
        """添加数据回调"""
        self.callbacks.append(callback)
    
    async def connect(self):
        """连接 WebSocket"""
        stream_names = [f"{symbol}@kline_1m" for symbol in self.symbols]
        stream_url = f"{self.WS_URL}/{','.join(stream_names)}"
        
        try:
            self.ws = await connect(stream_url)
            logger.info(f"WebSocket 已连接 | 交易对:{self.symbols}")
        except Exception as e:
            logger.error(f"WebSocket 连接失败 | 错误:{e}")
            raise
    
    async def subscribe(self):
        """订阅行情"""
        # WebSocket URL 已包含订阅信息，无需额外订阅
        pass
    
    async def receive_data(self):
        """接收数据"""
        if not self.ws:
            return
        
        try:
            message = await self.ws.recv()
            data = json.loads(message)
            
            # 解析数据
            parsed_data = self._parse_kline_data(data)
            
            # 调用回调
            for callback in self.callbacks:
                await callback(parsed_data)
            
            return parsed_data
        
        except Exception as e:
            logger.error(f"接收数据错误 | 错误:{e}")
            return None
    
    def _parse_kline_data(self, data: dict) -> dict:
        """解析 K 线数据"""
        kline = data.get("k", {})
        
        return {
            "symbol": kline.get("s"),  # BTCUSDT
            "interval": kline.get("i"),  # 1m
            "open_time": kline.get("t"),  # 开盘时间
            "close_time": kline.get("T"),  # 收盘时间
            "open": float(kline.get("o", 0)),  # 开盘价
            "high": float(kline.get("h", 0)),  # 最高价
            "low": float(kline.get("l", 0)),  # 最低价
            "close": float(kline.get("c", 0)),  # 收盘价
            "volume": float(kline.get("v", 0)),  # 成交量
            "is_closed": kline.get("x"),  # 是否收盘
        }
    
    async def run(self):
        """运行采集器"""
        await self.connect()
        
        while True:
            await self.receive_data()
    
    async def close(self):
        """关闭连接"""
        if self.ws:
            await self.ws.close()
            logger.info("WebSocket 已关闭")


# 示例用法
async def example_callback(data):
    """示例回调函数"""
    print(f"收到数据: {data['symbol']} | 价格: {data['close']}")


if __name__ == "__main__":
    collector = BinanceWebSocketCollector(["btcusdt", "ethusdt"])
    collector.add_callback(example_callback)
    
    asyncio.run(collector.run())