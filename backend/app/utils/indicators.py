"""
技术指标计算
"""
from typing import List


def calculate_ma(prices: List[float], period: int) -> float:
    """
    计算简单移动平均线 (MA)
    
    Args:
        prices: 价格列表
        period: 周期
    
    Returns:
        MA 值
    """
    if len(prices) < period:
        return 0.0
    
    return sum(prices[-period:]) / period


def calculate_sma(prices: List[float], period: int) -> float:
    """SMA 和 MA 相同"""
    return calculate_ma(prices, period)


def calculate_ema(prices: List[float], period: int) -> float:
    """
    计算指数移动平均线 (EMA)
    
    Args:
        prices: 价格列表
        period: 周期
    
    Returns:
        EMA 值
    """
    if len(prices) < period:
        return 0.0
    
    multiplier = 2 / (period + 1)
    ema = calculate_ma(prices[:period], period)  # 初始 EMA = SMA
    
    for price in prices[period:]:
        ema = (price - ema) * multiplier + ema
    
    return ema


def calculate_rsi(prices: List[float], period: int = 14) -> float:
    """
    计算相对强弱指数 (RSI)
    
    Args:
        prices: 价格列表
        period: 周期 (默认 14)
    
    Returns:
        RSI 值 (0-100)
    """
    if len(prices) < period + 1:
        return 50.0  # 默认值
    
    # 计算价格变化
    changes = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
    
    # 分离上涨和下跌
    gains = [change if change > 0 else 0 for change in changes]
    losses = [-change if change < 0 else 0 for change in changes]
    
    # 计算平均上涨和下跌
    avg_gain = sum(gains[-period:]) / period
    avg_loss = sum(losses[-period:]) / period
    
    # 计算 RS 和 RSI
    if avg_loss == 0:
        return 100.0
    
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    
    return rsi


def calculate_bollinger_bands(prices: List[float], period: int = 20, 
                              std_dev: float = 2.0) -> dict:
    """
    计算布林带
    
    Args:
        prices: 价格列表
        period: 周期 (默认 20)
        std_dev: 标准差倍数 (默认 2)
    
    Returns:
        {"upper": 上轨, "middle": 中轨, "lower": 下轨}
    """
    if len(prices) < period:
        return {"upper": 0, "middle": 0, "lower": 0}
    
    # 中轨 = MA
    middle = calculate_ma(prices, period)
    
    # 计算标准差
    recent_prices = prices[-period:]
    variance = sum((p - middle) ** 2 for p in recent_prices) / period
    std = variance ** 0.5
    
    # 上轨和下轨
    upper = middle + std_dev * std
    lower = middle - std_dev * std
    
    return {
        "upper": upper,
        "middle": middle,
        "lower": lower
    }


def calculate_macd(prices: List[float], fast_period: int = 12,
                   slow_period: int = 26, signal_period: int = 9) -> dict:
    """
    计算 MACD
    
    Args:
        prices: 价格列表
        fast_period: 快线周期 (默认 12)
        slow_period: 慢线周期 (默认 26)
        signal_period: 信号线周期 (默认 9)
    
    Returns:
        {"macd": MACD线, "signal": 信号线, "histogram": 柱状图}
    """
    if len(prices) < slow_period + signal_period:
        return {"macd": 0, "signal": 0, "histogram": 0}
    
    # MACD 线 = 快 EMA - 慢 EMA
    fast_ema = calculate_ema(prices, fast_period)
    slow_ema = calculate_ema(prices, slow_period)
    macd = fast_ema - slow_ema
    
    # 信号线 = MACD 值的 EMA
    # 需要计算历史 MACD 值序列，然后对其取 EMA
    macd_values = []
    for i in range(slow_period - 1, len(prices)):
        fast = calculate_ema(prices[:i + 1], fast_period)
        slow = calculate_ema(prices[:i + 1], slow_period)
        macd_values.append(fast - slow)

    if len(macd_values) >= signal_period:
        signal = calculate_ema_from_list(macd_values, signal_period)
    else:
        signal = 0.0

    histogram = macd - signal

    return {
        "macd": round(macd, 6),
        "signal": round(signal, 6),
        "histogram": round(histogram, 6),
    }


def calculate_ema_from_list(values: List[float], period: int) -> float:
    """从值列表计算 EMA"""
    if len(values) < period:
        return 0.0
    multiplier = 2 / (period + 1)
    ema = sum(values[:period]) / period
    for v in values[period:]:
        ema = (v - ema) * multiplier + ema
    return ema