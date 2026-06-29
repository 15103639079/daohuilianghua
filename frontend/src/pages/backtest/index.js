import { useState, useEffect } from 'react';
import Head from 'next/head';
import Layout from '@/components/Layout';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, AreaChart, Area, ReferenceLine } from 'recharts';
import { backtestApi } from '@/services/api';

const SYMBOLS = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT', 'XRPUSDT', 'DOGEUSDT'];
const INTERVALS = [
  { value: '1h', label: '1小时' },
  { value: '4h', label: '4小时' },
  { value: '1d', label: '日线' },
  { value: '15m', label: '15分钟' },
];

const RATING_COLORS = {
  'A+': '#22c55e', 'A': '#22c55e', 'B': '#3b82f6',
  'C': '#f59e0b', 'D': '#f97316', 'F': '#ef4444',
};

export default function BacktestPage() {
  const [strategies, setStrategies] = useState([]);
  const [selectedStrategy, setSelectedStrategy] = useState('');
  const [params, setParams] = useState({});
  const [symbol, setSymbol] = useState('BTCUSDT');
  const [interval, setInterval] = useState('1h');
  const [limit, setLimit] = useState(1000);
  const [capital, setCapital] = useState(10000);

  const [running, setRunning] = useState(false);
  const [optimizing, setOptimizing] = useState(false);
  const [result, setResult] = useState(null);
  const [optimizeResults, setOptimizeResults] = useState(null);
  const [error, setError] = useState('');
  const [dataInfo, setDataInfo] = useState(null);

  // 加载可用策略
  useEffect(() => {
    backtestApi.strategies().then(res => {
      const list = res.data?.strategies || [];
      setStrategies(list);
      if (list.length > 0) {
        setSelectedStrategy(list[0].type);
        setParams(list[0].params || {});
      }
    }).catch(() => {});
  }, []);

  // 切换策略时更新参数
  useEffect(() => {
    const s = strategies.find(s => s.type === selectedStrategy);
    if (s) setParams(s.params || {});
  }, [selectedStrategy]);

  // 加载数据信息
  useEffect(() => {
    backtestApi.dataInfo(symbol, interval).then(res => {
      setDataInfo(res.data);
    }).catch(() => {});
  }, [symbol, interval]);

  const handleParamChange = (key, value) => {
    setParams(prev => ({ ...prev, [key]: parseFloat(value) || value }));
  };

  const runBacktest = async () => {
    setRunning(true);
    setError('');
    setResult(null);
    try {
      const res = await backtestApi.run({
        strategy_type: selectedStrategy,
        symbol, interval, limit,
        initial_capital: capital,
        params,
      });
      setResult(res.data);
    } catch (e) {
      setError(e.response?.data?.detail || e.message || '回测失败');
    }
    setRunning(false);
  };

  const runOptimize = async () => {
    const s = strategies.find(s => s.type === selectedStrategy);
    if (!s?.param_grid) return;

    setOptimizing(true);
    setError('');
    setOptimizeResults(null);
    try {
      const res = await backtestApi.optimize({
        strategy_type: selectedStrategy,
        symbol, interval, limit,
        initial_capital: capital,
        param_grid: s.param_grid,
      });
      setOptimizeResults(res.data);
    } catch (e) {
      setError(e.response?.data?.detail || e.message || '优化失败');
    }
    setOptimizing(false);
  };

  const equityData = result?.equity_curve?.map((v, i) => ({
    index: i,
    equity: v,
  })) || [];

  return (
    <Layout>
      <Head><title>策略回测 - 道辉量化</title></Head>

      <div style={{ padding: '20px 24px', maxWidth: 1400, margin: '0 auto' }}>
        <h1 style={{ fontSize: 24, fontWeight: 700, marginBottom: 20 }}>
          📊 策略回测
          <span style={{ fontSize: 13, color: '#6b7280', fontWeight: 400, marginLeft: 12 }}>
            数据源: Gate.io 真实行情
          </span>
        </h1>

        {/* 控制面板 */}
        <div style={{
          background: 'linear-gradient(135deg, #1e293b 0%, #0f172a 100%)',
          borderRadius: 16, padding: 24, marginBottom: 20,
          border: '1px solid #334155',
        }}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 16, marginBottom: 16 }}>
            {/* 策略选择 */}
            <div>
              <label style={labelStyle}>策略类型</label>
              <select value={selectedStrategy} onChange={e => setSelectedStrategy(e.target.value)}
                style={selectStyle}>
                {strategies.map(s => (
                  <option key={s.type} value={s.type}>{s.type} - {s.description}</option>
                ))}
              </select>
            </div>

            {/* 交易对 */}
            <div>
              <label style={labelStyle}>交易对</label>
              <select value={symbol} onChange={e => setSymbol(e.target.value)} style={selectStyle}>
                {SYMBOLS.map(s => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>

            {/* 周期 */}
            <div>
              <label style={labelStyle}>K线周期</label>
              <select value={interval} onChange={e => setInterval(e.target.value)} style={selectStyle}>
                {INTERVALS.map(i => <option key={i.value} value={i.value}>{i.label} ({i.value})</option>)}
              </select>
            </div>

            {/* 数据量 */}
            <div>
              <label style={labelStyle}>K线数量 {dataInfo ? `(可用~${dataInfo.sample_count * 5}+)` : ''}</label>
              <input type="number" value={limit} onChange={e => setLimit(parseInt(e.target.value) || 500)}
                min={100} max={5000} step={100} style={inputStyle} />
            </div>

            {/* 初始资金 */}
            <div>
              <label style={labelStyle}>初始资金 (USDT)</label>
              <input type="number" value={capital} onChange={e => setCapital(parseFloat(e.target.value) || 10000)}
                min={100} max={1000000} style={inputStyle} />
            </div>
          </div>

          {/* 策略参数 */}
          {Object.keys(params).length > 0 && (
            <div style={{ marginBottom: 16 }}>
              <label style={labelStyle}>策略参数</label>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
                {Object.entries(params).map(([key, val]) => (
                  <div key={key} style={{ display: 'flex', alignItems: 'center', gap: 6,
                    background: '#1e293b', borderRadius: 8, padding: '4px 12px' }}>
                    <span style={{ color: '#94a3b8', fontSize: 12 }}>{key}</span>
                    <input type="number" value={val} step={key.includes('quantity') ? 0.001 : 1}
                      onChange={e => handleParamChange(key, e.target.value)}
                      style={{
                        width: 70, background: 'transparent', border: 'none',
                        color: '#e2e8f0', fontSize: 13, textAlign: 'right',
                        outline: 'none', fontFamily: 'monospace',
                      }} />
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* 按钮 */}
          <div style={{ display: 'flex', gap: 12 }}>
            <button onClick={runBacktest} disabled={running || optimizing}
              style={{
                ...btnStyle, background: running ? '#475569' : '#3b82f6',
                cursor: running ? 'wait' : 'pointer',
              }}>
              {running ? '⏳ 回测中...' : '▶ 运行回测'}
            </button>
            <button onClick={runOptimize} disabled={running || optimizing}
              style={{
                ...btnStyle, background: optimizing ? '#475569' : '#8b5cf6',
                cursor: optimizing ? 'wait' : 'pointer',
              }}>
              {optimizing ? '⏳ 优化中...' : '🔍 参数优化'}
            </button>
          </div>

          {error && (
            <div style={{ marginTop: 12, color: '#ef4444', fontSize: 13, background: 'rgba(239,68,68,0.1)', padding: '8px 12px', borderRadius: 8 }}>
              ❌ {error}
            </div>
          )}
        </div>

        {/* 回测结果 */}
        {result && (
          <div style={{ marginBottom: 20 }}>
            {/* 指标卡片 */}
            <div style={{
              display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
              gap: 12, marginBottom: 20,
            }}>
              {[
                { label: '总收益率', value: result.total_return_pct, color: result.total_return >= 0 ? '#22c55e' : '#ef4444' },
                { label: '夏普比率', value: result.sharpe_ratio?.toFixed(3), color: result.sharpe_ratio >= 1 ? '#22c55e' : result.sharpe_ratio >= 0 ? '#f59e0b' : '#ef4444' },
                { label: '最大回撤', value: result.max_drawdown_pct, color: '#f97316' },
                { label: '胜率', value: result.win_rate_pct, color: '#3b82f6' },
                { label: '盈亏比', value: result.profit_factor?.toFixed(2), color: '#8b5cf6' },
                { label: '总交易', value: `${result.total_trades}笔`, color: '#94a3b8' },
                { label: '综合评级', value: result.rating, color: RATING_COLORS[result.rating] || '#94a3b8' },
                { label: '最终权益', value: `$${result.final_equity?.toLocaleString()}`, color: '#e2e8f0' },
              ].map((item, i) => (
                <div key={i} style={{
                  background: '#1e293b', borderRadius: 12, padding: '14px 16px',
                  border: '1px solid #334155', textAlign: 'center',
                }}>
                  <div style={{ fontSize: 12, color: '#94a3b8', marginBottom: 4 }}>{item.label}</div>
                  <div style={{ fontSize: 20, fontWeight: 700, color: item.color, fontFamily: 'monospace' }}>
                    {item.value}
                  </div>
                </div>
              ))}
            </div>

            {/* 权益曲线 */}
            {equityData.length > 0 && (
              <div style={{ background: '#1e293b', borderRadius: 12, padding: 20,
                border: '1px solid #334155', marginBottom: 20 }}>
                <h3 style={{ fontSize: 15, fontWeight: 600, marginBottom: 12, color: '#e2e8f0' }}>
                  📈 权益曲线
                </h3>
                <ResponsiveContainer width="100%" height={300}>
                  <AreaChart data={equityData}>
                    <defs>
                      <linearGradient id="equityGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#3b82f6" stopOpacity={0.3} />
                        <stop offset="100%" stopColor="#3b82f6" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                    <XAxis dataKey="index" stroke="#64748b" fontSize={11} />
                    <YAxis stroke="#64748b" fontSize={11}
                      domain={['dataMin - 500', 'dataMax + 500']}
                      tickFormatter={v => `$${(v/1000).toFixed(1)}k`} />
                    <Tooltip contentStyle={{ background: '#0f172a', border: '1px solid #334155', borderRadius: 8 }}
                      formatter={(v) => [`$${v?.toLocaleString()}`, '权益']} />
                    <ReferenceLine y={result.initial_capital} stroke="#f59e0b" strokeDasharray="5 5"
                      label={{ value: '初始资金', fill: '#f59e0b', fontSize: 11 }} />
                    <Area type="monotone" dataKey="equity" stroke="#3b82f6" strokeWidth={2}
                      fill="url(#equityGrad)" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}

            {/* 交易记录 */}
            {result.trades?.length > 0 && (
              <div style={{ background: '#1e293b', borderRadius: 12, padding: 20, border: '1px solid #334155' }}>
                <h3 style={{ fontSize: 15, fontWeight: 600, marginBottom: 12, color: '#e2e8f0' }}>
                  📋 交易记录 ({result.trades.length} 笔)
                </h3>
                <div style={{ overflowX: 'auto' }}>
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
                    <thead>
                      <tr style={{ borderBottom: '1px solid #334155' }}>
                        {['时间', '方向', '数量', '价格', '金额', '手续费', '盈亏', '类型'].map(h => (
                          <th key={h} style={{ padding: '8px 12px', textAlign: 'left', color: '#94a3b8', fontWeight: 500 }}>{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {result.trades.map((t, i) => (
                        <tr key={i} style={{ borderBottom: '1px solid #1e293b' }}>
                          <td style={{ padding: '8px 12px', color: '#94a3b8', fontSize: 11 }}>
                            {t.timestamp?.slice(0, 19)?.replace('T', ' ')}
                          </td>
                          <td style={{ padding: '8px 12px', color: t.side === 'buy' ? '#22c55e' : '#ef4444', fontWeight: 600 }}>
                            {t.side === 'buy' ? '买入' : '卖出'}
                          </td>
                          <td style={{ padding: '8px 12px', color: '#e2e8f0' }}>{t.quantity?.toFixed(4)}</td>
                          <td style={{ padding: '8px 12px', color: '#e2e8f0', fontFamily: 'monospace' }}>
                            ${t.price?.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                          </td>
                          <td style={{ padding: '8px 12px', color: '#e2e8f0' }}>
                            ${t.value?.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                          </td>
                          <td style={{ padding: '8px 12px', color: '#64748b' }}>
                            ${t.fee?.toFixed(4)}
                          </td>
                          <td style={{ padding: '8px 12px', fontWeight: 600, fontFamily: 'monospace',
                            color: (t.pnl || 0) >= 0 ? '#22c55e' : '#ef4444' }}>
                            {(t.pnl || 0) >= 0 ? '+' : ''}${(t.pnl || 0)?.toFixed(2)}
                          </td>
                          <td style={{ padding: '8px 12px', color: '#94a3b8' }}>{t.type}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}

        {/* 优化结果 */}
        {optimizeResults?.results?.length > 0 && (
          <div style={{ background: '#1e293b', borderRadius: 12, padding: 20, border: '1px solid #334155', marginBottom: 20 }}>
            <h3 style={{ fontSize: 15, fontWeight: 600, marginBottom: 12, color: '#e2e8f0' }}>
              🔍 优化结果 ({optimizeResults.results.length} 种组合)
              {optimizeResults.best && (
                <span style={{ fontSize: 13, color: '#22c55e', marginLeft: 12, fontWeight: 400 }}>
                  🏆 最佳: {JSON.stringify(optimizeResults.best.params)}
                </span>
              )}
            </h3>
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid #334155' }}>
                    {['排名', '参数', '收益', '夏普', '最大回撤', '胜率', '盈亏比', '评级'].map(h => (
                      <th key={h} style={{ padding: '8px 12px', textAlign: 'left', color: '#94a3b8', fontWeight: 500 }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {optimizeResults.results.slice(0, 20).map((r, i) => (
                    <tr key={i} style={{ borderBottom: '1px solid #1e293b',
                      background: i === 0 ? 'rgba(59,130,246,0.08)' : 'transparent' }}>
                      <td style={{ padding: '8px 12px', color: i < 3 ? '#f59e0b' : '#94a3b8', fontWeight: 600 }}>
                        {i === 0 ? '🥇' : i === 1 ? '🥈' : i === 2 ? '🥉' : `#${i+1}`}
                      </td>
                      <td style={{ padding: '8px 12px', color: '#e2e8f0', fontSize: 11, fontFamily: 'monospace' }}>
                        {JSON.stringify(r.params)}
                      </td>
                      <td style={{ padding: '8px 12px', fontFamily: 'monospace',
                        color: r.total_return >= 0 ? '#22c55e' : '#ef4444', fontWeight: 600 }}>
                        {(r.total_return * 100).toFixed(1)}%
                      </td>
                      <td style={{ padding: '8px 12px', color: '#e2e8f0' }}>{r.sharpe_ratio?.toFixed(3)}</td>
                      <td style={{ padding: '8px 12px', color: '#f97316' }}>{(r.max_drawdown * 100).toFixed(1)}%</td>
                      <td style={{ padding: '8px 12px', color: '#e2e8f0' }}>{(r.win_rate * 100).toFixed(0)}%</td>
                      <td style={{ padding: '8px 12px', color: '#e2e8f0' }}>{r.profit_factor?.toFixed(2)}</td>
                      <td style={{ padding: '8px 12px', fontWeight: 700, fontSize: 16,
                        color: RATING_COLORS[r.rating] || '#94a3b8' }}>{r.rating}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* 空状态 */}
        {!result && !optimizeResults && !running && !optimizing && (
          <div style={{ textAlign: 'center', padding: 60, color: '#64748b' }}>
            <div style={{ fontSize: 48, marginBottom: 16 }}>📊</div>
            <div style={{ fontSize: 16, marginBottom: 8 }}>选择策略和参数，点击"运行回测"开始</div>
            <div style={{ fontSize: 13 }}>
              数据源: Gate.io 真实行情 | {dataInfo ? `${dataInfo.first_bar?.slice(0,10)} ~ ${dataInfo.last_bar?.slice(0,10)}` : '加载中...'}
            </div>
          </div>
        )}
      </div>
    </Layout>
  );
}

const labelStyle = { display: 'block', fontSize: 12, color: '#94a3b8', marginBottom: 4, fontWeight: 500 };
const selectStyle = {
  width: '100%', padding: '8px 12px', borderRadius: 8,
  background: '#0f172a', border: '1px solid #334155',
  color: '#e2e8f0', fontSize: 13, outline: 'none',
};
const inputStyle = {
  width: '100%', padding: '8px 12px', borderRadius: 8,
  background: '#0f172a', border: '1px solid #334155',
  color: '#e2e8f0', fontSize: 13, outline: 'none',
  fontFamily: 'monospace',
};
const btnStyle = {
  padding: '10px 24px', borderRadius: 10, border: 'none',
  color: '#fff', fontSize: 14, fontWeight: 600,
  transition: 'all 0.2s',
};
