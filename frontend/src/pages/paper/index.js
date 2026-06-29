import { useState, useEffect, useRef } from 'react';
import Head from 'next/head';
import Layout from '@/components/Layout';
import { paperApi, wsConnect } from '@/services/api';

const POPULAR_SYMBOLS = ['BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'SOLUSDT', 'XRPUSDT', 'DOGEUSDT'];
const KLINE_INTERVALS = ['1m', '5m', '15m', '1h', '4h', '1d'];

export default function PaperTradingPage() {
  const [symbol, setSymbol] = useState('BTCUSDT');
  const [side, setSide] = useState('buy');
  const [orderType, setOrderType] = useState('market');
  const [price, setPrice] = useState('');
  const [amount, setAmount] = useState('');
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState(null);
  const [initialized, setInitialized] = useState(false);
  const [showInitModal, setShowInitModal] = useState(false);

  // Account
  const [account, setAccount] = useState(null);
  const [currentPrice, setCurrentPrice] = useState(null);
  const [priceChange, setPriceChange] = useState(0);
  const [open24h, setOpen24h] = useState(0);

  // Positions & trades
  const [positions, setPositions] = useState([]);
  const [trades, setTrades] = useState([]);

  // Market picker
  const [showMarketPicker, setShowMarketPicker] = useState(false);

  const wsRef = useRef(null);

  // 初始化检查
  useEffect(() => {
    loadAccount();
  }, []);

  const loadAccount = async () => {
    try {
      const res = await paperApi.getAccount();
      setAccount(res);
      setInitialized(true);
    } catch (e) {
      // 账户未初始化，显示弹窗
      setShowInitModal(true);
    }
  };

  // 加载价格
  useEffect(() => {
    loadPrice();
    const interval = setInterval(loadPrice, 5000);
    return () => clearInterval(interval);
  }, [symbol]);

  const loadPrice = async () => {
    try {
      const { tradingApi } = await import('@/services/api');
      const res = await tradingApi.getPrice(symbol);
      if (res.price) {
        setCurrentPrice(res.price);
        setPriceChange(res.change_pct || 0);
        setOpen24h(res.open_24h || 0);
      }
    } catch (e) { console.error('loadPrice:', e); }
  };

  // 加载持仓
  const loadPositions = async () => {
    try {
      const res = await paperApi.getPositions();
      setPositions(res?.positions || []);
    } catch (e) { console.error('loadPositions:', e); }
  };

  // 加载成交记录
  const loadTrades = async () => {
    try {
      const res = await paperApi.getTrades(null, 30);
      setTrades(res?.trades || []);
    } catch (e) { console.error('loadTrades:', e); }
  };

  // 刷新数据
  useEffect(() => {
    if (!initialized) return;
    loadAccount();
    loadPositions();
    loadTrades();

    const accountInterval = setInterval(() => { loadAccount(); loadPositions(); }, 10000);
    const tradesInterval = setInterval(loadTrades, 15000);

    // WebSocket 实时价格
    try {
      const ws = wsConnect((data) => {
        if (data.type === 'price' && data.symbol === symbol) {
          setCurrentPrice(data.price);
          setPriceChange(data.change_pct || 0);
          if (data.open_24h) setOpen24h(data.open_24h);
        }
      });
      if (wsRef.current) wsRef.current.close();
      wsRef.current = ws;
    } catch (e) { console.error('WebSocket 连接失败:', e); }

    return () => {
      clearInterval(accountInterval);
      clearInterval(tradesInterval);
    };
  }, [initialized, symbol]);

  const handleInit = async () => {
    try {
      await paperApi.init(100000);
      setShowInitModal(false);
      setInitialized(true);
      loadAccount();
      loadPositions();
      loadTrades();
    } catch (e) {
      setMessage({ type: 'error', text: `初始化失败: ${e.userMessage || e.message}` });
    }
  };

  const handleReset = async () => {
    if (!confirm('确定要重置模拟账户吗？所有持仓和交易记录将被清空。')) return;
    try {
      await paperApi.reset(100000);
      setPositions([]);
      setTrades([]);
      loadAccount();
      setMessage({ type: 'success', text: '模拟账户已重置' });
    } catch (e) {
      setMessage({ type: 'error', text: `重置失败: ${e.userMessage || e.message}` });
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!amount || parseFloat(amount) <= 0) {
      setMessage({ type: 'error', text: '请输入有效数量' });
      return;
    }
    if (orderType === 'limit' && (!price || parseFloat(price) <= 0)) {
      setMessage({ type: 'error', text: '限价单必须输入价格' });
      return;
    }

    setLoading(true);
    setMessage(null);
    try {
      const order = {
        symbol,
        side,
        type: orderType,
        quantity: parseFloat(amount),
        price: orderType === 'limit' ? parseFloat(price) : undefined,
      };
      const res = await paperApi.createOrder(order);
      setMessage({ type: 'success', text: `模拟订单提交成功! 成交均价: ${res.order?.avg_price?.toFixed(2)} USDT` });
      setAmount('');
      loadAccount();
      loadPositions();
      loadTrades();
    } catch (err) {
      const detail = err.response?.data?.detail || err.userMessage || err.message || '下单失败';
      setMessage({ type: 'error', text: `下单失败: ${detail}` });
    } finally {
      setLoading(false);
    }
  };

  const total = orderType === 'limit' ? (parseFloat(price) || 0) * (parseFloat(amount) || 0) : (currentPrice || 0) * (parseFloat(amount) || 0);

  const totalPnl = account ? (account.total_balance || 0) - (account.initial_capital || 100000) : 0;

  return (
    <>
      <Head><title>模拟交易 - 道量化</title></Head>
      <Layout>
        <div style={{ maxWidth: '1400px', margin: '0 auto' }}>

          {/* 初始化弹窗 */}
          {showInitModal && (
            <div style={{ position: 'fixed', top: 0, left: 0, right: 0, bottom: 0, background: 'rgba(0,0,0,0.6)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 100 }}>
              <div style={{ background: 'var(--card-bg)', borderRadius: '16px', border: '1px solid var(--border)', padding: '32px', maxWidth: '400px', width: '90%', textAlign: 'center' }}>
                <div style={{ fontSize: '48px', marginBottom: '16px' }}>🎯</div>
                <h2 style={{ fontSize: '20px', fontWeight: 700, marginBottom: '8px' }}>初始化模拟账户</h2>
                <p style={{ color: 'var(--text-secondary)', marginBottom: '24px', fontSize: '14px' }}>
                  使用 100,000 USDT 虚拟资金开始模拟交易
                </p>
                <button onClick={handleInit} style={{ padding: '12px 32px', borderRadius: '8px', border: 'none', background: 'var(--primary-color)', color: '#fff', fontSize: '16px', fontWeight: 600, cursor: 'pointer' }}>
                  开始模拟
                </button>
              </div>
            </div>
          )}

          {/* Message */}
          {message && (
            <div style={{
              padding: '12px 16px', borderRadius: '8px', marginBottom: '16px',
              background: message.type === 'success' ? 'rgba(34,197,94,0.1)' : 'rgba(239,68,68,0.1)',
              color: message.type === 'success' ? 'var(--success-color)' : 'var(--danger-color)',
              border: `1px solid ${message.type === 'success' ? 'rgba(34,197,94,0.3)' : 'rgba(239,68,68,0.3)'}`,
              display: 'flex', justifyContent: 'space-between', alignItems: 'center',
            }}>
              <span>{message.text}</span>
              <span onClick={() => setMessage(null)} style={{ cursor: 'pointer', fontSize: '16px' }}>×</span>
            </div>
          )}

          {/* Header */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px', flexWrap: 'wrap', gap: '12px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
              <h1 style={{ fontSize: '18px', fontWeight: 700, margin: 0 }}>🎯 模拟交易</h1>
              <button onClick={handleReset} style={{ padding: '6px 12px', borderRadius: '6px', border: '1px solid var(--border)', background: 'transparent', color: 'var(--text-secondary)', fontSize: '12px', cursor: 'pointer' }}>重置账户</button>
            </div>
          </div>

          {/* Account Cards */}
          {account && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '12px', marginBottom: '20px' }}>
              <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '16px' }}>
                <p style={{ fontSize: '12px', color: 'var(--text-secondary)', margin: '0 0 4px' }}>初始资金</p>
                <p style={{ fontSize: '18px', fontWeight: 700, fontFamily: 'monospace', margin: 0 }}>${account.initial_capital?.toLocaleString()}</p>
              </div>
              <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '16px' }}>
                <p style={{ fontSize: '12px', color: 'var(--text-secondary)', margin: '0 0 4px' }}>总资产</p>
                <p style={{ fontSize: '18px', fontWeight: 700, fontFamily: 'monospace', margin: 0, color: 'var(--primary-color)' }}>${account.total_balance?.toLocaleString()}</p>
              </div>
              <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '16px' }}>
                <p style={{ fontSize: '12px', color: 'var(--text-secondary)', margin: '0 0 4px' }}>可用现金</p>
                <p style={{ fontSize: '18px', fontWeight: 700, fontFamily: 'monospace', margin: 0 }}>${account.available_balance?.toLocaleString()}</p>
              </div>
              <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '16px' }}>
                <p style={{ fontSize: '12px', color: 'var(--text-secondary)', margin: '0 0 4px' }}>持仓盈亏</p>
                <p style={{ fontSize: '18px', fontWeight: 700, fontFamily: 'monospace', margin: 0, color: totalPnl >= 0 ? 'var(--success-color)' : 'var(--danger-color)' }}>
                  {totalPnl >= 0 ? '+' : ''}{totalPnl?.toFixed(2)}
                </p>
              </div>
            </div>
          )}

          {/* Main Grid */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 300px', gap: '16px' }}>

            {/* Positions & Trades */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>

              {/* Positions */}
              <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '16px' }}>
                <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px' }}>模拟持仓</h3>
                {positions.length === 0 ? (
                  <p style={{ color: 'var(--text-muted)', textAlign: 'center', padding: '1rem' }}>暂无持仓</p>
                ) : (
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
                    <thead>
                      <tr style={{ borderBottom: '1px solid var(--border)' }}>
                        {['币种', '数量', '成本价', '当前价', '盈亏', '盈亏%'].map(h => <th key={h} style={{ textAlign: 'left', padding: '8px', fontSize: '11px', color: 'var(--text-muted)' }}>{h}</th>)}
                      </tr>
                    </thead>
                    <tbody>
                      {positions.map((p, i) => (
                        <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                          <td style={{ padding: '8px', fontWeight: 600 }}>{p.symbol}</td>
                          <td style={{ padding: '8px', fontFamily: 'monospace' }}>{p.quantity?.toFixed(4)}</td>
                          <td style={{ padding: '8px', fontFamily: 'monospace' }}>${p.avg_price?.toFixed(2)}</td>
                          <td style={{ padding: '8px', fontFamily: 'monospace' }}>${p.current_price?.toFixed(2)}</td>
                          <td style={{ padding: '8px', fontFamily: 'monospace', color: (p.pnl || 0) >= 0 ? 'var(--success-color)' : 'var(--danger-color)' }}>
                            ${(p.pnl || 0)?.toFixed(2)}
                          </td>
                          <td style={{ padding: '8px', fontFamily: 'monospace', color: (p.pnl_percent || 0) >= 0 ? 'var(--success-color)' : 'var(--danger-color)' }}>
                            {p.pnl_percent >= 0 ? '+' : ''}{p.pnl_percent?.toFixed(2)}%
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>

              {/* Trade Records */}
              <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '16px' }}>
                <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px' }}>成交记录</h3>
                {trades.length === 0 ? (
                  <p style={{ color: 'var(--text-muted)', textAlign: 'center', padding: '1rem' }}>暂无成交记录</p>
                ) : (
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
                    <thead>
                      <tr style={{ borderBottom: '1px solid var(--border)' }}>
                        {['时间', '交易对', '方向', '价格', '数量', '盈亏'].map(h => <th key={h} style={{ textAlign: 'left', padding: '8px', fontSize: '11px', color: 'var(--text-muted)' }}>{h}</th>)}
                      </tr>
                    </thead>
                    <tbody>
                      {trades.slice(0, 20).map((t, i) => (
                        <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                          <td style={{ padding: '8px', fontSize: '11px', color: 'var(--text-muted)' }}>{t.timestamp ? new Date(t.timestamp).toLocaleString('zh-CN') : '--'}</td>
                          <td style={{ padding: '8px', fontWeight: 600 }}>{t.symbol}</td>
                          <td style={{ padding: '8px', color: t.side === 'buy' ? 'var(--success-color)' : 'var(--danger-color)' }}>{t.side === 'buy' ? '买入' : '卖出'}</td>
                          <td style={{ padding: '8px', fontFamily: 'monospace' }}>${t.price?.toFixed(2)}</td>
                          <td style={{ padding: '8px', fontFamily: 'monospace' }}>{t.quantity?.toFixed(4)}</td>
                          <td style={{ padding: '8px', fontFamily: 'monospace', color: (t.pnl || 0) >= 0 ? 'var(--success-color)' : 'var(--danger-color)' }}>
                            {t.pnl != null ? `$${t.pnl.toFixed(2)}` : '--'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            </div>

            {/* Order Form */}
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '16px' }}>
              <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px' }}>模拟下单</h3>
              <div style={{ display: 'flex', gap: '8px', marginBottom: '12px' }}>
                {['buy', 'sell'].map(s => (
                  <button key={s} onClick={() => setSide(s)} style={{ flex: 1, padding: '8px', borderRadius: '6px', border: `1px solid ${side === s ? (s === 'buy' ? 'var(--success-color)' : 'var(--danger-color)') : 'var(--border)'}`, background: side === s ? (s === 'buy' ? 'rgba(34,197,94,0.15)' : 'rgba(239,68,68,0.15)') : 'transparent', color: side === s ? (s === 'buy' ? 'var(--success-color)' : 'var(--danger-color)') : 'var(--text-secondary)', fontSize: '14px', fontWeight: 600, cursor: 'pointer' }}>
                    {s === 'buy' ? '买入' : '卖出'}
                  </button>
                ))}
              </div>

              {/* Market Picker */}
              <div style={{ position: 'relative', marginBottom: '12px' }}>
                <button onClick={() => setShowMarketPicker(!showMarketPicker)} style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', fontWeight: 600, cursor: 'pointer', textAlign: 'left' }}>
                  {symbol} <span style={{ fontSize: '10px', float: 'right' }}>▼</span>
                </button>
                {showMarketPicker && (
                  <div style={{ position: 'absolute', top: '100%', left: 0, marginTop: '4px', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px', width: '100%', zIndex: 50 }}>
                    {POPULAR_SYMBOLS.map(s => (
                      <div key={s} onClick={() => { setSymbol(s); setShowMarketPicker(false); }} style={{ padding: '8px 12px', cursor: 'pointer', fontSize: '13px', borderBottom: '1px solid var(--border)' }}
                        onMouseEnter={e => e.currentTarget.style.background = 'rgba(59,130,246,0.1)'}
                        onMouseLeave={e => e.currentTarget.style.background = 'transparent'}
                      >
                        <span style={{ fontWeight: s === symbol ? 600 : 400, color: s === symbol ? 'var(--primary-color)' : 'var(--text-primary)' }}>{s}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Price Display */}
              {currentPrice && (
                <div style={{ textAlign: 'center', padding: '8px', background: 'var(--surface)', borderRadius: '8px', marginBottom: '12px' }}>
                  <span style={{ fontSize: '20px', fontWeight: 700, fontFamily: 'monospace' }}>${currentPrice.toLocaleString()}</span>
                  <span style={{ marginLeft: '8px', fontSize: '13px', color: priceChange >= 0 ? 'var(--success-color)' : 'var(--danger-color)' }}>
                    {priceChange > 0 ? '+' : ''}{priceChange?.toFixed(2)}%
                  </span>
                </div>
              )}

              <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                <div style={{ display: 'flex', gap: '6px' }}>
                  {['market', 'limit'].map(t => (
                    <button key={t} type="button" onClick={() => setOrderType(t)} style={{ flex: 1, padding: '6px', borderRadius: '6px', border: '1px solid var(--border)', background: orderType === t ? 'rgba(59,130,246,0.15)' : 'transparent', color: orderType === t ? 'var(--primary-color)' : 'var(--text-secondary)', fontSize: '13px', cursor: 'pointer' }}>
                      {t === 'market' ? '市价' : '限价'}
                    </button>
                  ))}
                </div>

                {orderType === 'limit' && (
                  <div>
                    <label style={{ fontSize: '12px', color: 'var(--text-muted)', marginBottom: '4px', display: 'block' }}>价格 (USDT)</label>
                    <input type="number" step="0.01" value={price} onChange={e => setPrice(e.target.value)} placeholder="输入价格" style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', outline: 'none', boxSizing: 'border-box' }} />
                  </div>
                )}

                <div>
                  <label style={{ fontSize: '12px', color: 'var(--text-muted)', marginBottom: '4px', display: 'block' }}>数量</label>
                  <input type="number" step="0.001" value={amount} onChange={e => setAmount(e.target.value)} placeholder="输入数量" style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', outline: 'none', boxSizing: 'border-box' }} />
                </div>

                {/* Quick percentage buttons */}
                <div style={{ display: 'flex', gap: '6px' }}>
                  {['25', '50', '75', '100'].map(pct => (
                    <button key={pct} type="button" onClick={() => {
                      if (account?.available_balance && currentPrice) {
                        const maxQty = account.available_balance / currentPrice;
                        setAmount(((parseFloat(pct) / 100) * maxQty).toFixed(6));
                      }
                    }} style={{ flex: 1, padding: '6px', borderRadius: '4px', border: '1px solid var(--border)', background: 'transparent', color: 'var(--text-secondary)', fontSize: '12px', cursor: 'pointer' }}>{pct}%</button>
                  ))}
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between', padding: '10px', background: 'var(--surface)', borderRadius: '8px' }}>
                  <span style={{ fontSize: '13px', color: 'var(--text-muted)' }}>总计</span>
                  <span style={{ fontSize: '14px', fontWeight: 600, fontFamily: 'monospace' }}>≈ {total.toFixed(2)} USDT</span>
                </div>

                <button type="submit" disabled={loading || !amount} style={{ padding: '12px', borderRadius: '8px', border: 'none', background: loading || !amount ? 'var(--text-muted)' : side === 'buy' ? 'var(--success-color)' : 'var(--danger-color)', color: '#fff', fontSize: '15px', fontWeight: 600, cursor: loading || !amount ? 'not-allowed' : 'pointer', opacity: loading || !amount ? 0.6 : 1 }}>
                  {loading ? '提交中...' : `${side === 'buy' ? '买入' : '卖出'} ${symbol}`}
                </button>
              </form>
            </div>
          </div>
        </div>
      </Layout>
    </>
  );
}
