import Head from 'next/head';
import { useEffect, useState } from 'react';
import Layout from '@/components/Layout';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, AreaChart, Area } from 'recharts';
import { dashboardApi, marketApi } from '@/services/api';

const COLORS = ['#3b82f6', '#8b5cf6', '#22c55e', '#f59e0b', '#ef4444'];

// 中国A股指数（mock）
const marketIndices = [
  { name: '上证指数', code: '000001.SH', value: '2,891.95', change: '+1.02%' },
  { name: '深证成指', code: '399001.SZ', value: '8,876.23', change: '+1.15%' },
  { name: '创业板指', code: '399006.SZ', value: '1,732.64', change: '+0.98%' },
  { name: '中证500', code: '000905.SH', value: '4,982.45', change: '+1.23%' },
  { name: '沪深300', code: '000300.SH', value: '3,456.78', change: '+1.05%' },
];

export default function HomePage() {
  const [showAssets, setShowAssets] = useState(true);
  const [stats, setStats] = useState(null);
  const [chartData, setChartData] = useState([]);
  const [holdings, setHoldings] = useState([]);
  const [recentTrades, setRecentTrades] = useState([]);
  const [strategyPerf, setStrategyPerf] = useState([]);
  const [riskMetrics, setRiskMetrics] = useState(null);
  const [marketOverview, setMarketOverview] = useState([]);
  const [loading, setLoading] = useState(true);
  const [chartDays, setChartDays] = useState(7);

  useEffect(() => {
    loadDashboard();
  }, []);

  useEffect(() => {
    loadChart();
  }, [chartDays]);

  const loadDashboard = async () => {
    try {
      const [statsRes, holdingsRes, tradesRes, perfRes, riskRes, marketRes] = await Promise.allSettled([
        dashboardApi.getStats(),
        dashboardApi.getHoldings(),
        dashboardApi.getRecentTrades(10),
        dashboardApi.getStrategyPerformance(),
        dashboardApi.getRiskMetrics(),
        marketApi.getOverview(),
      ]);
      if (statsRes.status === 'fulfilled') setStats(statsRes.value);
      if (holdingsRes.status === 'fulfilled') setHoldings(holdingsRes.value?.holdings || []);
      if (tradesRes.status === 'fulfilled') setRecentTrades(tradesRes.value?.trades || []);
      if (perfRes.status === 'fulfilled') setStrategyPerf(perfRes.value?.performance || []);
      if (riskRes.status === 'fulfilled') setRiskMetrics(riskRes.value);
      if (marketRes.status === 'fulfilled') setMarketOverview(marketRes.value?.markets || []);
    } catch (e) {
      console.error('加载仪表盘失败', e);
    } finally {
      setLoading(false);
    }
  };

  const loadChart = async () => {
    try {
      const res = await dashboardApi.getChart(chartDays);
      if (res?.chart) setChartData(res.chart);
    } catch (e) {
      console.error('加载图表失败', e);
    }
  };

  const today = new Date();
  const todayStr = `${today.getFullYear()}年${today.getMonth() + 1}月${today.getDate()}日`;
  const dayNames = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六'];
  const dayName = dayNames[today.getDay()];

  return (
    <>
      <Head>
        <title>首页 - 道量化</title>
      </Head>
      <Layout>
        {/* Welcome */}
        <div style={{ marginBottom: '20px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <h1 style={{ fontSize: '22px', fontWeight: 600, margin: 0, color: 'var(--text-primary)' }}>
                欢迎回来，张交易员
              </h1>
              <p style={{ fontSize: '13px', color: 'var(--text-muted)', margin: '4px 0 0' }}>
                今天是 {todayStr} {dayName}
              </p>
            </div>
            <button style={{
              padding: '6px 14px',
              background: 'var(--surface)',
              border: '1px solid var(--border)',
              borderRadius: '6px',
              color: 'var(--text-secondary)',
              fontSize: '12px',
              cursor: 'pointer',
            }}>
              自定义布局
            </button>
          </div>
        </div>

        {/* Stat Cards */}
        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(4, 1fr)',
          gap: '16px',
          marginBottom: '20px',
        }}>
          <StatCard
            title="总资产"
            value={stats?.stats?.[0]?.value || '¥1,234,567.89'}
            sub={stats?.stats?.[0]?.sub || '+2.45%'}
            subLabel={stats?.stats?.[0]?.sub_label || '较昨日'}
            icon="👁"
            onToggle={() => setShowAssets(!showAssets)}
            hideValue={!showAssets}
          />
          <StatCard
            title="今日盈亏"
            value={stats?.stats?.[1]?.value || '¥12,345.67'}
            sub={stats?.stats?.[1]?.sub || '+1.01%'}
            subLabel={stats?.stats?.[1]?.sub_label || '较昨日'}
            color={stats?.stats?.[1]?.is_positive ? 'var(--success-color)' : 'var(--danger-color)'}
          />
          <StatCard
            title="总收益率"
            value={stats?.stats?.[2]?.value || '+15.67%'}
            sub={stats?.stats?.[2]?.sub || '+2.34%'}
            subLabel={stats?.stats?.[2]?.sub_label || '总收益'}
            color={stats?.stats?.[2]?.is_positive ? 'var(--success-color)' : 'var(--danger-color)'}
          />
          <StatCard
            title="可用资金"
            value={stats?.stats?.[3]?.value || '¥234,567.89'}
            sub=""
            subLabel={stats?.stats?.[3]?.sub_label || '可用金额'}
            color="var(--primary-color)"
          />
        </div>

        {/* Chart + Distribution */}
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '16px', marginBottom: '20px' }}>
          {/* Asset Trend Chart */}
          <Card title="资产趋势" extra={
            <div style={{ display: 'flex', gap: '8px' }}>
              {[{label: '7天', days: 7}, {label: '30天', days: 30}, {label: '90天', days: 90}].map((period) => (
                <span
                  key={period.days}
                  onClick={() => setChartDays(period.days)}
                  style={{
                    padding: '4px 10px',
                    borderRadius: '4px',
                    fontSize: '12px',
                    cursor: 'pointer',
                    background: chartDays === period.days ? 'var(--primary-color)' : 'transparent',
                    color: chartDays === period.days ? '#fff' : 'var(--text-secondary)',
                  }}
                >{period.label}</span>
              ))}
            </div>
          }>
            <div style={{ height: '220px', width: '100%' }}>
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData}>
                  <defs>
                    <linearGradient id="colorAsset" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3} />
                      <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="colorReturn" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#22c55e" stopOpacity={0.3} />
                      <stop offset="95%" stopColor="#22c55e" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="date" stroke="var(--text-muted)" fontSize={11} />
                  <YAxis yAxisId="left" stroke="var(--text-muted)" fontSize={11} tickFormatter={(v) => (v / 10000).toFixed(0) + '万'} />
                  <YAxis yAxisId="right" orientation="right" stroke="var(--text-muted)" fontSize={11} tickFormatter={(v) => v + '%'} />
                  <Tooltip
                    contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px' }}
                    labelStyle={{ color: 'var(--text-primary)' }}
                  />
                  <Area yAxisId="left" type="monotone" dataKey="总资产" stroke="#3b82f6" fillOpacity={1} fill="url(#colorAsset)" />
                  <Area yAxisId="right" type="monotone" dataKey="收益率" stroke="#22c55e" fillOpacity={1} fill="url(#colorReturn)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </Card>

          {/* Asset Distribution */}
          <Card title="资产分布">
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
              <div style={{ position: 'relative', width: '160px', height: '160px' }}>
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={holdings.length > 0 ? holdings.map(h => ({ name: h.name, value: parseFloat(h.value?.replace(/,/g, '')) || 0 })) : [
                        { name: 'BTC', value: 54.24 },
                        { name: 'ETH', value: 25.29 },
                        { name: 'SOL', value: 11.46 },
                        { name: 'BNB', value: 5.73 },
                        { name: '其他', value: 3.28 },
                      ]}
                      cx="50%"
                      cy="50%"
                      innerRadius={50}
                      outerRadius={75}
                      paddingAngle={2}
                      dataKey="value"
                    >
                      {(holdings.length > 0 ? holdings : []).map((_, index) => (
                        <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px' }}
                    />
                  </PieChart>
                </ResponsiveContainer>
                <div style={{
                  position: 'absolute',
                  top: '50%',
                  left: '50%',
                  transform: 'translate(-50%, -50%)',
                  textAlign: 'center',
                }}>
                  <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>总资产</div>
                  <div style={{ fontSize: '14px', fontWeight: 700, color: 'var(--text-primary)' }}>
                    {stats?.stats?.[0]?.value?.replace('¥', '¥1,234,567') || '¥1,234,567'}
                  </div>
                </div>
              </div>
              {/* Legend */}
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '6px', marginTop: '12px', width: '100%' }}>
                {(holdings.length > 0 ? holdings : [
                  { name: 'BTC' }, { name: 'ETH' }, { name: 'SOL' }, { name: 'BNB' }, { name: '其他' }
                ]).map((item, i) => (
                  <div key={item.name || item.symbol} style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px' }}>
                    <div style={{ width: '8px', height: '8px', borderRadius: '2px', background: COLORS[i], flexShrink: 0 }} />
                    <span style={{ color: 'var(--text-secondary)' }}>{item.name || item.symbol}</span>
                    <span style={{ color: 'var(--text-muted)', marginLeft: 'auto' }}>{item.pnl_pct || `${[54.24, 25.29, 11.46, 5.73, 3.28][i]}%`}</span>
                  </div>
                ))}
              </div>
            </div>
          </Card>
        </div>

        {/* Main Content: Holdings + Recent Trades + Right Panels */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px', marginBottom: '20px' }}>
          {/* Holdings */}
          <Card title="持仓概览">
            <div style={{ overflow: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
                <thead>
                  <tr>
                    {['名称', '持仓数量', '当前价', '持仓市值', '盈亏', '盈亏比例'].map(h => (
                      <th key={h} style={{
                        padding: '10px 12px',
                        textAlign: 'left',
                        color: 'var(--text-muted)',
                        fontWeight: 500,
                        borderBottom: '1px solid var(--border)',
                        fontSize: '12px',
                      }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {holdings.length > 0 ? holdings.map(h => (
                    <tr key={h.symbol}>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)' }}>
                        <div style={{ fontWeight: 500, color: 'var(--text-primary)' }}>{h.name}</div>
                        <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{h.symbol}</div>
                      </td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)' }}>{h.qty}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)' }}>¥{h.price}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)' }}>¥{h.value}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: h.pnl?.startsWith('+') ? 'var(--success-color)' : 'var(--danger-color)' }}>{h.pnl}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: h.pnl_pct?.startsWith('+') ? 'var(--success-color)' : 'var(--danger-color)' }}>{h.pnl_pct}</td>
                    </tr>
                  )) : [
                    { name: 'BTC', symbol: 'BTCUSDT', qty: '0.50', price: '68,500', value: '34,250', pnl: '+3,450', pnl_pct: '+11.20%' },
                    { name: 'ETH', symbol: 'ETHUSDT', qty: '5.00', price: '3,200', value: '16,000', pnl: '-680', pnl_pct: '-4.08%' },
                    { name: 'SOL', symbol: 'SOLUSDT', qty: '50.00', price: '145', value: '7,250', pnl: '+1,250', pnl_pct: '+20.83%' },
                    { name: 'BNB', symbol: 'BNBUSDT', qty: '10.00', price: '580', value: '5,800', pnl: '+420', pnl_pct: '+7.82%' },
                  ].map(h => (
                    <tr key={h.symbol}>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)' }}>
                        <div style={{ fontWeight: 500, color: 'var(--text-primary)' }}>{h.name}</div>
                        <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{h.symbol}</div>
                      </td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)' }}>{h.qty}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)' }}>¥{h.price}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)' }}>¥{h.value}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: h.pnl.startsWith('+') ? 'var(--success-color)' : 'var(--danger-color)' }}>{h.pnl.startsWith('+') ? '+' : ''}¥{h.pnl}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: h.pnl_pct.startsWith('+') ? 'var(--success-color)' : 'var(--danger-color)' }}>{h.pnl_pct}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          {/* Recent Trades */}
          <Card title="最近交易">
            <div style={{ overflow: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
                <thead>
                  <tr>
                    {['时间', '类型', '标的', '价格', '数量', '状态'].map(h => (
                      <th key={h} style={{
                        padding: '10px 12px',
                        textAlign: 'left',
                        color: 'var(--text-muted)',
                        fontWeight: 500,
                        borderBottom: '1px solid var(--border)',
                        fontSize: '12px',
                      }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {recentTrades.length > 0 ? recentTrades.map((t, i) => (
                    <tr key={i}>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)', fontFamily: 'monospace', fontSize: '12px' }}>{t.time}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: t.type === 'buy' ? 'var(--success-color)' : 'var(--danger-color)', fontWeight: 500 }}>
                        {t.type === 'buy' ? '买入' : '卖出'}
                      </td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)' }}>{t.symbol}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)' }}>{t.price}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)' }}>{t.qty}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--success-color)', fontSize: '12px' }}>{t.status}</td>
                    </tr>
                  )) : [
                    { time: '14:30:25', type: 'buy', symbol: 'BTCUSDT', price: '68,200', qty: '0.10', status: '已成交' },
                    { time: '14:25:18', type: 'sell', symbol: 'ETHUSDT', price: '3,220', qty: '2.00', status: '已成交' },
                    { time: '14:20:33', type: 'buy', symbol: 'SOLUSDT', price: '144.50', qty: '10.00', status: '已成交' },
                    { time: '14:15:45', type: 'sell', symbol: 'BNBUSDT', price: '582', qty: '5.00', status: '已成交' },
                  ].map((t, i) => (
                    <tr key={i}>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)', fontFamily: 'monospace', fontSize: '12px' }}>{t.time}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: t.type === 'buy' ? 'var(--success-color)' : 'var(--danger-color)', fontWeight: 500 }}>
                        {t.type === 'buy' ? '买入' : '卖出'}
                      </td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)' }}>{t.symbol}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)' }}>{t.price}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)' }}>{t.qty}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--success-color)', fontSize: '12px' }}>{t.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>

        {/* Strategy Performance + Risk Indicators */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px', marginBottom: '20px' }}>
          {/* Strategy Performance */}
          <Card title="策略绩效排名" extra={<span style={{ fontSize: '12px', color: 'var(--text-muted)', cursor: 'pointer' }}>更多指标 ›</span>}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
              <thead>
                <tr>
                  {['排名', '策略名称', '收益率', '最大回撤', '夏普比率', '状态'].map(h => (
                    <th key={h} style={{
                      padding: '10px 12px',
                      textAlign: 'left',
                      color: 'var(--text-muted)',
                      fontWeight: 500,
                      borderBottom: '1px solid var(--border)',
                      fontSize: '12px',
                    }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {strategyPerf.length > 0 ? strategyPerf.map(s => (
                  <tr key={s.name}>
                    <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)' }}>
                      <span style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        width: '20px',
                        height: '20px',
                        borderRadius: '50%',
                        background: s.rank <= 3 ? 'rgba(59, 130, 246, 0.2)' : 'transparent',
                        color: s.rank <= 3 ? 'var(--primary-color)' : 'var(--text-muted)',
                        fontSize: '11px',
                        fontWeight: 600,
                      }}>{s.rank}</span>
                    </td>
                    <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)', fontWeight: 500 }}>{s.name}</td>
                    <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--success-color)' }}>{s.return_rate}</td>
                    <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--danger-color)' }}>{s.max_drawdown}</td>
                    <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)' }}>{s.sharpe}</td>
                    <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: s.status === '运行中' ? 'var(--success-color)' : 'var(--text-muted)', fontSize: '12px' }}>{s.status}</td>
                  </tr>
                )) : [
                  { rank: 1, name: '趋势跟踪策略', return_rate: '+25.34%', max_drawdown: '-8.45%', sharpe: '1.34', status: '运行中' },
                  { rank: 2, name: '均值回归策略', return_rate: '+18.67%', max_drawdown: '-5.23%', sharpe: '1.56', status: '运行中' },
                  { rank: 3, name: '套利策略', return_rate: '+12.45%', max_drawdown: '-2.34%', sharpe: '2.12', status: '运行中' },
                ].map(s => (
                  <tr key={s.name}>
                    <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)' }}>
                      <span style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        width: '20px',
                        height: '20px',
                        borderRadius: '50%',
                        background: s.rank <= 3 ? 'rgba(59, 130, 246, 0.2)' : 'transparent',
                        color: s.rank <= 3 ? 'var(--primary-color)' : 'var(--text-muted)',
                        fontSize: '11px',
                        fontWeight: 600,
                      }}>{s.rank}</span>
                    </td>
                    <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)', fontWeight: 500 }}>{s.name}</td>
                    <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--success-color)' }}>{s.return_rate}</td>
                    <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--danger-color)' }}>{s.max_drawdown}</td>
                    <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: 'var(--text-primary)' }}>{s.sharpe}</td>
                    <td style={{ padding: '10px 12px', borderBottom: '1px solid rgba(48,54,61,0.4)', color: s.status === '运行中' ? 'var(--success-color)' : 'var(--text-muted)', fontSize: '12px' }}>{s.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          {/* Risk Indicators */}
          <Card title="风险指标" extra={<span style={{ fontSize: '12px', color: 'var(--text-muted)', cursor: 'pointer' }}>更多指标 ›</span>}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
              <RiskIndicator label="VaR (95%)" value={riskMetrics?.var_95 || '¥12,345.67'} sub={riskMetrics?.sharpe_ratio ? `${parseFloat(riskMetrics.sharpe_ratio) * 2}%` : '2.34%'} />
              <RiskIndicator label="最大回撤" value={riskMetrics?.max_drawdown || '-8.45%'} sub="历史最大" />
              <RiskIndicator label="夏普比率" value={riskMetrics?.sharpe_ratio || '1.34'} sub="优秀" color="var(--success-color)" />
              <RiskIndicator label="胜率" value={riskMetrics?.win_rate || '68.45%'} sub="良好" color="var(--success-color)" />
            </div>
          </Card>
        </div>

        {/* Right Side Panels (Market + Strategy Status + Notifications) */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '16px' }}>
          {/* Market */}
          <Card title="市场行情" extra={<span style={{ fontSize: '12px', color: 'var(--text-muted)', cursor: 'pointer' }}>查看更多 ›</span>}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {(marketOverview.length > 0 ? marketOverview.slice(0, 5) : marketIndices).map(m => (
                <div key={m.symbol || m.code} style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  padding: '6px 0',
                }}>
                  <div>
                    <div style={{ fontSize: '13px', color: 'var(--text-primary)', fontWeight: 500 }}>{m.symbol || m.name}</div>
                    <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{m.code || ''}</div>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <div style={{ fontSize: '13px', color: 'var(--text-primary)', fontWeight: 500 }}>{m.price?.toFixed(2) || m.value}</div>
                    <div style={{ fontSize: '12px', color: (m.price_change_percent || parseFloat(m.change)) >= 0 ? 'var(--success-color)' : 'var(--danger-color)' }}>
                      {(m.price_change_percent || parseFloat(m.change)) >= 0 ? '+' : ''}{(m.price_change_percent?.toFixed(2) || m.change)}%
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          {/* Strategy Status */}
          <Card title="策略运行状态" extra={<span style={{ fontSize: '12px', color: 'var(--text-muted)', cursor: 'pointer' }}>查看更多 ›</span>}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {(strategyPerf.length > 0 ? strategyPerf : [
                { name: '趋势跟踪策略', status: '运行中' },
                { name: '均值回归策略', status: '运行中' },
                { name: '网格交易策略', status: '已停止' },
                { name: '套利策略', status: '运行中' },
                { name: '动量策略', status: '已停止' },
              ]).map(s => (
                <div key={s.name} style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <div style={{
                      width: '8px',
                      height: '8px',
                      borderRadius: '50%',
                      background: s.status === '运行中' || s.status === 'running' ? 'var(--success-color)' : 'var(--text-muted)',
                    }} />
                    <span style={{ fontSize: '13px', color: 'var(--text-primary)' }}>{s.name}</span>
                  </div>
                  <button style={{
                    padding: '4px 12px',
                    borderRadius: '4px',
                    fontSize: '12px',
                    border: '1px solid var(--border)',
                    background: 'transparent',
                    color: s.status === '运行中' || s.status === 'running' ? 'var(--danger-color)' : 'var(--success-color)',
                    cursor: 'pointer',
                  }}>
                    {s.status === '运行中' || s.status === 'running' ? '停止' : '启动'}
                  </button>
                </div>
              ))}
            </div>
          </Card>

          {/* Notifications */}
          <Card title="系统通知" extra={<span style={{ fontSize: '12px', color: 'var(--text-muted)', cursor: 'pointer' }}>查看更多 ›</span>}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {[
                { text: '均值回归策略已停止', time: '2分钟前', type: 'warning' },
                { text: '订单 #20240115001 执行成功', time: '5分钟前', type: 'success' },
                { text: '系统维护通知', time: '1小时前', type: 'info' },
                { text: '新版本更新发布', time: '2小时前', type: 'info' },
              ].map((n, i) => (
                <div key={i} style={{ display: 'flex', gap: '8px', fontSize: '13px' }}>
                  <span style={{
                    width: '18px',
                    height: '18px',
                    borderRadius: '50%',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontSize: '10px',
                    flexShrink: 0,
                    background: n.type === 'warning' ? 'rgba(245,158,11,0.2)' : n.type === 'success' ? 'rgba(34,197,94,0.2)' : 'rgba(59,130,246,0.2)',
                    color: n.type === 'warning' ? '#f59e0b' : n.type === 'success' ? '#22c55e' : '#3b82f6',
                  }}>
                    {n.type === 'warning' ? '!' : n.type === 'success' ? '✓' : 'i'}
                  </span>
                  <div style={{ flex: 1 }}>
                    <div style={{ color: 'var(--text-primary)' }}>{n.text}</div>
                    <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{n.time}</div>
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </Layout>
    </>
  );
}

function StatCard({ title, value, sub, subLabel, icon, onToggle, hideValue, color }) {
  return (
    <div style={{
      background: 'var(--card-bg)',
      borderRadius: '12px',
      padding: '20px',
      border: '1px solid var(--border)',
      position: 'relative',
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
        <span style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>{title}</span>
        {icon && (
          <span onClick={onToggle} style={{ cursor: 'pointer', fontSize: '14px', color: 'var(--text-muted)' }}>
            {hideValue ? '🔒' : icon}
          </span>
        )}
      </div>
      <div style={{
        fontSize: '24px',
        fontWeight: 700,
        color: color || 'var(--text-primary)',
        fontFamily: hideValue ? 'inherit' : 'monospace',
        marginBottom: '4px',
      }}>
        {hideValue ? '****' : value}
      </div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{subLabel}</span>
        {sub && <span style={{ fontSize: '12px', color: 'var(--success-color)', fontWeight: 500 }}>{sub}</span>}
      </div>
    </div>
  );
}

function Card({ title, extra, children }) {
  return (
    <div style={{
      background: 'var(--card-bg)',
      borderRadius: '12px',
      border: '1px solid var(--border)',
      padding: '20px',
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
        <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 600, color: 'var(--text-primary)' }}>{title}</h3>
        {extra}
      </div>
      {children}
    </div>
  );
}

function RiskIndicator({ label, value, sub, color }) {
  return (
    <div style={{
      background: 'var(--surface)',
      borderRadius: '8px',
      padding: '14px',
      border: '1px solid var(--border)',
    }}>
      <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginBottom: '6px' }}>{label}</div>
      <div style={{ fontSize: '20px', fontWeight: 700, color: color || 'var(--text-primary)', fontFamily: 'monospace' }}>{value}</div>
      <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '2px' }}>{sub}</div>
    </div>
  );
}
