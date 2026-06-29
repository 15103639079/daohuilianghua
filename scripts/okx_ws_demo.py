#!/usr/bin/env python3
"""
OKX 实时行情演示 - WebSocket 接入
用法:
  cd /Users/renshan/道辉量化/daohuilianghua
  backend/venv/bin/python scripts/okx_ws_demo.py

需要: pip install websockets
"""
import asyncio
import sys
from pathlib import Path

# 添加 data-service 路径
sys.path.insert(0, str(Path(__file__).parent.parent / "data-service"))

from collector.okx_ws import OKXWebSocketCollector

# 需要展示的交易对
SYMBOLS = ["BTC-USDT", "ETH-USDT", "SOL-USDT"]
# 订阅频道: tickers=实时价格, candle1m=1分钟K线, trades=最新成交
CHANNELS = ["tickers", "candle1m"]


async def main():
    collector = OKXWebSocketCollector(
        symbols=SYMBOLS,
        channels=CHANNELS,
    )

    # ---- 实时价格 ----
    async def on_ticker(data: dict):
        price = data["price"]
        symbol = data["symbol"]
        high = data["high_24h"]
        low = data["low_24h"]
        vol = data["volume_24h"]
        bid = data["bid"]
        ask = data["ask"]
        print(
            f"  {symbol:<10s}  "
            f"${price:>12,.2f}  "
            f"买: {bid:>10,.2f}  "
            f"卖: {ask:>10,.2f}  "
            f"24h高: ${high:>9,.2f}  "
            f"24h低: ${low:>9,.2f}  "
            f"量: {vol:>8,.0f}"
        )

    # ---- K线 ----
    async def on_kline(data: dict):
        sym = data["symbol"]
        close = data["close"]
        vol = data["volume"]
        interval = data["interval"]
        ts = data["open_time"].strftime("%H:%M:%S")
        print(
            f"  K线 {sym} {interval:<3s}  {ts}  "
            f"收: ${close:>12,.2f}  "
            f"量: {vol:.4f}"
        )

    collector.on("ticker", on_ticker)
    collector.on("kline", on_kline)

    print("=" * 110)
    print("  道量化 - OKX WebSocket 实时行情演示")
    print("=" * 110)
    print(f"交易对: {SYMBOLS}")
    print(f"频道:   {CHANNELS}")
    print("-" * 110)

    try:
        await collector.run()
    except KeyboardInterrupt:
        print("\n已退出")
    finally:
        await collector.close()


if __name__ == "__main__":
    asyncio.run(main())
