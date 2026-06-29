import { useState, useEffect, useRef, useCallback } from 'react';
import Head from 'next/head';
import { useRouter } from 'next/router';
import Layout from '@/components/Layout';
import { tradingApi, wsConnect } from '@/services/api';
import KlineChart from '@/components/KlineChart';

const POPULAR_SYMBOLS = ['BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'SOLUSDT', 'XRPUSDT', 'DOGEUSDT', 'ADAUSDT', 'AVAXUSDT'];
const KLINE_INTERVALS = ['1m', '5m', '15m', '1h', '4h', '1d'];

export default function TradingPage() {
  const router = useRouter();
  const { symbol: querySymbol } = router.query;

  const [symbol, setSymbol] = useState(querySymbol || 'BTCUSDT');
  const [side, setSide] = useState('buy');
  const [orderType, setOrderType] = useState('market');
  const [price, setPrice] = useState('');
  const [amount, setAmount] = useState('');
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState(null);

  // Real-time data
  const [currentPrice, setCurrentPrice] = useState(null);
  const [priceChange, setPriceChange] = useState(0);
  const [open24h, setOpen24h] = useState(0);
  const [high24h, setHigh24h] = useState(0);
  const [low24h, setLow24h] = useState(0);
  const [volume24h, setVolume24h] = useState(0);
  const [orderBook, setOrderBook] = useState({ bids: [], asks: [] });
  const [klines, setKlines] = useState([]);
  const [klineInterval, setKlineInterval] = useState('1h');
  const [recentTrades, setRecentTrades] = useState([]);
  const [marketTrades, setMarketTrades] = useState([]);

  // Open orders & trades & positions
  const [openOrders, setOpenOrders] = useState([]);
  const [positions, setPositions] = useState([]);
  const [balance, setBalance] = useState(null);
  const [markets, setMarkets] = useState([]);
  const [showMarketPicker, setShowMarketPicker] = useState(false);
  const [marketSearch, setMarketSearch] = useState('');
  const [activeTab, setActiveTab] = useState('orders'); // orders, trades, positions

  const wsRef = useRef(null);
  const klineWsRef = useRef(null);
  const pickerRef = useRef(null);
  // Ref 用于在异步函数中获取最新 symbol，避免闭包陷阱
  const symbolRef = useRef(symbol);
  const klineIntervalRef = useRef(klineInterval);

  // 同步 ref
  useEffect(() => { symbolRef.current = symbol; }, [symbol]);
  useEffect(() => { klineIntervalRef.current = klineInterval; }, [klineInterval]);

  // 从 URL query 更新 symbol
  useEffect(() => {
    if (querySymbol && querySymbol !== symbol) {
      setSymbol(querySymbol);
    }
  }, [querySymbol]);

  // Load initial data
  useEffect(() => {
    loadMarkets();
    return () => {
      if (wsRef.current) wsRef.current.close();
    };
  }, []);

  // Symbol 变化时清理旧数据 + 重新加载
  useEffect(() => {
    // 切换币种时立即清空旧数据，防止旧数据残留
    setKlines([]);
    setOrderBook({ bids: [], asks: [] });
    setMarketTrades([]);
    setCurrentPrice(null);
    setOpen24h(0);
    setHigh24h(0);
    setLow24h(0);
    setVolume24h(0);

    const currentSymbol = symbolRef.current;

    // 异步加载函数 — 通过 ref 检查是否过期
    const doLoadPrice = async () => {
      try {
        const res = await tradingApi.getPrice(currentSymbol);
        if (symbolRef.current !== currentSymbol) return;
        if (res.price) {
          setCurrentPrice(res.price);
          setPriceChange(res.change_pct || 0);
          setOpen24h(res.open_24h || 0);
          setHigh24h(res.high_24h || 0);
          setLow24h(res.low_24h || 0);
          setVolume24h(res.volume_24h || 0);
        }
      } catch (e) { console.error('loadPrice:', e); }
    };

    const doLoadOrderBook = async () => {
      try {
        const res = await tradingApi.getOrderBook(currentSymbol, 20);
        if (symbolRef.current !== currentSymbol) return;
        setOrderBook({ bids: res.bids || [], asks: (res.asks || []).reverse() });
      } catch (e) { console.error('loadOrderBook:', e); }
    };

    const doLoadKlines = async () => {
      const iv = klineIntervalRef.current;
      try {
        const res = await tradingApi.getKlines(currentSymbol, iv, 60);
        if (symbolRef.current !== currentSymbol || klineIntervalRef.current !== iv) return;
        setKlines(res?.data || []);
      } catch (e) { console.error('loadKlines:', e); }
    };

    const doLoadOpenOrders = async () => {
      try {
        const res = await tradingApi.getOpenOrders(currentSymbol);
        if (symbolRef.current !== currentSymbol) return;
        setOpenOrders(res?.orders || []);
      } catch (e) { console.error('loadOpenOrders:', e); }
    };

    const doLoadRecentMarketTrades = async () => {
      try {
        const res = await tradingApi.getRecentTrades(currentSymbol, 30);
        if (symbolRef.current !== currentSymbol) return;
        setMarketTrades((res?.trades || []).slice(0, 30));
      } catch (e) { console.error('loadRecentMarketTrades:', e); }
    };

    const doLoadPositions = async () => {
      try {
        const res = await tradingApi.getLocalPositions();
        if (symbolRef.current !== currentSymbol) return;
        setPositions(res?.positions || []);
      } catch (e) { console.error('loadPositions:', e); }
    };

    const doLoadBalance = async () => {
      try {
        const { accountApi } = await import('@/services/api');
        const res = await accountApi.getBalance();
        if (symbolRef.current !== currentSymbol) return;
        setBalance(res);
      } catch (e) { console.error('loadBalance:', e); }
    };

    doLoadPrice();
    doLoadOrderBook();
    doLoadKlines();
    doLoadOpenOrders();
    doLoadRecentMarketTrades();
    doLoadPositions();
    doLoadBalance();

    const priceInterval = setInterval(doLoadPrice, 5000);
    const orderBookInterval = setInterval(doLoadOrderBook, 3000);
    const orderInterval = setInterval(doLoadOpenOrders, 10000);
    const marketTradesInterval = setInterval(doLoadRecentMarketTrades, 5000);

    // WebSocket 实时价格
    try {
      const ws = wsConnect((data) => {
        if (data.type === 'price' && data.symbol === symbolRef.current) {
          setCurrentPrice(data.price);
          setPriceChange(data.change_pct || 0);
          if (data.open_24h) setOpen24h(data.open_24h);
          if (data.high_24h) setHigh24h(data.high_24h);
          if (data.low_24h) setLow24h(data.low_24h);
          if (data.volume_24h) setVolume24h(data.volume_24h);
        }
        if (data.type === 'orderbook' && data.symbol === symbolRef.current) {
          setOrderBook({ bids: data.bids || [], asks: (data.asks || []).reverse() });
        }
        if (data.type === 'trade' && data.symbol === symbolRef.current) {
          setMarketTrades(prev => {
            const updated = [{
              time: data.timestamp,
              side: data.side,
              price: data.price,
              quantity: data.quantity,
            }, ...prev];
            return updated.slice(0, 30);
          });
        }
      });
      if (wsRef.current) wsRef.current.close();
      wsRef.current = ws;
    } catch (e) { console.error('WebSocket 连接失败:', e); }

    return () => {
      clearInterval(priceInterval);
      clearInterval(orderBookInterval);
      clearInterval(orderInterval);
      clearInterval(marketTradesInterval);
    };
  }, [symbol]);

  // K-line WebSocket 实时订阅 (独立 effect)
  useEffect(() => {
    const currentSymbol = symbolRef.current;
    const currentInterval = klineIntervalRef.current;

    // 清空旧 K 线
    setKlines([]);

    // HTTP 加载 K 线
    (async () => {
      try {
        const res = await tradingApi.getKlines(currentSymbol, currentInterval, 60);
        if (symbolRef.current !== currentSymbol || klineIntervalRef.current !== currentInterval) return;
        setKlines(res?.data || []);
      } catch (e) { console.error('loadKlines:', e); }
    })();

    // WebSocket 连接
    let wsCancelled = false;
    let reconnectTimer = null;

    const connect = () => {
      try {
        if (klineWsRef.current) {
          klineWsRef.current.close();
          klineWsRef.current = null;
        }

        const ws = new WebSocket(`${process.env.NEXT_PUBLIC_WS_URL || 'ws://127.0.0.1:8001'}/ws/market`);
        klineWsRef.current = ws;

        ws.onopen = () => {
          if (wsCancelled) return;
          ws.send(JSON.stringify({ op: 'subscribe_kline', symbol: currentSymbol, interval: currentInterval }));
        };

        ws.onmessage = (event) => {
          if (wsCancelled) return;
          try {
            const msg = JSON.parse(event.data);
            if (msg.type === 'kline_history') {
              if (symbolRef.current !== currentSymbol) return;
              setKlines(msg.data);
            } else if (msg.type === 'kline') {
              if (msg.symbol !== currentSymbol || msg.interval !== currentInterval) return;
              if (symbolRef.current !== currentSymbol) return;
              setKlines(prev => {
                if (prev.length === 0) return [msg.data];
                const updated = [...prev];
                const last = updated[updated.length - 1];
                if (last.time === msg.data.time) {
                  updated[updated.length - 1] = msg.data;
                } else {
                  updated.push(msg.data);
                }
                return updated;
              });
            }
          } catch (e) { console.error('Kline WS parse error:', e); }
        };

        ws.onclose = () => {
          if (wsCancelled) return;
          reconnectTimer = setTimeout(() => {
            if (symbolRef.current === currentSymbol && klineIntervalRef.current === currentInterval) {
              connect();
            }
          }, 3000);
        };

        ws.onerror = () => {
          if (!ws.closed) ws.close();
        };
      } catch (e) { console.error('Kline WS connect error:', e); }
    };

    connect();

    return () => {
      wsCancelled = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (klineWsRef.current) {
        klineWsRef.current.close();
        klineWsRef.current = null;
      }
    };
  }, [symbol, klineInterval]);

  // 点击外部关闭 Market Picker
  useEffect(() => {
    const handler = (e) => {
      if (pickerRef.current && !pickerRef.current.contains(e.target)) {
        setShowMarketPicker(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const loadMarkets = async () => {
    try {
      const res = await tradingApi.getMarkets();
      setMarkets(res?.markets || []);
    } catch (e) { console.error('loadMarkets:', e); }
  };

  const loadOpenOrders = async () => {
    try {
      const res = await tradingApi.getOpenOrders(symbol);
      setOpenOrders(res?.orders || []);
    } catch (e) { console.error('loadOpenOrders:', e); }
  };

  const loadRecentTrades = async () => {
    try {
      const res = await tradingApi.getTrades(symbol, 20);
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
      loadPositions();
      loadBalance();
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

  const filteredMarkets = markets
    .filter(m => m.symbol.toLowerCase().includes(marketSearch.toLowerCase()))
    .slice(0, 30)
    .map(m => m.symbol);

  return (
    <>
      <Head><title>交易 - 道量化</title></Head>
      <Layout>
        <div style={{ maxWidth: '1400px', margin: '0 auto' }}>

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
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
              <div ref={pickerRef} style={{ position: 'relative' }}>
                <button onClick={() => setShowMarketPicker(!showMarketPicker)} style={{ padding: '8px 16px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '16px', fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '8px' }}>
                  {symbol} <span style={{ fontSize: '10px' }}>▼</span>
                </button>
                {showMarketPicker && (
                  <div style={{ position: 'absolute', top: '100%', left: 0, marginTop: '4px', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px', maxHeight: '400px', width: '260px', zIndex: 50, overflow: 'hidden' }}>
                    <div style={{ padding: '8px', borderBottom: '1px solid var(--border)' }}>
                      <input value={marketSearch} onChange={e => setMarketSearch(e.target.value)} placeholder="搜索交易对..." style={{ width: '100%', padding: '6px 10px', borderRadius: '6px', border: '1px solid var(--border)', background: 'var(--card-bg)', color: 'var(--text-primary)', fontSize: '13px', outline: 'none', boxSizing: 'border-box' }} />
                    </div>
                    <div style={{ maxHeight: '340px', overflowY: 'auto' }}>
                      {!marketSearch && POPULAR_SYMBOLS.map(s => (
                        <div key={s} onClick={() => { setSymbol(s); setShowMarketPicker(false); setMarketSearch(''); }} style={{ padding: '8px 12px', cursor: 'pointer', fontSize: '13px', borderBottom: '1px solid var(--border)', display: 'flex', justifyContent: 'space-between' }}
                          onMouseEnter={e => e.currentTarget.style.background = 'rgba(59,130,246,0.1)'}
                          onMouseLeave={e => e.currentTarget.style.background = 'transparent'}
                        >
                          <span style={{ fontWeight: s === symbol ? 600 : 400, color: s === symbol ? 'var(--primary-color)' : 'var(--text-primary)' }}>{s}</span>
                          {s === symbol && <span style={{ color: 'var(--primary-color)' }}>✓</span>}
                        </div>
                      ))}
                      {marketSearch && filteredMarkets.map(m => (
                        <div key={m} onClick={() => { setSymbol(m); setShowMarketPicker(false); setMarketSearch(''); }} style={{ padding: '8px 12px', cursor: 'pointer', fontSize: '13px', borderBottom: '1px solid var(--border)' }}
                          onMouseEnter={e => e.currentTarget.style.background = 'rgba(59,130,246,0.1)'}
                          onMouseLeave={e => e.currentTarget.style.background = 'transparent'}
                        >{m}</div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
              {currentPrice && (
                <div>
                  <span style={{ fontSize: '24px', fontWeight: 700, fontFamily: 'monospace' }}>${currentPrice.toLocaleString()}</span>
                  <span style={{ marginLeft: '8px', fontSize: '14px', color: priceChange >= 0 ? 'var(--success-color)' : 'var(--danger-color)', fontFamily: 'monospace' }}>
                    {priceChange > 0 ? '+' : ''}{priceChange?.toFixed(2)}%
                  </span>
                  {open24h > 0 && (
                    <span style={{ marginLeft: '8px', fontSize: '12px', color: 'var(--text-muted)' }}>
                      开: {open24h?.toLocaleString()}
                    </span>
                  )}
                </div>
              )}
            </div>
            <div style={{ display: 'flex', gap: '20px', fontSize: '13px', color: 'var(--text-secondary)' }}>
              <span>24h高: <b style={{ color: 'var(--success-color)' }}>{high24h?.toLocaleString()}</b></span>
              <span>24h低: <b style={{ color: 'var(--danger-color)' }}>{low24h?.toLocaleString()}</b></span>
              <span>24h量: <b>{volume24h?.toFixed(2)}</b></span>
              {balance && <span>可用: <b style={{ color: 'var(--primary-color)' }}>{balance.available_balance?.toFixed(2)} USDT</b></span>}
            </div>
          </div>

          {/* Main Grid */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 300px 260px', gap: '16px' }}>

            {/* K-line Chart */}
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '16px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
                <h3 style={{ fontSize: '14px', fontWeight: 600, margin: 0 }}>K线图</h3>
                <div style={{ display: 'flex', gap: '4px' }}>
                  {KLINE_INTERVALS.map(interval => (
                    <button key={interval} onClick={() => setKlineInterval(interval)} style={{
                      padding: '4px 8px', borderRadius: '4px', border: 'none',
                      background: klineInterval === interval ? 'var(--primary-color)' : 'transparent',
                      color: klineInterval === interval ? '#fff' : 'var(--text-secondary)',
                      fontSize: '11px', cursor: 'pointer', fontWeight: 500,
                    }}>{interval}</button>
                  ))}
                </div>
              </div>
              <KlineChart data={klines} latestPrice={currentPrice} height={360} />
            </div>

            {/* Order Book */}
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '12px', maxHeight: '440px', display: 'flex', flexDirection: 'column' }}>
              <h3 style={{ fontSize: '13px', fontWeight: 600, marginBottom: '8px' }}>订单簿</h3>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '10px', color: 'var(--text-muted)', marginBottom: '2px', padding: '0 4px' }}>
                <span>价格(USDT)</span><span>数量</span>
              </div>
              <div style={{ flex: 1, overflow: 'hidden', marginBottom: '4px' }}>
                {orderBook.asks.slice(-12).map((a, i) => {
                  const maxAmt = Math.max(...orderBook.asks.map(x => x.amount || 0), 0.001);
                  const pct = ((a.amount || 0) / maxAmt * 100);
                  return (
                    <div key={`ask-${i}`} style={{ position: 'relative', display: 'flex', justifyContent: 'space-between', padding: '2px 4px', fontSize: '11px', fontFamily: 'monospace' }}>
                      <div style={{ position: 'absolute', right: 0, top: 0, bottom: 0, width: `${pct}%`, background: 'rgba(239,68,68,0.12)', borderRadius: '1px' }} />
                      <span style={{ color: 'var(--danger-color)', position: 'relative', zIndex: 1 }}>{a.price?.toFixed(2)}</span>
                      <span style={{ color: 'var(--text-secondary)', position: 'relative', zIndex: 1 }}>{a.amount?.toFixed(4)}</span>
                    </div>
                  );
                })}
              </div>
              {currentPrice && (
                <div style={{ textAlign: 'center', padding: '6px 4px', fontSize: '16px', fontWeight: 700, fontFamily: 'monospace', color: priceChange >= 0 ? 'var(--success-color)' : 'var(--danger-color)', borderTop: '1px solid var(--border)', borderBottom: '1px solid var(--border)', margin: '2px 0', background: priceChange >= 0 ? 'rgba(34,197,94,0.08)' : 'rgba(239,68,68,0.08)', borderRadius: '4px' }}>
                  ${currentPrice.toLocaleString()} <span style={{ fontSize: '11px', marginLeft: '4px' }}>{priceChange > 0 ? '+' : ''}{priceChange?.toFixed(2)}%</span>
                </div>
              )}
              <div style={{ flex: 1, overflow: 'hidden' }}>
                {orderBook.bids.slice(0, 12).map((b, i) => {
                  const maxAmt = Math.max(...orderBook.bids.map(x => x.amount || 0), 0.001);
                  const pct = ((b.amount || 0) / maxAmt * 100);
                  return (
                    <div key={`bid-${i}`} style={{ position: 'relative', display: 'flex', justifyContent: 'space-between', padding: '2px 4px', fontSize: '11px', fontFamily: 'monospace' }}>
                      <div style={{ position: 'absolute', right: 0, top: 0, bottom: 0, width: `${pct}%`, background: 'rgba(34,197,94,0.12)', borderRadius: '1px' }} />
                      <span style={{ color: 'var(--success-color)', position: 'relative', zIndex: 1 }}>{b.price?.toFixed(2)}</span>
                      <span style={{ color: 'var(--text-secondary)', position: 'relative', zIndex: 1 }}>{b.amount?.toFixed(4)}</span>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Recent Market Trades */}
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '12px', maxHeight: '440px', display: 'flex', flexDirection: 'column' }}>
              <h3 style={{ fontSize: '13px', fontWeight: 600, marginBottom: '8px' }}>实时成交</h3>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '10px', color: 'var(--text-muted)', marginBottom: '2px', padding: '0 4px' }}>
                <span>价格</span><span>数量</span>
              </div>
              <div style={{ flex: 1, overflow: 'hidden' }}>
                {marketTrades.length === 0 ? (
                  <div style={{ textAlign: 'center', padding: '20px', color: 'var(--text-muted)', fontSize: '12px' }}>等待成交数据...</div>
                ) : (
                  marketTrades.slice(0, 25).map((t, i) => {
                    const timeStr = t.timestamp ? (() => {
                      const d = new Date(t.timestamp);
                      return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}:${String(d.getSeconds()).padStart(2, '0')}`;
                    })() : '--';
                    return (
                      <div key={`rt-${i}`} style={{ display: 'flex', justifyContent: 'space-between', padding: '2px 4px', fontSize: '11px', fontFamily: 'monospace' }}>
                        <span style={{ color: t.side === 'buy' ? 'var(--success-color)' : 'var(--danger-color)' }}>{t.price?.toFixed(2)}</span>
                        <span style={{ color: 'var(--text-secondary)' }}>{t.quantity?.toFixed(4)}</span>
                        <span style={{ color: 'var(--text-muted)', fontSize: '10px' }}>{timeStr}</span>
                      </div>
                    );
                  })
                )}
              </div>
            </div>

            {/* Order Form */}
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '16px' }}>
              <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px' }}>下单</h3>
              <div style={{ display: 'flex', gap: '8px', marginBottom: '12px' }}>
                {['buy', 'sell'].map(s => (
                  <button key={s} onClick={() => setSide(s)} style={{ flex: 1, padding: '8px', borderRadius: '6px', border: `1px solid ${side === s ? (s === 'buy' ? 'var(--success-color)' : 'var(--danger-color)') : 'var(--border)'}`, background: side === s ? (s === 'buy' ? 'rgba(34,197,94,0.15)' : 'rgba(239,68,68,0.15)') : 'transparent', color: side === s ? (s === 'buy' ? 'var(--success-color)' : 'var(--danger-color)') : 'var(--text-secondary)', fontSize: '14px', fontWeight: 600, cursor: 'pointer' }}>
                    {s === 'buy' ? '买入' : '卖出'}
                  </button>
                ))}
              </div>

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

                <div style={{ display: 'flex', gap: '6px' }}>
                  {['25', '50', '75', '100'].map(pct => (
                    <button key={pct} type="button" onClick={() => {
                      if (balance?.available_balance && currentPrice) {
                        const maxQty = balance.available_balance / currentPrice;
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

          {/* Bottom Panel: Tabs */}
          <div style={{ marginTop: '16px', background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', overflow: 'hidden' }}>
            <div style={{ display: 'flex', borderBottom: '1px solid var(--border)' }}>
              {[
                { key: 'orders', label: `当前挂单 (${openOrders.length})` },
                { key: 'trades', label: `最近成交 (${recentTrades.length})` },
                { key: 'positions', label: `持仓 (${positions.length})` },
              ].map(tab => (
                <button key={tab.key} onClick={() => setActiveTab(tab.key)} style={{
                  padding: '12px 20px', border: 'none', background: 'transparent',
                  color: activeTab === tab.key ? 'var(--primary-color)' : 'var(--text-secondary)',
                  fontSize: '13px', fontWeight: activeTab === tab.key ? 600 : 400, cursor: 'pointer',
                  borderBottom: activeTab === tab.key ? '2px solid var(--primary-color)' : '2px solid transparent',
                }}>{tab.label}</button>
              ))}
            </div>

            <div style={{ padding: '16px' }}>
              {activeTab === 'orders' && (
                openOrders.length === 0 ? (
                  <p style={{ color: 'var(--text-muted)', textAlign: 'center', padding: '1rem' }}>无挂单</p>
                ) : (
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
                    <thead>
                      <tr style={{ borderBottom: '1px solid var(--border)' }}>
                        {['时间', '交易对', '方向', '价格', '数量', '状态', '操作'].map(h => <th key={h} style={{ textAlign: 'left', padding: '8px', fontSize: '11px', color: 'var(--text-muted)' }}>{h}</th>)}
                      </tr>
                    </thead>
                    <tbody>
                      {openOrders.map(o => (
                        <tr key={o.order_id} style={{ borderBottom: '1px solid var(--border)' }}>
                          <td style={{ padding: '8px', fontSize: '11px', color: 'var(--text-muted)' }}>{o.timestamp ? new Date(o.timestamp).toLocaleString('zh-CN') : '--'}</td>
                          <td style={{ padding: '8px', fontWeight: 600 }}>{o.symbol || symbol}</td>
                          <td style={{ padding: '8px', color: o.side === 'buy' ? 'var(--success-color)' : 'var(--danger-color)' }}>{o.side === 'buy' ? '买入' : '卖出'}</td>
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
                )
              )}

              {activeTab === 'trades' && (
                recentTrades.length === 0 ? (
                  <p style={{ color: 'var(--text-muted)', textAlign: 'center', padding: '1rem' }}>无成交记录</p>
                ) : (
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
                    <thead>
                      <tr style={{ borderBottom: '1px solid var(--border)' }}>
                        {['时间', '交易对', '方向', '价格', '数量', '手续费'].map(h => <th key={h} style={{ textAlign: 'left', padding: '8px', fontSize: '11px', color: 'var(--text-muted)' }}>{h}</th>)}
                      </tr>
                    </thead>
                    <tbody>
                      {recentTrades.slice(0, 20).map((t, i) => (
                        <tr key={t.trade_id || i} style={{ borderBottom: '1px solid var(--border)' }}>
                          <td style={{ padding: '8px', fontSize: '11px', color: 'var(--text-muted)' }}>{t.timestamp ? new Date(t.timestamp).toLocaleTimeString('zh-CN') : '--'}</td>
                          <td style={{ padding: '8px', fontWeight: 600 }}>{t.symbol || symbol}</td>
                          <td style={{ padding: '8px', color: t.side === 'buy' ? 'var(--success-color)' : 'var(--danger-color)' }}>{t.side === 'buy' ? '买入' : '卖出'}</td>
                          <td style={{ padding: '8px', fontFamily: 'monospace' }}>${t.price?.toFixed(2)}</td>
                          <td style={{ padding: '8px', fontFamily: 'monospace' }}>{t.quantity}</td>
                          <td style={{ padding: '8px', fontSize: '12px', color: 'var(--text-muted)' }}>{t.fee?.cost || 0} {t.fee?.currency || ''}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )
              )}

              {activeTab === 'positions' && (
                positions.length === 0 ? (
                  <p style={{ color: 'var(--text-muted)', textAlign: 'center', padding: '1rem' }}>暂无持仓</p>
                ) : (
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
                    <thead>
                      <tr style={{ borderBottom: '1px solid var(--border)' }}>
                        {['币种', '方向', '数量', '开仓价', '当前价', '盈亏', '操作'].map(h => <th key={h} style={{ textAlign: 'left', padding: '8px', fontSize: '11px', color: 'var(--text-muted)' }}>{h}</th>)}
                      </tr>
                    </thead>
                    <tbody>
                      {positions.map((p, i) => (
                        <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                          <td style={{ padding: '8px', fontWeight: 600 }}>{p.symbol}</td>
                          <td style={{ padding: '8px', color: p.side === 'long' ? 'var(--success-color)' : 'var(--danger-color)' }}>{p.side === 'long' ? '多' : '空'}</td>
                          <td style={{ padding: '8px', fontFamily: 'monospace' }}>{p.quantity}</td>
                          <td style={{ padding: '8px', fontFamily: 'monospace' }}>${p.entry_price?.toFixed(2)}</td>
                          <td style={{ padding: '8px', fontFamily: 'monospace' }}>${p.current_price?.toFixed(2)}</td>
                          <td style={{ padding: '8px', fontFamily: 'monospace', color: (p.pnl || 0) >= 0 ? 'var(--success-color)' : 'var(--danger-color)' }}>
                            ${p.pnl?.toFixed(2) || '0.00'}
                          </td>
                          <td style={{ padding: '8px' }}>
                            <button onClick={async () => {
                              try {
                                await tradingApi.createOrder({ symbol: p.symbol, side: p.side === 'long' ? 'sell' : 'buy', type: 'market', quantity: p.quantity });
                                loadPositions();
                                loadBalance();
                              } catch (e) { alert('平仓失败: ' + (e.response?.data?.detail || e.message)); }
                            }} style={{ padding: '4px 8px', borderRadius: '4px', border: '1px solid var(--danger-color)', background: 'transparent', color: 'var(--danger-color)', fontSize: '12px', cursor: 'pointer' }}>平仓</button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )
              )}
            </div>
          </div>
        </div>
      </Layout>
    </>
  );
}
