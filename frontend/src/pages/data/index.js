import { useState, useEffect } from 'react';
import Layout from '@/components/Layout';
import { tradingApi, marketApi } from '@/services/api';

export default function DataPage() {
  const [markets, setMarkets] = useState([]);
  const [overview, setOverview] = useState([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [sortBy, setSortBy] = useState('symbol');
  const [sortDir, setSortDir] = useState('asc');

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 10000);
    return () => clearInterval(interval);
  }, []);

  const loadData = async () => {
    try {
      const [marketsRes, overviewRes] = await Promise.allSettled([
        tradingApi.getMarkets(),
        marketApi.getOverview(),
      ]);
      if (marketsRes.status === 'fulfilled') setMarkets(marketsRes.value?.markets || []);
      if (overviewRes.status === 'fulfilled') setOverview(overviewRes.value?.markets || []);
      setLoading(false);
    } catch (e) { console.error(e); setLoading(false); }
  };

  const handleSort = (field) => {
    if (sortBy === field) setSortDir(d => d === 'asc' ? 'desc' : 'asc');
    else { setSortBy(field); setSortDir('asc'); }
  };

  const filtered = markets
    .filter(m => m.symbol.toLowerCase().includes(search.toLowerCase()))
    .sort((a, b) => {
      const av = a[sortBy] || 0, bv = b[sortBy] || 0;
      if (typeof av === 'string') return sortDir === 'asc' ? av.localeCompare(bv) : bv.localeCompare(av);
      return sortDir === 'asc' ? av - bv : bv - av;
    })
    .slice(0, 50);

  // Match overview data with markets
  const overviewMap = {};
  overview.forEach(o => { overviewMap[o.symbol] = o; });

  return (
    <Layout>
      <div style={{ maxWidth: '1200px', margin: '0 auto' }}>
        <h1 style={{ fontSize: '20px', fontWeight: 600, marginBottom: '20px' }}>行情数据</h1>

        {/* Hot Tickers */}
        <div style={{ marginBottom: '24px' }}>
          <h2 style={{ fontSize: '16px', fontWeight: 600, marginBottom: '12px' }}>🔥 热门行情</h2>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))', gap: '12px' }}>
            {overview.map(t => (
              <div key={t.symbol} style={{ background: 'var(--card-bg)', borderRadius: '10px', border: '1px solid var(--border)', padding: '14px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
                  <span style={{ fontWeight: 600, fontSize: '14px' }}>{t.symbol}</span>
                  <span style={{ fontSize: '12px', padding: '2px 6px', borderRadius: '4px', background: t.price_change_percent >= 0 ? 'rgba(34,197,94,0.15)' : 'rgba(239,68,68,0.15)', color: t.price_change_percent >= 0 ? 'var(--success-color)' : 'var(--danger-color)' }}>
                    {t.price_change_percent > 0 ? '+' : ''}{t.price_change_percent?.toFixed(2)}%
                  </span>
                </div>
                <p style={{ fontSize: '16px', fontWeight: 700, fontFamily: 'monospace', margin: '4px 0 0' }}>${t.price?.toLocaleString()}</p>
              </div>
            ))}
          </div>
        </div>

        {/* Market Table */}
        <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', overflow: 'hidden' }}>
          <div style={{ padding: '16px', borderBottom: '1px solid var(--border)', display: 'flex', gap: '12px', alignItems: 'center' }}>
            <input value={search} onChange={e => setSearch(e.target.value)} placeholder="搜索交易对..." style={{ flex: 1, maxWidth: '300px', padding: '8px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', outline: 'none' }} />
            <span style={{ fontSize: '13px', color: 'var(--text-muted)' }}>共 {filtered.length} 个交易对</span>
          </div>

          {loading ? <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)' }}>加载市场中...</div> : (
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid var(--border)', background: 'var(--surface)' }}>
                  {[
                    { key: 'symbol', label: '交易对' },
                    { key: 'base', label: '基础币种' },
                    { key: 'active', label: '状态' },
                  ].map(col => (
                    <th key={col.key} onClick={() => handleSort(col.key)} style={{ textAlign: 'left', padding: '12px 16px', fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 500, cursor: 'pointer' }}>
                      {col.label} {sortBy === col.key ? (sortDir === 'asc' ? '↑' : '↓') : ''}
                    </th>
                  ))}
                  <th style={{ textAlign: 'left', padding: '12px 16px', fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 500 }}>24h价格</th>
                  <th style={{ textAlign: 'left', padding: '12px 16px', fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 500 }}>24h涨跌</th>
                  <th style={{ textAlign: 'left', padding: '12px 16px', fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 500 }}>24h成交量</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map(m => {
                  const o = overviewMap[m.symbol];
                  return (
                    <tr key={m.symbol} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '10px 16px', fontWeight: 600 }}>{m.symbol}</td>
                      <td style={{ padding: '10px 16px', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>{m.base}</td>
                      <td style={{ padding: '10px 16px' }}>
                        <span style={{ fontSize: '12px', padding: '2px 8px', borderRadius: '4px', background: m.active ? 'rgba(34,197,94,0.15)' : 'rgba(156,163,175,0.15)', color: m.active ? 'var(--success-color)' : 'var(--text-muted)' }}>
                          {m.active ? '交易中' : '已下架'}
                        </span>
                      </td>
                      <td style={{ padding: '10px 16px', fontFamily: 'monospace' }}>${o?.price?.toLocaleString() || '--'}</td>
                      <td style={{ padding: '10px 16px', fontFamily: 'monospace', color: (o?.price_change_percent || 0) >= 0 ? 'var(--success-color)' : 'var(--danger-color)' }}>
                        {o?.price_change_percent ? `${o.price_change_percent > 0 ? '+' : ''}${o.price_change_percent.toFixed(2)}%` : '--'}
                      </td>
                      <td style={{ padding: '10px 16px', fontFamily: 'monospace', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                        {o?.volume_24h?.toFixed(2) || '--'}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </Layout>
  );
}
