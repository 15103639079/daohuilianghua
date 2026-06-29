import { useState, useEffect } from 'react';
import Head from 'next/head';
import Layout from '@/components/Layout';
import { accountApi, tradingApi, portfolioApi } from '@/services/api';
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip, AreaChart, Area, XAxis, YAxis, CartesianGrid } from 'recharts';

const COLORS = ['#3b82f6', '#8b5cf6', '#22c55e', '#f59e0b', '#ef4444', '#06b6d4', '#ec4899'];

export default function PortfolioPage() {
  const [balance, setBalance] = useState(null);
  const [positions, setPositions] = useState([]);
  const [pnlHistory, setPnlHistory] = useState([]);
  const [distribution, setDistribution] = useState([]);
  const [tradeHistory, setTradeHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('assets');
  const [pnlDays, setPnlDays] = useState(30);

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 30000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    loadPnlHistory();
  }, [pnlDays]);

  const loadData = async () => {
    try {
      const [balanceRes, posRes, distRes, tradeRes] = await Promise.allSettled([
        accountApi.getBalance(),
        tradingApi.getLocalPositions(),
        portfolioApi.getDistribution(),
        accountApi.getTradeHistory(50),
      ]);
      if (balanceRes.status === 'fulfilled') setBalance(balanceRes.value);
      if (posRes.status === 'fulfilled') setPositions(posRes.value?.positions || []);
      if (distRes.status === 'fulfilled') setDistribution(distRes.value?.distribution || []);
      if (tradeRes.status === 'fulfilled') setTradeHistory(tradeRes.value?.trades || []);
      setLoading(false);
    } catch (e) { console.error(e); setLoading(false); }
  };

  const loadPnlHistory = async () => {
    try {
      const res = await accountApi.getPnlHistory(pnlDays);
      setPnlHistory(res?.history || []);
    } catch (e) { console.error(e); }
  };

  const totalValue = balance?.total_balance || 0;

  // 资产分布数据
  const pieData = distribution.length > 0
    ? distribution.map(d => ({ name: d.symbol, value: d.value || d.percentage }))
    : (balance?.assets || []).filter(a => a.value > 0).map(a => ({ name: a.symbol, value: a.value }));

  if (loading) return (
    <Layout>
      <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '60vh' }}>
        <span style={{ color: 'var(--text-muted)' }}>加载中...</span>
      </div>
    </Layout>
  );

  return (
    <>
      <Head><title>资产管理 - 道量化</title></Head>
      <Layout>
        <div style={{ maxWidth: '1200px', margin: '0 auto' }}>
          <h1 style={{ fontSize: '20px', fontWeight: 600, marginBottom: '20px' }}>资产管理</h1>

          {/* Balance Cards */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '12px', marginBottom: '24px' }}>
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px' }}>
              <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', margin: '0 0 4px' }}>总资产</p>
              <p style={{ fontSize: '1.5rem', fontWeight: 700, fontFamily: 'monospace', margin: 0, color: 'var(--primary-color)' }}>${totalValue.toFixed(2)}</p>
            </div>
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px' }}>
              <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', margin: '0 0 4px' }}>可用余额</p>
              <p style={{ fontSize: '1.5rem', fontWeight: 700, fontFamily: 'monospace', margin: 0 }}>${balance?.available_balance?.toFixed(2) || '0.00'}</p>
            </div>
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px' }}>
              <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', margin: '0 0 4px' }}>持仓币种</p>
              <p style={{ fontSize: '1.5rem', fontWeight: 700, margin: 0 }}>{(balance?.assets || []).filter(a => a.value > 0).length} 个</p>
            </div>
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px' }}>
              <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', margin: '0 0 4px' }}>交易次数</p>
              <p style={{ fontSize: '1.5rem', fontWeight: 700, margin: 0 }}>{tradeHistory.length}</p>
            </div>
          </div>

          {/* Top Section: Distribution Pie + PnL Curve */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '16px', marginBottom: '24px' }}>
            {/* Distribution Pie Chart */}
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px' }}>
              <h3 style={{ fontSize: '15px', fontWeight: 600, marginBottom: '16px' }}>资产分布</h3>
              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                <div style={{ width: '180px', height: '180px' }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie data={pieData} cx="50%" cy="50%" innerRadius={55} outerRadius={80} paddingAngle={2} dataKey="value">
                        {pieData.map((_, index) => (
                          <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px' }} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
                {/* Legend */}
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '6px', marginTop: '12px', width: '100%' }}>
                  {pieData.slice(0, 6).map((item, i) => (
                    <div key={item.name} style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px' }}>
                      <div style={{ width: '8px', height: '8px', borderRadius: '2px', background: COLORS[i], flexShrink: 0 }} />
                      <span style={{ color: 'var(--text-secondary)' }}>{item.name}</span>
                      <span style={{ color: 'var(--text-muted)', marginLeft: 'auto' }}>
                        {totalValue > 0 && item.value ? `${(item.value / totalValue * 100).toFixed(1)}%` : ''}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* PnL Curve */}
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
                <h3 style={{ fontSize: '15px', fontWeight: 600, margin: 0 }}>盈亏曲线</h3>
                <div style={{ display: 'flex', gap: '6px' }}>
                  {[{label: '7天', days: 7}, {label: '30天', days: 30}, {label: '90天', days: 90}].map(p => (
                    <button key={p.days} onClick={() => setPnlDays(p.days)} style={{
                      padding: '4px 10px', borderRadius: '4px', border: 'none',
                      background: pnlDays === p.days ? 'var(--primary-color)' : 'transparent',
                      color: pnlDays === p.days ? '#fff' : 'var(--text-secondary)',
                      fontSize: '12px', cursor: 'pointer',
                    }}>{p.label}</button>
                  ))}
                </div>
              </div>
              {pnlHistory.length > 0 ? (
                <div style={{ height: '200px' }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={pnlHistory}>
                      <defs>
                        <linearGradient id="colorPnl" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#22c55e" stopOpacity={0.3} />
                          <stop offset="95%" stopColor="#22c55e" stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                      <XAxis dataKey="date" stroke="var(--text-muted)" fontSize={11} />
                      <YAxis stroke="var(--text-muted)" fontSize={11} tickFormatter={v => `$${v}`} />
                      <Tooltip contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px' }} />
                      <Area type="monotone" dataKey="cumulative_pnl" stroke="#22c55e" fillOpacity={1} fill="url(#colorPnl)" name="累计盈亏" />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div style={{ height: '200px', display: 'flex', justifyContent: 'center', alignItems: 'center', color: 'var(--text-muted)' }}>暂无数据</div>
              )}
            </div>
          </div>

          {/* Tabs */}
          <div style={{ display: 'flex', gap: '4px', marginBottom: '16px', background: 'var(--surface)', borderRadius: '8px', padding: '4px', width: 'fit-content' }}>
            {[{ key: 'assets', label: '持仓明细' }, { key: 'pnl', label: '每日盈亏' }, { key: 'trades', label: '交易记录' }].map(tab => (
              <button key={tab.key} onClick={() => setActiveTab(tab.key)} style={{ padding: '8px 16px', borderRadius: '6px', border: 'none', background: activeTab === tab.key ? 'var(--primary-color)' : 'transparent', color: activeTab === tab.key ? '#fff' : 'var(--text-secondary)', fontSize: '13px', fontWeight: 500, cursor: 'pointer' }}>{tab.label}</button>
            ))}
          </div>

          {/* Assets Tab */}
          {activeTab === 'assets' && (
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', overflow: 'hidden' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)', background: 'var(--surface)' }}>
                    {['币种', '数量', '可用', '冻结', '价值 (USDT)', '占比'].map(h => (
                      <th key={h} style={{ textAlign: 'left', padding: '12px 16px', fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 500 }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {(balance?.assets || []).filter(a => parseFloat(a.quantity) > 0 || parseFloat(a.free) > 0).length > 0
                    ? (balance?.assets || []).filter(a => parseFloat(a.quantity) > 0 || parseFloat(a.free) > 0).map((a, i) => (
                      <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                        <td style={{ padding: '12px 16px', fontWeight: 600 }}>{a.symbol}</td>
                        <td style={{ padding: '12px 16px', fontFamily: 'monospace' }}>{a.quantity || a.free}</td>
                        <td style={{ padding: '12px 16px', fontFamily: 'monospace', color: 'var(--text-secondary)' }}>{a.free || a.quantity}</td>
                        <td style={{ padding: '12px 16px', fontFamily: 'monospace', color: 'var(--text-muted)' }}>{a.used || '0'}</td>
                        <td style={{ padding: '12px 16px', fontFamily: 'monospace', fontWeight: 600 }}>${a.value?.toFixed(2) || '0.00'}</td>
                        <td style={{ padding: '12px 16px' }}>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                            <div style={{ flex: 1, height: '4px', background: 'var(--surface)', borderRadius: '2px', maxWidth: '100px' }}>
                              <div style={{ height: '100%', background: COLORS[i % COLORS.length], borderRadius: '2px', width: `${totalValue > 0 ? (a.value / totalValue * 100) : 0}%` }} />
                            </div>
                            <span style={{ fontSize: '12px', fontFamily: 'monospace', color: 'var(--text-secondary)' }}>{totalValue > 0 ? (a.value / totalValue * 100).toFixed(1) : 0}%</span>
                          </div>
                        </td>
                      </tr>
                    ))
                    : <tr><td colSpan={6} style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>暂无持仓数据</td></tr>
                  }
                </tbody>
              </table>
            </div>
          )}

          {/* Daily PnL Tab */}
          {activeTab === 'pnl' && (
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', overflow: 'hidden' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)', background: 'var(--surface)' }}>
                    {['日期', '当日盈亏', '累计盈亏'].map(h => (
                      <th key={h} style={{ textAlign: 'left', padding: '12px 16px', fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 500 }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {pnlHistory.length > 0 ? pnlHistory.slice().reverse().map((d, i) => (
                    <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '10px 16px', color: 'var(--text-secondary)' }}>{d.date}</td>
                      <td style={{ padding: '10px 16px', fontFamily: 'monospace', color: d.daily_pnl >= 0 ? 'var(--success-color)' : 'var(--danger-color)', fontWeight: 500 }}>
                        {d.daily_pnl >= 0 ? '+' : ''}{d.daily_pnl?.toFixed(2)}
                      </td>
                      <td style={{ padding: '10px 16px', fontFamily: 'monospace', color: d.cumulative_pnl >= 0 ? 'var(--success-color)' : 'var(--danger-color)', fontWeight: 600 }}>
                        {d.cumulative_pnl >= 0 ? '+' : ''}{d.cumulative_pnl?.toFixed(2)}
                      </td>
                    </tr>
                  )) : (
                    <tr><td colSpan={3} style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>暂无盈亏数据</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          )}

          {/* Trades Tab */}
          {activeTab === 'trades' && (
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', overflow: 'hidden' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)', background: 'var(--surface)' }}>
                    {['时间', '交易对', '方向', '价格', '数量', '手续费', '盈亏'].map(h => (
                      <th key={h} style={{ textAlign: 'left', padding: '12px 16px', fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 500 }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {tradeHistory.length === 0 ? (
                    <tr><td colSpan={7} style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>暂无成交记录</td></tr>
                  ) : tradeHistory.slice(0, 30).map((t, i) => (
                    <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '10px 16px', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>{t.timestamp ? new Date(t.timestamp).toLocaleString('zh-CN') : '--'}</td>
                      <td style={{ padding: '10px 16px', fontWeight: 600 }}>{t.symbol}</td>
                      <td style={{ padding: '10px 16px', color: t.side === 'buy' ? 'var(--success-color)' : 'var(--danger-color)' }}>{t.side === 'buy' ? '买入' : '卖出'}</td>
                      <td style={{ padding: '10px 16px', fontFamily: 'monospace' }}>${t.price?.toLocaleString()}</td>
                      <td style={{ padding: '10px 16px', fontFamily: 'monospace' }}>{t.quantity}</td>
                      <td style={{ padding: '10px 16px', fontSize: '0.875rem', color: 'var(--text-muted)' }}>{t.fee?.cost || 0} {t.fee?.currency || ''}</td>
                      <td style={{ padding: '10px 16px', fontFamily: 'monospace', color: t.pnl >= 0 ? 'var(--success-color)' : 'var(--danger-color)' }}>{t.pnl ? `$${t.pnl.toFixed(2)}` : '--'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </Layout>
    </>
  );
}
