import { useState, useEffect } from 'react';
import Layout from '@/components/Layout';
import { accountApi, tradingApi, portfolioApi } from '@/services/api';

export default function PortfolioPage() {
  const [balance, setBalance] = useState(null);
  const [positions, setPositions] = useState([]);
  const [pnlHistory, setPnlHistory] = useState([]);
  const [tradeHistory, setTradeHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('assets');

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 30000);
    return () => clearInterval(interval);
  }, []);

  const loadData = async () => {
    try {
      const [balanceRes, posRes, pnlRes, tradeRes] = await Promise.allSettled([
        accountApi.getBalance(),
        tradingApi.getPositions(),
        accountApi.getPnlHistory(30),
        accountApi.getTradeHistory(50),
      ]);
      if (balanceRes.status === 'fulfilled') setBalance(balanceRes.value);
      if (posRes.status === 'fulfilled') setPositions(posRes.value?.positions || []);
      if (pnlRes.status === 'fulfilled') setPnlHistory(pnlRes.value?.history || []);
      if (tradeRes.status === 'fulfilled') setTradeHistory(tradeRes.value?.trades || []);
      setLoading(false);
    } catch (e) { console.error(e); setLoading(false); }
  };

  const totalValue = balance?.total_balance || 0;

  if (loading) return <Layout><div style={{ textAlign: 'center', padding: '4rem', color: 'var(--text-muted)' }}>加载中...</div></Layout>;

  return (
    <Layout>
      <div style={{ maxWidth: '1200px', margin: '0 auto' }}>
        <h1 style={{ fontSize: '20px', fontWeight: 600, marginBottom: '20px' }}>资产管理</h1>

        {/* Balance Cards */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '12px', marginBottom: '24px' }}>
          <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px' }}>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', margin: '0 0 4px' }}>总资产</p>
            <p style={{ fontSize: '1.5rem', fontWeight: 700, fontFamily: 'monospace', margin: 0 }}>${totalValue.toFixed(2)}</p>
          </div>
          <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px' }}>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', margin: '0 0 4px' }}>可用余额</p>
            <p style={{ fontSize: '1.5rem', fontWeight: 700, fontFamily: 'monospace', margin: 0 }}>${balance?.available_balance?.toFixed(2) || '0.00'}</p>
          </div>
          <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px' }}>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', margin: '0 0 4px' }}>持仓币种</p>
            <p style={{ fontSize: '1.5rem', fontWeight: 700, margin: 0 }}>{positions.length} 个</p>
          </div>
          <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px' }}>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', margin: '0 0 4px' }}>交易次数</p>
            <p style={{ fontSize: '1.5rem', fontWeight: 700, margin: 0 }}>{tradeHistory.length}</p>
          </div>
        </div>

        {/* Tabs */}
        <div style={{ display: 'flex', gap: '4px', marginBottom: '16px', background: 'var(--surface)', borderRadius: '8px', padding: '4px', width: 'fit-content' }}>
          {[{ key: 'assets', label: '持仓明细' }, { key: 'pnl', label: '盈亏曲线' }, { key: 'trades', label: '交易记录' }].map(tab => (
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
                {(balance?.assets || []).map((a, i) => (
                  <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                    <td style={{ padding: '12px 16px', fontWeight: 600 }}>{a.symbol}</td>
                    <td style={{ padding: '12px 16px', fontFamily: 'monospace' }}>{a.quantity}</td>
                    <td style={{ padding: '12px 16px', fontFamily: 'monospace', color: 'var(--text-secondary)' }}>{a.free}</td>
                    <td style={{ padding: '12px 16px', fontFamily: 'monospace', color: 'var(--text-muted)' }}>{a.used}</td>
                    <td style={{ padding: '12px 16px', fontFamily: 'monospace', fontWeight: 600 }}>${a.value?.toFixed(2)}</td>
                    <td style={{ padding: '12px 16px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <div style={{ flex: 1, height: '4px', background: 'var(--surface)', borderRadius: '2px', maxWidth: '100px' }}>
                          <div style={{ height: '100%', background: 'var(--primary-color)', borderRadius: '2px', width: `${totalValue > 0 ? (a.value / totalValue * 100) : 0}%` }} />
                        </div>
                        <span style={{ fontSize: '12px', fontFamily: 'monospace', color: 'var(--text-secondary)' }}>{totalValue > 0 ? (a.value / totalValue * 100).toFixed(1) : 0}%</span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* PnL Tab */}
        {activeTab === 'pnl' && (
          <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px' }}>
            <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '16px' }}>30日盈亏曲线</h3>
            {pnlHistory.length === 0 ? (
              <p style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '2rem' }}>暂无数据</p>
            ) : (
              <div style={{ display: 'flex', alignItems: 'flex-end', gap: '4px', height: '200px', padding: '0 10px' }}>
                {pnlHistory.map((d, i) => {
                  const maxAbs = Math.max(...pnlHistory.map(p => Math.abs(p.cumulative_pnl)), 1);
                  const height = Math.abs(d.cumulative_pnl) / maxAbs * 180 + 5;
                  const isPos = d.cumulative_pnl >= 0;
                  return (
                    <div key={i} style={{ flex: 1, maxWidth: '16px', height: `${height}px`, background: isPos ? 'var(--success-color)' : 'var(--danger-color)', borderRadius: '2px 2px 0 0', opacity: 0.8, position: 'relative' }} title={`${d.date}: $${d.cumulative_pnl.toFixed(2)}`}>
                      <span style={{ position: 'absolute', top: '-16px', left: '50%', transform: 'translateX(-50%)', fontSize: '8px', fontFamily: 'monospace', color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>${d.cumulative_pnl.toFixed(0)}</span>
                    </div>
                  );
                })}
              </div>
            )}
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
  );
}
