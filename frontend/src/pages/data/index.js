import { useState, useEffect } from 'react';
import Head from 'next/head';
import Layout from '@/components/Layout';
import { tradingApi, marketApi } from '@/services/api';
import KlineChart from '@/components/KlineChart';

export default function DataPage() {
  const [markets, setMarkets] = useState([]);
  const [overview, setOverview] = useState([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [sortBy, setSortBy] = useState('symbol');
  const [sortDir, setSortDir] = useState('asc');
  const [favorites, setFavorites] = useState(['BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'SOLUSDT']);
  const [detailSymbol, setDetailSymbol] = useState(null);
  const [detailKlines, setDetailKlines] = useState([]);
  const [detailLoading, setDetailLoading] = useState(false);
  const [activeTab, setActiveTab] = useState('all'); // all, favorites

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 10000);
    return () => clearInterval(interval);
  }, []);

  // 加载收藏列表从 localStorage
  useEffect(() => {
    const saved = localStorage.getItem('favorite_symbols');
    if (saved) {
      try { setFavorites(JSON.parse(saved)); } catch (e) {}
    }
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

  const toggleFavorite = (symbol) => {
    const newFavs = favorites.includes(symbol)
      ? favorites.filter(s => s !== symbol)
      : [...favorites, symbol];
    setFavorites(newFavs);
    localStorage.setItem('favorite_symbols', JSON.stringify(newFavs));
  };

  const openDetail = async (symbol) => {
    setDetailSymbol(symbol);
    setDetailLoading(true);
    try {
      const res = await tradingApi.getKlines(symbol, '1h', 50);
      setDetailKlines(res?.data || []);
    } catch (e) { console.error(e); }
    setDetailLoading(false);
  };

  const filtered = markets
    .filter(m => {
      const matchSearch = m.symbol.toLowerCase().includes(search.toLowerCase());
      if (activeTab === 'favorites') return matchSearch && favorites.includes(m.symbol);
      return matchSearch;
    })
    .sort((a, b) => {
      const av = a[sortBy] || 0, bv = b[sortBy] || 0;
      if (typeof av === 'string') return sortDir === 'asc' ? av.localeCompare(bv) : bv.localeCompare(av);
      return sortDir === 'asc' ? av - bv : bv - av;
    })
    .slice(0, 100);

  const overviewMap = {};
  overview.forEach(o => { overviewMap[o.symbol] = o; });

  return (
    <>
      <Head><title>行情数据 - 道量化</title></Head>
      <Layout>
        <div style={{ maxWidth: '1200px', margin: '0 auto' }}>
          <h1 style={{ fontSize: '20px', fontWeight: 600, marginBottom: '20px' }}>行情数据</h1>

          {/* Hot Tickers */}
          <div style={{ marginBottom: '24px' }}>
            <h2 style={{ fontSize: '16px', fontWeight: 600, marginBottom: '12px' }}>热门行情</h2>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))', gap: '12px' }}>
              {overview.map(t => (
                <div key={t.symbol} onClick={() => openDetail(t.symbol)} style={{ background: 'var(--card-bg)', borderRadius: '10px', border: '1px solid var(--border)', padding: '14px', cursor: 'pointer', transition: 'all 0.2s' }}
                  onMouseEnter={e => e.currentTarget.style.borderColor = 'var(--primary-color)'}
                  onMouseLeave={e => e.currentTarget.style.borderColor = 'var(--border)'}
                >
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
            <div style={{ padding: '16px', borderBottom: '1px solid var(--border)', display: 'flex', gap: '12px', alignItems: 'center', flexWrap: 'wrap' }}>
              <input value={search} onChange={e => setSearch(e.target.value)} placeholder="搜索交易对..." style={{ flex: 1, maxWidth: '300px', padding: '8px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', outline: 'none' }} />
              <div style={{ display: 'flex', gap: '4px', background: 'var(--surface)', borderRadius: '6px', padding: '2px' }}>
                {[{ key: 'all', label: '全部' }, { key: 'favorites', label: '收藏' }].map(tab => (
                  <button key={tab.key} onClick={() => setActiveTab(tab.key)} style={{
                    padding: '6px 12px', borderRadius: '4px', border: 'none',
                    background: activeTab === tab.key ? 'var(--primary-color)' : 'transparent',
                    color: activeTab === tab.key ? '#fff' : 'var(--text-secondary)',
                    fontSize: '12px', cursor: 'pointer',
                  }}>{tab.label}</button>
                ))}
              </div>
              <span style={{ fontSize: '13px', color: 'var(--text-muted)' }}>共 {filtered.length} 个交易对</span>
            </div>

            {loading ? <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)' }}>加载市场中...</div> : (
              <div style={{ overflowX: 'auto' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                  <thead>
                    <tr style={{ borderBottom: '1px solid var(--border)', background: 'var(--surface)' }}>
                      <th style={{ width: '40px', padding: '12px 8px' }}></th>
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
                      <th style={{ textAlign: 'left', padding: '12px 16px', fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 500 }}>操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map(m => {
                      const o = overviewMap[m.symbol];
                      const isFav = favorites.includes(m.symbol);
                      return (
                        <tr key={m.symbol} style={{ borderBottom: '1px solid var(--border)' }}
                          onMouseEnter={e => e.currentTarget.style.background = 'var(--surface-hover)'}
                          onMouseLeave={e => e.currentTarget.style.background = 'transparent'}
                        >
                          <td style={{ padding: '10px 8px' }}>
                            <span onClick={() => toggleFavorite(m.symbol)} style={{ cursor: 'pointer', fontSize: '14px' }}>
                              {isFav ? '★' : '☆'}
                            </span>
                          </td>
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
                          <td style={{ padding: '10px 16px' }}>
                            <button onClick={() => openDetail(m.symbol)} style={{ padding: '4px 10px', borderRadius: '4px', border: '1px solid var(--border)', background: 'transparent', color: 'var(--primary-color)', fontSize: '12px', cursor: 'pointer' }}>
                              详情
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        {/* Detail Modal */}
        {detailSymbol && (
          <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.5)', display: 'flex', justifyContent: 'center', alignItems: 'center', zIndex: 100 }} onClick={() => setDetailSymbol(null)}>
            <div style={{ background: 'var(--card-bg)', borderRadius: '16px', border: '1px solid var(--border)', padding: '24px', width: '90%', maxWidth: '700px', maxHeight: '80vh', overflowY: 'auto' }} onClick={e => e.stopPropagation()}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
                <h2 style={{ fontSize: '18px', fontWeight: 600, margin: 0 }}>{detailSymbol} 行情详情</h2>
                <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                  <span onClick={() => toggleFavorite(detailSymbol)} style={{ cursor: 'pointer', fontSize: '18px' }}>
                    {favorites.includes(detailSymbol) ? '★' : '☆'}
                  </span>
                  <span onClick={() => setDetailSymbol(null)} style={{ cursor: 'pointer', fontSize: '18px', color: 'var(--text-muted)' }}>×</span>
                </div>
              </div>

              {/* Price info */}
              {overviewMap[detailSymbol] && (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '12px', marginBottom: '20px' }}>
                  <div style={{ background: 'var(--surface)', borderRadius: '8px', padding: '12px' }}>
                    <p style={{ fontSize: '11px', color: 'var(--text-muted)', margin: '0 0 4px' }}>当前价格</p>
                    <p style={{ fontSize: '18px', fontWeight: 700, fontFamily: 'monospace', margin: 0 }}>
                      ${overviewMap[detailSymbol].price?.toLocaleString()}
                    </p>
                  </div>
                  <div style={{ background: 'var(--surface)', borderRadius: '8px', padding: '12px' }}>
                    <p style={{ fontSize: '11px', color: 'var(--text-muted)', margin: '0 0 4px' }}>24h涨跌</p>
                    <p style={{ fontSize: '18px', fontWeight: 700, fontFamily: 'monospace', margin: 0, color: (overviewMap[detailSymbol].price_change_percent || 0) >= 0 ? 'var(--success-color)' : 'var(--danger-color)' }}>
                      {overviewMap[detailSymbol].price_change_percent > 0 ? '+' : ''}{overviewMap[detailSymbol].price_change_percent?.toFixed(2)}%
                    </p>
                  </div>
                  <div style={{ background: 'var(--surface)', borderRadius: '8px', padding: '12px' }}>
                    <p style={{ fontSize: '11px', color: 'var(--text-muted)', margin: '0 0 4px' }}>24h成交量</p>
                    <p style={{ fontSize: '18px', fontWeight: 700, fontFamily: 'monospace', margin: 0 }}>
                      {overviewMap[detailSymbol].volume_24h?.toFixed(2) || '--'}
                    </p>
                  </div>
                </div>
              )}

              {/* K-line Chart */}
              <div style={{ marginBottom: '16px' }}>
                <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px' }}>K线图 (1H)</h3>
                {detailLoading ? (
                  <div style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>加载中...</div>
                ) : detailKlines.length > 0 ? (
                  <KlineChart data={detailKlines} height={280} />
                ) : (
                  <div style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>暂无K线数据</div>
                )}
              </div>

              <div style={{ display: 'flex', gap: '8px' }}>
                <button onClick={() => { setDetailSymbol(null); window.location.href = `/trading?symbol=${detailSymbol}`; }} style={{ flex: 1, padding: '10px', borderRadius: '8px', border: 'none', background: 'var(--primary-color)', color: '#fff', fontSize: '14px', fontWeight: 600, cursor: 'pointer' }}>
                  前往交易
                </button>
                <button onClick={() => setDetailSymbol(null)} style={{ flex: 1, padding: '10px', borderRadius: '8px', border: '1px solid var(--border)', background: 'transparent', color: 'var(--text-secondary)', fontSize: '14px', cursor: 'pointer' }}>
                  关闭
                </button>
              </div>
            </div>
          </div>
        )}
      </Layout>
    </>
  );
}
