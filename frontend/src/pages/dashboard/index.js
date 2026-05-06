import Head from 'next/head';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/router';
import { accountApi, tradingApi, dashboardApi, strategyApi } from '@/services/api';

function Navbar() {
  const router = useRouter();
  const currentPath = router.pathname;
  const navItems = [
    { path: '/', label: '首页' },
    { path: '/dashboard', label: '仪表盘' },
    { path: '/trading', label: '交易' },
    { path: '/strategies', label: '策略' },
    { path: '/portfolio', label: '资产' },
  ];
  return (
    <nav style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.75rem 2rem', background: 'var(--surface)', borderBottom: '1px solid var(--border)', position: 'sticky', top: 0, zIndex: 100 }}>
      <div style={{ display: 'flex', gap: '1.5rem', alignItems: 'center' }}>
        <span onClick={() => router.push('/')} style={{ fontSize: '1.25rem', fontWeight: '700', color: 'var(--primary-color)', cursor: 'pointer' }}>道量化</span>
        {navItems.map(item => (
          <a key={item.path} href={item.path} style={{ padding: '0.5rem 0.75rem', borderRadius: '6px', fontSize: '0.875rem', color: currentPath === item.path ? 'var(--primary-color)' : 'var(--text-secondary)', background: currentPath === item.path ? 'rgba(24, 144, 255, 0.1)' : 'transparent', textDecoration: 'none' }}>
            {item.label}
          </a>
        ))}
      </div>
      <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
        <span style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>admin</span>
        <button onClick={() => { localStorage.removeItem('token'); router.push('/login'); }} style={{ padding: '0.375rem 0.75rem', background: 'transparent', border: '1px solid var(--border)', borderRadius: '6px', color: 'var(--text-secondary)', fontSize: '0.875rem', cursor: 'pointer' }}>退出</button>
      </div>
    </nav>
  );
}

function StatCard({ title, value, color, subtitle }) {
  return (
    <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px' }}>
      <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', margin: '0 0 8px 0' }}>{title}</p>
      <p style={{ fontSize: '1.75rem', fontWeight: 700, color: color || 'var(--text-primary)', margin: 0, fontFamily: 'monospace' }}>{value}</p>
      {subtitle && <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', margin: '4px 0 0 0' }}>{subtitle}</p>}
    </div>
  );
}

export default function Dashboard() {
  const router = useRouter();
  const [balance, setBalance] = useState(null);
  const [btcPrice, setBtcPrice] = useState(null);
  const [btcChange, setBtcChange] = useState(0);
  const [strategies, setStrategies] = useState([]);
  const [recentTrades, setRecentTrades] = useState([]);
  const [pnlData, setPnlData] = useState(null);
  const [riskMetrics, setRiskMetrics] = useState(null);
  const [positions, setPositions] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 30000);
    return () => clearInterval(interval);
  }, []);

  const loadData = async () => {
    try {
      const [balanceRes, priceRes, strategiesRes, tradesRes, pnlRes, riskRes, posRes] = await Promise.allSettled([
        accountApi.getBalance(),
        tradingApi.getPrice('BTCUSDT'),
        strategyApi.listStrategies(),
        accountApi.getTradeHistory(10),
        dashboardApi.getChart(7),
        dashboardApi.getRiskMetrics(),
        tradingApi.getPositions(),
      ]);
      if (balanceRes.status === 'fulfilled') setBalance(balanceRes.value);
      if (priceRes.status === 'fulfilled') { setBtcPrice(priceRes.value.price); setBtcChange(priceRes.value.change_pct || 0); }
      if (strategiesRes.status === 'fulfilled') setStrategies(strategiesRes.value || []);
      if (tradesRes.status === 'fulfilled') setRecentTrades(tradesRes.value?.trades || []);
      if (pnlRes.status === 'fulfilled') setPnlData(pnlRes.value);
      if (riskRes.status === 'fulfilled') setRiskMetrics(riskRes.value);
      if (posRes.status === 'fulfilled') setPositions(posRes.value?.positions || []);
      setLoading(false);
    } catch (error) {
      console.error('加载数据失败:', error);
      setLoading(false);
    }
  };

  const runningStrategies = (Array.isArray(strategies) ? strategies : []).filter(s => s.status === 'running').length;
  const totalPnl = pnlData?.pnl_curve ? pnlData.pnl_curve[pnlData.pnl_curve.length - 1]?.pnl || 0 : 0;
  const todayPnl = balance?.today_pnl || 0;

  if (loading) {
    return (
      <> 
        <Head><title>仪表盘 - 道量化</title></Head>
        <Navbar />
        <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '60vh' }}>
          <span style={{ color: 'var(--text-secondary)' }}>加载中...</span>
        </div>
      </>
    );
  }

  return (
    <> 
      <Head><title>仪表盘 - 道量化</title></Head>
      <Navbar />
      <div style={{ padding: '2rem', maxWidth: '1400px', margin: '0 auto' }}>
        <h1 style={{ fontSize: '1.75rem', marginBottom: '1.5rem', fontWeight: 600 }}>仪表盘</h1>

        {/* 数据卡片 */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem', marginBottom: '2rem' }}>
          <StatCard title="总资产 (USDT)" value={balance ? `${balance.total_balance?.toFixed(2) || '0.00'}` : '--'} color="var(--primary-color)" />
          <StatCard title="BTC 价格" value={btcPrice ? `$${btcPrice.toLocaleString()}` : '--'} color="var(--success-color)" subtitle={btcChange ? `${btcChange > 0 ? '+' : ''}${btcChange?.toFixed(2)}%` : ''} />
          <StatCard title="运行策略" value={`${runningStrategies} / ${strategies.length}`} color="var(--warning-color)" />
          <StatCard title="7日盈亏" value={`$${totalPnl?.toFixed(2) || '0.00'}`} color={totalPnl >= 0 ? 'var(--success-color)' : 'var(--danger-color)'} />
        </div>

        {/* 持仓列表 */}
        <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px', marginBottom: '1.5rem' }}>
          <h2 style={{ fontSize: '1.125rem', fontWeight: 600, marginBottom: '1rem' }}>当前持仓</h2>
          {positions.length === 0 ? (
            <p style={{ color: 'var(--text-muted)', textAlign: 'center', padding: '2rem' }}>暂无持仓</p>
          ) : (
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid var(--border)' }}>
                  {['币种', '数量', '当前价格', '价值 (USDT)', '24h涨跌'].map(h => (
                    <th key={h} style={{ textAlign: 'left', padding: '8px 12px', fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 500 }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {positions.map((p, i) => (
                  <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                    <td style={{ padding: '12px', fontWeight: 600 }}>{p.name}</td>
                    <td style={{ padding: '12px', fontFamily: 'monospace' }}>{p.quantity}</td>
                    <td style={{ padding: '12px', fontFamily: 'monospace' }}>${p.current_price?.toLocaleString()}</td>
                    <td style={{ padding: '12px', fontFamily: 'monospace' }}>${p.value?.toFixed(2)}</td>
                    <td style={{ padding: '12px', fontFamily: 'monospace', color: p.change_24h >= 0 ? 'var(--success-color)' : 'var(--danger-color)' }}>
                      {p.change_24h > 0 ? '+' : ''}{p.change_24h?.toFixed(2)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        {/* 最近交易 */}
        <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px' }}>
          <h2 style={{ fontSize: '1.125rem', fontWeight: 600, marginBottom: '1rem' }}>最近成交</h2>
          {recentTrades.length === 0 ? (
            <p style={{ color: 'var(--text-muted)', textAlign: 'center', padding: '2rem' }}>暂无成交记录</p>
          ) : (
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid var(--border)' }}>
                  {['时间', '交易对', '方向', '价格', '数量', '手续费'].map(h => (
                    <th key={h} style={{ textAlign: 'left', padding: '8px 12px', fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 500 }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {recentTrades.slice(0, 10).map((t, i) => (
                  <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                    <td style={{ padding: '10px 12px', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>{t.timestamp ? new Date(t.timestamp).toLocaleString('zh-CN') : '--'}</td>
                    <td style={{ padding: '10px 12px', fontWeight: 600 }}>{t.symbol}</td>
                    <td style={{ padding: '10px 12px', color: t.side === 'buy' ? 'var(--success-color)' : 'var(--danger-color)' }}>{t.side === 'buy' ? '买入' : '卖出'}</td>
                    <td style={{ padding: '10px 12px', fontFamily: 'monospace' }}>${t.price?.toLocaleString()}</td>
                    <td style={{ padding: '10px 12px', fontFamily: 'monospace' }}>{t.quantity}</td>
                    <td style={{ padding: '10px 12px', fontFamily: 'monospace', fontSize: '0.875rem', color: 'var(--text-muted)' }}>{t.fee?.cost || 0} {t.fee?.currency || ''}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </>
  );
}
