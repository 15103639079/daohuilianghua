import { useState, useEffect, useCallback } from 'react';
import Layout from '@/components/Layout';
import { tradingApi } from '@/services/api';

export default function TradingPage() {
  const [symbol, setSymbol] = useState('BTCUSDT');
  const [side, setSide] = useState('buy');
  const [orderType, setOrderType] = useState('market');
  const [price, setPrice] = useState('');
  const [amount, setAmount] = useState('');
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState(null);

  // Real-time data
  const [currentPrice, setCurrentPrice] = useState(null);
  const [priceChange, setPriceChange] = useState(0);
  const [high24h, setHigh24h] = useState(0);
  const [low24h, setLow24h] = useState(0);
  const [volume24h, setVolume24h] = useState(0);
  const [orderBook, setOrderBook] = useState({ bids: [], asks: [] });
  const [klines, setKlines] = useState([]);

  // Open orders & trades
  const [openOrders, setOpenOrders] = useState([]);
  const [recentTrades, setRecentTrades] = useState([]);
  const [markets, setMarkets] = useState([]);
  const [showMarketPicker, setShowMarketPicker] = useState(false);

  // Load initial data
  useEffect(() => {
    loadMarkets();
    loadPrice();
    loadOrderBook();
    loadKlines();
    loadOpenOrders();
    loadRecentTrades();

    const priceInterval = setInterval(loadPrice, 5000);
    const orderBookInterval = setInterval(loadOrderBook, 3000);
    return () => {
      clearInterval(priceInterval);
      clearInterval(orderBookInterval);
    };
  }, [symbol]);

  const loadMarkets = async () => {
    try {
      const res = await tradingApi.getMarkets();
      setMarkets(res?.markets || []);
    } catch (e) { console.error('loadMarkets:', e); }
  };

  const loadPrice = async () => {
    try {
      const res = await tradingApi.getPrice(symbol);
      if (res.price) {
        setCurrentPrice(res.price);
        setPriceChange(res.change_pct || 0);
        setHigh24h(res.high_24h || 0);
        setLow24h(res.low_24h || 0);
        setVolume24h(res.volume_24h || 0);
        if (orderType === 'market' && !price) setPrice(res.price.toFixed(2));
      }
    } catch (e) { console.error('loadPrice:', e); }
  };

  const loadOrderBook = async () => {
    try {
      const res = await tradingApi.getOrderBook(symbol, 15);
      setOrderBook({ bids: res.bids || [], asks: (res.asks || []).reverse() });
    } catch (e) { console.error('loadOrderBook:', e); }
  };

  const loadKlines = async () => {
    try {
      const res = await tradingApi.getKlines(symbol, '1h', 50);
      setKlines(res?.data || []);
    } catch (e) { console.error('loadKlines:', e); }
  };

  const loadOpenOrders = async () => {
    try {
      const res = await tradingApi.getOpenOrders(symbol);
      setOpenOrders(res?.orders || []);
    } catch (e) { console.error('loadOpenOrders:', e); }
  };

  const loadRecentTrades = async () => {
    try {
      const res = await tradingApi.getTrades(symbol, 10);
      setRecentTrades(res?.trades || []);
    } catch (e) { console.error('loadRecentTrades:', e); }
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
      const res = await tradingApi.createOrder(order);
      setMessage({ type: 'success', text: `订单提交成功! ID: ${res.order?.order_id || 'N/A'}` });
      setAmount('');
      loadOpenOrders();
      loadRecentTrades();
    } catch (err) {
      const detail = err.response?.data?.detail || err.message || '下单失败';
      setMessage({ type: 'error', text: `下单失败: ${detail}` });
    } finally {
      setLoading(false);
    }
  };

  const handleCancelOrder = async (orderId) => {
    try {
      await tradingApi.cancelOrder(orderId, symbol);
      setMessage({ type: 'success', text: '撤单成功' });
      loadOpenOrders();
    } catch (err) {
      setMessage({ type: 'error', text: `撤单失败: ${err.response?.data?.detail || err.message}` });
    }
  };

  const total = orderType === 'limit' ? (parseFloat(price) || 0) * (parseFloat(amount) || 0) : (currentPrice || 0) * (parseFloat(amount) || 0);

  const filteredMarkets = markets.slice(0, 30).map(m => m.symbol);

  return (
    <Layout>
      <div style={{ maxWidth: '1400px', margin: '0 auto' }}>

        {/* Message */}
        {message && (
          <div style={{ padding: '12px 16px', borderRadius: '8px', marginBottom: '16px', background: message.type === 'success' ? 'rgba(34,197,94,0.1)' : 'rgba(239,68,68,0.1)', color: message.type === 'success' ? 'var(--success-color)' : 'var(--danger-color)', border: `1px solid ${message.type === 'success' ? 'rgba(34,197,94,0.3)' : 'rgba(239,68,68,0.3)'}` }}>
            {message.text}
          </div>
        )}

        {/* Header */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px', flexWrap: 'wrap', gap: '12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <div style={{ position: 'relative' }}>
              <button onClick={() => setShowMarketPicker(!showMarketPicker)} style={{ padding: '8px 16px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '16px', fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '8px' }}>
                {symbol} <span style={{ fontSize: '10px' }}>▼</span>
              </button>
              {showMarketPicker && (
                <div style={{ position: 'absolute', top: '100%', left: 0, marginTop: '4px', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px', maxHeight: '300px', overflowY: 'auto', width: '200px', zIndex: 50 }}>
                  {filteredMarkets.map(m => (
                    <div key={m} onClick={() => { setSymbol(m); setShowMarketPicker(false); }} style={{ padding: '8px 12px', cursor: 'pointer', fontSize: '13px', borderBottom: '1px solid var(--border)' }}
                      onMouseEnter={e => e.target.style.background = 'rgba(59,130,246,0.1)'}
                      onMouseLeave={e => e.target.style.background = 'transparent'}
                    >{m}</div>
                  ))}
                </div>
              )}
            </div>
            {currentPrice && (
              <div>
                <span style={{ fontSize: '24px', fontWeight: 700, fontFamily: 'monospace' }}>${currentPrice.toLocaleString()}</span>
                <span style={{ marginLeft: '8px', fontSize: '14px', color: priceChange >= 0 ? 'var(--success-color)' : 'var(--danger-color)', fontFamily: 'monospace' }}>
                  {priceChange > 0 ? '+' : ''}{priceChange?.toFixed(2)}%
                </span>
              </div>
            )}
          </div>
          <div style={{ display: 'flex', gap: '20px', fontSize: '13px', color: 'var(--text-secondary)' }}>
            <span>24h高: <b style={{ color: 'var(--success-color)' }}>{high24h?.toLocaleString()}</b></span>
            <span>24h低: <b style={{ color: 'var(--danger-color)' }}>{low24h?.toLocaleString()}</b></span>
            <span>24h量: <b>{volume24h?.toFixed(2)}</b></span>
          </div>
        </div>

        {/* Main Grid */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 300px 280px', gap: '16px' }}>

          {/* K-line placeholder / chart area */}
          <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px', minHeight: '350px' }}>
            <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px' }}>K线图 (1H)</h3>
            {klines.length === 0 ? (
              <div style={{ textAlign: 'center', padding: '4rem', color: 'var(--text-muted)' }}>加载中...</div>
            ) : (
              <div style={{ display: 'flex', alignItems: 'flex-end', gap: '2px', height: '280px', padding: '0 10px' }}>
                {klines.slice(-40).map((k, i) => {
                  const range = Math.max(...klines.slice(-40).map(x => x.high)) - Math.min(...klines.slice(-40).map(x => x.low));
                  const height = range > 0 ? ((k.close - k.open) / range) * 200 + 10 : 10;
                  const isGreen = k.close >= k.open;
                  return (
                    <div key={i} style={{ width: '100%', maxWidth: '12px', height: `${Math.abs(height)}px`, background: isGreen ? 'var(--success-color)' : 'var(--danger-color)', borderRadius: '2px', opacity: 0.8, cursor: 'pointer' }} title={`O: ${k.open} H: ${k.high} L: ${k.low} C: ${k.close}`} />
                  );
                })}
              </div>
            )}
          </div>

          {/* Order Book */}
          <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '16px' }}>
            <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px' }}>订单簿</h3>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px', color: 'var(--text-muted)', marginBottom: '4px', padding: '0 4px' }}>
              <span>价格</span><span>数量</span>
            </div>
            <div style={{ maxHeight: '140px', overflow: 'hidden', marginBottom: '8px' }}>
              {orderBook.asks.slice(-10).map((a, i) => (
                <div key={`ask-${i}`} style={{ display: 'flex', justifyContent: 'space-between', padding: '3px 4px', fontSize: '12px', fontFamily: 'monospace' }}>
                  <span style={{ color: 'var(--danger-color)' }}>{a.price?.toFixed(2)}</span>
                  <span style={{ color: 'var(--text-secondary)' }}>{a.amount?.toFixed(4)}</span>
                </div>
              ))}
            </div>
            {currentPrice && (
              <div style={{ textAlign: 'center', padding: '8px', fontSize: '18px', fontWeight: 700, fontFamily: 'monospace', color: priceChange >= 0 ? 'var(--success-color)' : 'var(--danger-color)', borderTop: '1px solid var(--border)', borderBottom: '1px solid var(--border)', margin: '4px 0' }}>
                ${currentPrice.toLocaleString()}
              </div>
            )}
            <div style={{ maxHeight: '140px', overflow: 'hidden' }}>
              {orderBook.bids.slice(0, 10).map((b, i) => (
                <div key={`bid-${i}`} style={{ display: 'flex', justifyContent: 'space-between', padding: '3px 4px', fontSize: '12px', fontFamily: 'monospace' }}>
                  <span style={{ color: 'var(--success-color)' }}>{b.price?.toFixed(2)}</span>
                  <span style={{ color: 'var(--text-secondary)' }}>{b.amount?.toFixed(4)}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Order Form */}
          <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '16px' }}>
            <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px' }}>下单</h3>
            {/* Buy/Sell toggle */}
            <div style={{ display: 'flex', gap: '8px', marginBottom: '12px' }}>
              {['buy', 'sell'].map(s => (
                <button key={s} onClick={() => setSide(s)} style={{ flex: 1, padding: '8px', borderRadius: '6px', border: `1px solid ${side === s ? (s === 'buy' ? 'var(--success-color)' : 'var(--danger-color)') : 'var(--border)'}`, background: side === s ? (s === 'buy' ? 'rgba(34,197,94,0.15)' : 'rgba(239,68,68,0.15)') : 'transparent', color: side === s ? (s === 'buy' ? 'var(--success-color)' : 'var(--danger-color)') : 'var(--text-secondary)', fontSize: '14px', fontWeight: 600, cursor: 'pointer' }}>
                  {s === 'buy' ? '买入' : '卖出'}
                </button>
              ))}
            </div>

            <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {/* Order Type */}
              <div style={{ display: 'flex', gap: '6px' }}>
                {['market', 'limit'].map(t => (
                  <button key={t} type="button" onClick={() => setOrderType(t)} style={{ flex: 1, padding: '6px', borderRadius: '6px', border: '1px solid var(--border)', background: orderType === t ? 'rgba(59,130,246,0.15)' : 'transparent', color: orderType === t ? 'var(--primary-color)' : 'var(--text-secondary)', fontSize: '13px', cursor: 'pointer' }}>
                    {t === 'market' ? '市价' : '限价'}
                  </button>
                ))}
              </div>

              {/* Price (limit only) */}
              {orderType === 'limit' && (
                <div>
                  <label style={{ fontSize: '12px', color: 'var(--text-muted)', marginBottom: '4px', display: 'block' }}>价格 (USDT)</label>
                  <input type="number" step="0.01" value={price} onChange={e => setPrice(e.target.value)} placeholder="输入价格" style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', outline: 'none', boxSizing: 'border-box' }} />
                </div>
              )}

              {/* Amount */}
              <div>
                <label style={{ fontSize: '12px', color: 'var(--text-muted)', marginBottom: '4px', display: 'block' }}>数量</label>
                <input type="number" step="0.001" value={amount} onChange={e => setAmount(e.target.value)} placeholder="输入数量" style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', outline: 'none', boxSizing: 'border-box' }} />
              </div>

              {/* Quick % */}
              <div style={{ display: 'flex', gap: '6px' }}>
                {['25', '50', '75', '100'].map(pct => (
                  <button key={pct} type="button" onClick={() => setAmount(((parseFloat(pct) / 100) * 0.01).toString())} style={{ flex: 1, padding: '6px', borderRadius: '4px', border: '1px solid var(--border)', background: 'transparent', color: 'var(--text-secondary)', fontSize: '12px', cursor: 'pointer' }}>{pct}%</button>
                ))}
              </div>

              {/* Total */}
              <div style={{ display: 'flex', justifyContent: 'space-between', padding: '10px', background: 'var(--surface)', borderRadius: '8px' }}>
                <span style={{ fontSize: '13px', color: 'var(--text-muted)' }}>总计</span>
                <span style={{ fontSize: '14px', fontWeight: 600, fontFamily: 'monospace' }}>≈ {total.toFixed(2)} USDT</span>
              </div>

              {/* Submit */}
              <button type="submit" disabled={loading || !amount} style={{ padding: '12px', borderRadius: '8px', border: 'none', background: loading || !amount ? 'var(--text-muted)' : side === 'buy' ? 'var(--success-color)' : 'var(--danger-color)', color: '#fff', fontSize: '15px', fontWeight: 600, cursor: loading || !amount ? 'not-allowed' : 'pointer', opacity: loading || !amount ? 0.6 : 1 }}>
                {loading ? '提交中...' : `${side === 'buy' ? '买入' : '卖出'} ${symbol}`}
              </button>
            </form>
          </div>
        </div>

        {/* Open Orders & Recent Trades */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px', marginTop: '16px' }}>
          {/* Open Orders */}
          <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '16px' }}>
            <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px' }}>当前挂单 ({openOrders.length})</h3>
            {openOrders.length === 0 ? (
              <p style={{ color: 'var(--text-muted)', textAlign: 'center', padding: '1rem' }}>无挂单</p>
            ) : (
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)' }}>
                    {['价格', '数量', '状态', '操作'].map(h => <th key={h} style={{ textAlign: 'left', padding: '6px 8px', fontSize: '11px', color: 'var(--text-muted)' }}>{h}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {openOrders.map(o => (
                    <tr key={o.order_id} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '8px', fontFamily: 'monospace' }}>${o.price?.toFixed(2)}</td>
                      <td style={{ padding: '8px', fontFamily: 'monospace' }}>{o.quantity}</td>
                      <td style={{ padding: '8px', fontSize: '12px' }}>{o.status}</td>
                      <td style={{ padding: '8px' }}>
                        <button onClick={() => handleCancelOrder(o.order_id)} style={{ padding: '4px 8px', borderRadius: '4px', border: '1px solid var(--danger-color)', background: 'transparent', color: 'var(--danger-color)', fontSize: '12px', cursor: 'pointer' }}>撤单</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          {/* Recent Trades */}
          <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '16px' }}>
            <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px' }}>最近成交 ({recentTrades.length})</h3>
            {recentTrades.length === 0 ? (
              <p style={{ color: 'var(--text-muted)', textAlign: 'center', padding: '1rem' }}>无成交记录</p>
            ) : (
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)' }}>
                    {['时间', '方向', '价格', '数量'].map(h => <th key={h} style={{ textAlign: 'left', padding: '6px 8px', fontSize: '11px', color: 'var(--text-muted)' }}>{h}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {recentTrades.slice(0, 10).map(t => (
                    <tr key={t.trade_id} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '8px', fontSize: '11px', color: 'var(--text-muted)' }}>{t.timestamp ? new Date(t.timestamp).toLocaleTimeString('zh-CN') : '--'}</td>
                      <td style={{ padding: '8px', color: t.side === 'buy' ? 'var(--success-color)' : 'var(--danger-color)' }}>{t.side === 'buy' ? '买入' : '卖出'}</td>
                      <td style={{ padding: '8px', fontFamily: 'monospace' }}>${t.price?.toFixed(2)}</td>
                      <td style={{ padding: '8px', fontFamily: 'monospace' }}>{t.quantity}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      </div>
    </Layout>
  );
}
