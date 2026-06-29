"""
绩效分析器 - 计算回测后的各种绩效指标

指标:
- 总收益 / 年化收益
- 夏普比率 / 索提诺比率
- 最大回撤 (含日期)
- 胜率 / 盈亏比
- 卡玛比率
- 月度收益表
- 权益曲线
"""
import math
from datetime import datetime, timedelta
from typing import Optional
from logger import logger


class PerformanceAnalyzer:
    """回测绩效分析器"""

    RISK_FREE_RATE = 0.03  # 无风险利率 3% (年化)

    def __init__(self):
        self.equity_curve: list[float] = []
        self.trades: list[dict] = []
        self.initial_capital: float = 10000.0
        self.final_equity: float = 10000.0

    def analyze(self, equity_curve: list[float], trades: list[dict],
                initial_capital: float, start_time: str = None,
                end_time: str = None) -> dict:
        """
        计算所有绩效指标

        Args:
            equity_curve: 每根K线对应的权益值
            trades: 成交记录列表
            initial_capital: 初始资金
            start_time: 回测开始时间
            end_time: 回测结束时间
        """
        self.equity_curve = equity_curve
        self.trades = trades
        self.initial_capital = initial_capital
        self.final_equity = equity_curve[-1] if equity_curve else initial_capital

        total_return = (self.final_equity - initial_capital) / initial_capital

        # 计算收益率序列
        returns = self._calc_returns()

        # 计算交易天数
        trading_days = self._calc_trading_days(start_time, end_time)

        # 年化收益率
        annualized_return = self._annualize_return(total_return, trading_days)

        # 各指标
        sharpe = self._calc_sharpe(returns, trading_days) if returns else 0
        sortino = self._calc_sortino(returns, trading_days) if returns else 0
        max_dd, max_dd_start, max_dd_end = self._calc_max_drawdown()
        calmar = annualized_return / abs(max_dd) if max_dd != 0 else 0

        # 交易统计
        win_rate, profit_factor, avg_win, avg_loss, total_pnl = self._calc_trade_stats()

        # 月度收益
        monthly = self._calc_monthly_returns(start_time, end_time)

        report = {
            # 基本信息
            "initial_capital": round(initial_capital, 2),
            "final_equity": round(self.final_equity, 2),
            "total_return": round(total_return, 4),
            "total_return_pct": f"{total_return:.2%}",
            "total_pnl": round(total_pnl, 2),
            "trading_days": trading_days,

            # 年化指标
            "annualized_return": round(annualized_return, 4),
            "annualized_return_pct": f"{annualized_return:.2%}",

            # 风险指标
            "sharpe_ratio": round(sharpe, 3),
            "sortino_ratio": round(sortino, 3),
            "max_drawdown": round(max_dd, 4),
            "max_drawdown_pct": f"{max_dd:.2%}",
            "max_drawdown_start": max_dd_start,
            "max_drawdown_end": max_dd_end,
            "calmar_ratio": round(calmar, 3),

            # 交易统计
            "total_trades": len([t for t in trades if t.get("pnl") is not None]),
            "win_rate": round(win_rate, 4),
            "win_rate_pct": f"{win_rate:.2%}",
            "profit_factor": round(profit_factor, 3),
            "avg_win": round(avg_win, 2),
            "avg_loss": round(avg_loss, 2),
            "avg_trade_pnl": round(total_pnl / max(len(trades), 1), 2),

            # 分级评价
            "rating": self._get_rating(sharpe, max_dd, win_rate, profit_factor),

            # 月度收益
            "monthly_returns": monthly,

            # 详细数据
            "equity_curve": [round(e, 2) for e in equity_curve],
            "trades": trades,
        }

        return report

    def _calc_returns(self) -> list[float]:
        """计算每期收益率"""
        if len(self.equity_curve) < 2:
            return []
        returns = []
        for i in range(1, len(self.equity_curve)):
            prev = self.equity_curve[i - 1]
            curr = self.equity_curve[i]
            if prev > 0:
                returns.append((curr - prev) / prev)
        return returns

    def _calc_trading_days(self, start_time: str = None, end_time: str = None) -> int:
        """估算交易天数 (粗略按K线数量估算)"""
        # 按每根K线间距估算
        klines = len(self.equity_curve)
        if klines <= 1:
            return 1
        # 粗略按每小时一根K线, 每天24根, 但实际交易时间约每天约24根
        return max(int(klines / 24), 1)

    def _annualize_return(self, total_return: float, trading_days: int) -> float:
        """年化收益率"""
        if trading_days <= 0:
            return total_return
        years = trading_days / 365
        if years <= 0:
            return total_return
        return (1 + total_return) ** (1 / years) - 1

    def _calc_sharpe(self, returns: list[float], trading_days: int) -> float:
        """夏普比率"""
        if not returns:
            return 0
        avg_ret = sum(returns) / len(returns)
        # 年化
        periods_per_year = len(returns) / (trading_days / 365) if trading_days > 0 else len(returns)
        if periods_per_year <= 0:
            return 0
        annualized_ret = avg_ret * periods_per_year
        # 标准差年化
        if len(returns) < 2:
            return 0
        mean = avg_ret
        variance = sum((r - mean) ** 2 for r in returns) / (len(returns) - 1)
        std = math.sqrt(variance)
        annualized_std = std * math.sqrt(periods_per_year)
        if annualized_std == 0:
            return 0
        return (annualized_ret - self.RISK_FREE_RATE) / annualized_std

    def _calc_sortino(self, returns: list[float], trading_days: int) -> float:
        """索提诺比率 (只惩罚下行波动)"""
        if not returns:
            return 0
        avg_ret = sum(returns) / len(returns)
        periods_per_year = len(returns) / (trading_days / 365) if trading_days > 0 else len(returns)
        if periods_per_year <= 0:
            return 0
        annualized_ret = avg_ret * periods_per_year
        # 下行标准差
        downside = [min(r, 0) for r in returns]
        if len(downside) < 2:
            return 0
        mean_d = sum(downside) / len(downside)
        variance_d = sum((d - mean_d) ** 2 for d in downside) / (len(downside) - 1)
        std_d = math.sqrt(variance_d)
        annualized_std_d = std_d * math.sqrt(periods_per_year)
        if annualized_std_d == 0:
            return 0
        return (annualized_ret - self.RISK_FREE_RATE) / annualized_std_d

    def _calc_max_drawdown(self) -> tuple[float, Optional[str], Optional[str]]:
        """计算最大回撤及起止时间"""
        if len(self.equity_curve) < 2:
            return 0.0, None, None

        peak = self.equity_curve[0]
        max_dd = 0.0
        dd_start_idx = 0
        dd_end_idx = 0
        peak_idx = 0

        for i, eq in enumerate(self.equity_curve):
            if eq > peak:
                peak = eq
                peak_idx = i
            dd = (peak - eq) / peak if peak > 0 else 0
            if dd > max_dd:
                max_dd = dd
                dd_start_idx = peak_idx
                dd_end_idx = i

        return max_dd, f"K线#{dd_start_idx}", f"K线#{dd_end_idx}"

    def _calc_trade_stats(self) -> tuple:
        """交易统计: 胜率, 盈亏比, 平均盈亏"""
        sell_trades = [t for t in self.trades if t.get("side") == "sell" and t.get("pnl") is not None]
        if not sell_trades:
            return 0, 0, 0, 0, 0

        wins = [t["pnl"] for t in sell_trades if t["pnl"] > 0]
        losses = [t["pnl"] for t in sell_trades if t["pnl"] <= 0]

        total_trades = len(sell_trades)
        win_count = len(wins)
        win_rate = win_count / total_trades if total_trades > 0 else 0

        total_profit = sum(wins) if wins else 0
        total_loss = abs(sum(losses)) if losses else 0
        profit_factor = total_profit / total_loss if total_loss > 0 else (999 if total_profit > 0 else 0)

        avg_win = sum(wins) / len(wins) if wins else 0
        avg_loss = sum(losses) / len(losses) if losses else 0
        total_pnl = sum(t["pnl"] for t in sell_trades)

        return win_rate, profit_factor, avg_win, avg_loss, total_pnl

    def _calc_monthly_returns(self, start_time: str = None, end_time: str = None) -> list[dict]:
        """月度收益明细"""
        if len(self.equity_curve) < 2:
            return []

        # 简化: 按K线数量分段
        monthly = []
        n = len(self.equity_curve)
        chunk_size = max(1, n // max(1, min(12, n // 30)))

        month_num = 1
        for i in range(0, n, chunk_size):
            end_idx = min(i + chunk_size, n - 1)
            start_val = self.equity_curve[i]
            end_val = self.equity_curve[end_idx]
            ret = (end_val - start_val) / start_val if start_val > 0 else 0
            monthly.append({
                "period": f"Period-{month_num}",
                "start_equity": round(start_val, 2),
                "end_equity": round(end_val, 2),
                "return": round(ret, 4),
                "return_pct": f"{ret:.2%}",
            })
            month_num += 1

        return monthly

    def _get_rating(self, sharpe: float, max_dd: float, win_rate: float,
                    profit_factor: float) -> str:
        """
        综合评级 (A+ ~ F)

        A+: 夏普>2, 回撤<10%, 胜率>60%, 盈亏比>2
        A:  夏普>1.5, 回撤<15%
        B:  夏普>1, 回撤<25%
        C:  夏普>0.5, 回撤<35%
        D:  夏普>0, 回撤<50%
        F:  亏钱
        """
        score = 0

        if sharpe >= 2:
            score += 3
        elif sharpe >= 1.5:
            score += 2
        elif sharpe >= 1:
            score += 1
        elif sharpe <= 0:
            score -= 1

        if max_dd <= 0.10:
            score += 3
        elif max_dd <= 0.15:
            score += 2
        elif max_dd <= 0.25:
            score += 1
        elif max_dd >= 0.50:
            score -= 1

        if win_rate >= 0.60:
            score += 1
        if profit_factor >= 2:
            score += 1

        if score >= 7:
            return "A+"
        elif score >= 5:
            return "A"
        elif score >= 3:
            return "B"
        elif score >= 1:
            return "C"
        elif score >= -1:
            return "D"
        else:
            return "F"
