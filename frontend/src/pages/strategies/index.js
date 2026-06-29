import { useState, useEffect, useRef, useCallback } from 'react';
import Head from 'next/head';
import Layout from '@/components/Layout';
import { strategyApi } from '@/services/api';

// ===== 策略模板定义 =====
const STRATEGY_TEMPLATES = [
  {
    id: 'grid',
    type: 'grid_strategy',
    name: '网格交易',
    icon: '📊',
    color: '#3b82f6',
    desc: '在价格区间内自动低买高卖，震荡市赚钱利器',
    difficulty: '简单',
    market: '震荡市',
    risk: '低风险',
    defaultParams: { grid_size: 5, grid_spacing: 0.02, quantity_per_grid: 0.01, base_price: 0 },
    // 可视化说明
    howItWorks: [
      '设定一个基准价格',
      '在基准价格上下划分多个网格',
      '价格下跌触发出买入网格 → 买入',
      '价格上涨触发出卖出网格 → 卖出',
      '每格赚取差价收益',
    ],
    // 参数说明
    paramDefs: [
      { key: 'base_price', label: '基准价格', type: 'price', min: 0, max: 100000, step: 1, unit: 'USDT', desc: '网格的中心价格，设为当前价格或预期中位价' },
      { key: 'grid_size', label: '网格数量', type: 'slider', min: 2, max: 20, step: 1, unit: '格', desc: '基准价上下各设置这么多网格，越多交易越频繁' },
      { key: 'grid_spacing', label: '网格间距', type: 'percent', min: 0.005, max: 0.1, step: 0.005, unit: '%', desc: '相邻网格的价格间隔百分比，越小越密集' },
      { key: 'quantity_per_grid', label: '每格数量', type: 'number', min: 0.001, max: 10, step: 0.001, unit: '', desc: '每次触发时买入/卖出的数量' },
    ],
    presets: [
      { name: '保守型', params: { grid_size: 3, grid_spacing: 0.05, quantity_per_grid: 0.01 } },
      { name: '均衡型', params: { grid_size: 5, grid_spacing: 0.02, quantity_per_grid: 0.01 } },
      { name: '激进型', params: { grid_size: 10, grid_spacing: 0.01, quantity_per_grid: 0.02 } },
    ],
  },
  {
    id: 'ma',
    type: 'ma_strategy',
    name: '均线交叉',
    icon: '📈',
    color: '#8b5cf6',
    desc: '快线上穿慢线买入，下穿卖出，趋势跟踪',
    difficulty: '中等',
    market: '趋势市',
    risk: '中风险',
    defaultParams: { fast_period: 10, slow_period: 20, quantity: 0.01 },
    howItWorks: [
      '计算两条均线：快线和慢线',
      '快线从下方穿过慢线 → 金叉 → 买入',
      '快线从上方穿过慢线 → 死叉 → 卖出',
      '跟随趋势方向进行交易',
    ],
    paramDefs: [
      { key: 'fast_period', label: '快线周期', type: 'slider', min: 3, max: 30, step: 1, unit: '根K线', desc: '短期均线的周期，数值越小反应越快' },
      { key: 'slow_period', label: '慢线周期', type: 'slider', min: 10, max: 60, step: 1, unit: '根K线', desc: '长期均线的周期，数值越大趋势越稳定' },
      { key: 'quantity', label: '交易数量', type: 'number', min: 0.001, max: 10, step: 0.001, unit: '', desc: '每次信号触发时买入/卖出的数量' },
    ],
    presets: [
      { name: '短线灵敏', params: { fast_period: 5, slow_period: 10, quantity: 0.01 } },
      { name: '中线稳健', params: { fast_period: 10, slow_period: 20, quantity: 0.01 } },
      { name: '长线趋势', params: { fast_period: 20, slow_period: 50, quantity: 0.01 } },
    ],
  },
];

// ===== 网格策略可视化图 =====
function GridStrategyVisual({ params, currentPrice }) {
  const p = params || {};
  const basePrice = p.base_price || currentPrice || 50;
  const spacing = p.grid_spacing || 0.02;
  const size = p.grid_size || 5;

  // 计算网格线
  const grids = [];
  for (let i = -size; i <= size; i++) {
    const price = isFinite(basePrice) ? basePrice * (1 + i * spacing) : 50;
    const side = i < 0 ? 'buy' : i > 0 ? 'sell' : null;
    grids.push({ level: i, price, side });
  }

  const minPrice = grids[0]?.price || basePrice * 0.8;
  const maxPrice = grids[grids.length - 1]?.price || basePrice * 1.2;
  const range = maxPrice - minPrice || 1;

  const toY = (p) => 10 + ((maxPrice - p) / range) * 80;

  const fmt = (v) => isFinite(v) ? v.toFixed(1) : '--';

  return (
    <div style={{ position: 'relative', height: '160px', background: 'rgba(15,23,42,0.5)', borderRadius: '12px', border: '1px solid var(--border)', padding: '8px', overflow: 'hidden' }}>
      {/* 价格刻度 */}
      <div style={{ position: 'absolute', right: '8px', top: '8px', bottom: '8px', display: 'flex', flexDirection: 'column', justifyContent: 'space-between', fontSize: '10px', color: 'var(--text-muted)', fontFamily: 'monospace' }}>
        <span>{fmt(maxPrice)}</span>
        <span>{fmt((maxPrice + minPrice) / 2)}</span>
        <span>{fmt(minPrice)}</span>
      </div>

      {/* 网格线 */}
      {grids.map((g, i) => {
        const y = toY(g.price);
        if (y < 5 || y > 95) return null;
        if (!g.side) return null; // 基准线不画
        const color = g.side === 'buy' ? 'rgba(34,197,94,0.6)' : 'rgba(239,68,68,0.6)';
        const label = g.side === 'buy' ? '买' : '卖';
        return (
          <div key={i} style={{ position: 'absolute', left: '8px', right: '40px', top: `${y}%`, height: '1px', background: color, borderTop: '1px dashed' }}>
            <span style={{ position: 'absolute', left: '2px', top: '-8px', fontSize: '9px', color, fontWeight: 600 }}>{label}{g.level > 0 ? g.level : Math.abs(g.level)}</span>
          </div>
        );
      })}

      {/* 基准线 */}
      <div style={{ position: 'absolute', left: '8px', right: '40px', top: `${toY(basePrice)}%`, height: '2px', background: 'rgba(59,130,246,0.8)' }}>
        <span style={{ position: 'absolute', left: '2px', top: '-8px', fontSize: '9px', color: '#3b82f6', fontWeight: 700 }}>基准</span>
      </div>

      {/* 当前价格线 */}
      {currentPrice > 0 && isFinite(currentPrice) && (
        <div style={{ position: 'absolute', left: '8px', right: '40px', top: `${toY(currentPrice)}%`, height: '2px', background: '#f59e0b', boxShadow: '0 0 6px rgba(245,158,11,0.5)' }}>
          <span style={{ position: 'absolute', right: '4px', top: '-8px', fontSize: '9px', color: '#f59e0b', fontWeight: 700 }}>现价 {fmt(currentPrice)}</span>
        </div>
      )}
    </div>
  );
}

// ===== 均线策略可视化图 =====
function MAStrategyVisual({ params }) {
  const p = params || {};
  const fastP = Math.max(Math.min(p.fast_period || 10, 30), 3);
  const slowP = Math.max(Math.min(p.slow_period || 20, 60), Math.max(fastP + 1, 10));

  // 生成模拟价格走势和均线
  const points = 50;
  const data = [];
  let price = 50;
  for (let i = 0; i < points; i++) {
    price += (Math.sin(i / 5) * 2 + (Math.random() - 0.5) * 1.5);
    data.push(price);
  }

  const calcMA = (period, idx) => {
    if (idx < period - 1) return null;
    let sum = 0;
    for (let j = idx - period + 1; j <= idx; j++) sum += data[j];
    return sum / period;
  };

  const w = 100;
  const h = 80;
  const minV = Math.min(...data);
  const maxV = Math.max(...data);
  const range = (maxV - minV) > 0 ? maxV - minV : 1;

  const toXY = (idx, val) => ({
    x: (idx / (points - 1)) * w,
    y: 10 + ((maxV - val) / range) * (h - 20),
  });

  // 构建路径
  const pricePath = data.map((v, i) => {
    const { x, y } = toXY(i, v);
    return `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(' ');

  let fastPath = '';
  let slowPath = '';
  for (let i = 0; i < points; i++) {
    const f = calcMA(fastP, i);
    const s = calcMA(slowP, i);
    if (f) {
      const fp = toXY(i, f);
      fastPath += `${fastPath === '' ? 'M' : 'L'}${fp.x.toFixed(1)},${fp.y.toFixed(1)} `;
    }
    if (s) {
      const sp = toXY(i, s);
      slowPath += `${slowPath === '' ? 'M' : 'L'}${sp.x.toFixed(1)},${sp.y.toFixed(1)} `;
    }
  }

  // 找金叉死叉点
  const crosses = [];
  for (let i = 1; i < points; i++) {
    const pf = calcMA(fastP, i - 1), ps = calcMA(slowP, i - 1);
    const cf = calcMA(fastP, i), cs = calcMA(slowP, i);
    if (pf != null && ps != null && cf != null && cs != null) {
      if (pf <= ps && cf > cs) crosses.push({ idx: i, type: 'buy' });
      if (pf >= ps && cf < cs) crosses.push({ idx: i, type: 'sell' });
    }
  }

  return (
    <div style={{ position: 'relative', height: '160px', background: 'rgba(15,23,42,0.5)', borderRadius: '12px', border: '1px solid var(--border)', padding: '8px', overflow: 'hidden' }}>
      <svg viewBox={`-5 -5 ${w + 10} ${h + 10}`} style={{ width: '100%', height: '100%' }}>
        {/* 价格线 */}
        <path d={pricePath} fill="none" stroke="rgba(148,163,184,0.3)" strokeWidth="0.5" />
        {/* 慢线 */}
        <path d={slowPath} fill="none" stroke="#8b5cf6" strokeWidth="1.5" opacity="0.8" />
        {/* 快线 */}
        <path d={fastPath} fill="none" stroke="#3b82f6" strokeWidth="1.5" opacity="0.8" />
        {/* 交叉点 */}
        {crosses.map((c, i) => {
          const { x, y } = toXY(c.idx, data[c.idx]);
          return (
            <circle key={i} cx={x} cy={y} r="2.5" fill={c.type === 'buy' ? '#22c55e' : '#ef4444'} stroke="#fff" strokeWidth="0.5" />
          );
        })}
      </svg>
      {/* 图例 */}
      <div style={{ position: 'absolute', bottom: '8px', left: '12px', display: 'flex', gap: '12px', fontSize: '10px' }}>
        <span style={{ color: '#3b82f6' }}>━ 快线({fastP})</span>
        <span style={{ color: '#8b5cf6' }}>━ 慢线({slowP})</span>
        <span><span style={{ color: '#22c55e' }}>●</span> 买入</span>
        <span><span style={{ color: '#ef4444' }}>●</span> 卖出</span>
      </div>
    </div>
  );
}

// ===== 参数配置组件 =====
function ParamField({ def, value, onChange, autoPrice }) {
  const v = value ?? 0;
  const displayValue = def.type === 'percent' ? (v * 100).toFixed(1) : v;

  return (
    <div style={{ marginBottom: '16px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
        <label style={{ fontSize: '13px', color: 'var(--text-secondary)', fontWeight: 500 }}>{def.label}</label>
        <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
          <input
            type="number"
            value={displayValue}
            onChange={e => {
              const v = parseFloat(e.target.value) || 0;
              onChange(def.type === 'percent' ? v / 100 : v);
            }}
            style={{
              width: '80px', padding: '4px 8px', borderRadius: '6px',
              border: '1px solid var(--border)', background: 'var(--surface)',
              color: 'var(--text-primary)', fontSize: '13px', fontFamily: 'monospace',
              textAlign: 'right',
            }}
          />
          <span style={{ fontSize: '12px', color: 'var(--text-muted)', width: '30px' }}>{def.unit}</span>
        </div>
      </div>
      {def.type === 'slider' && (
        <input
          type="range"
          min={def.min}
          max={def.max}
          step={def.step}
          value={value}
          onChange={e => onChange(parseFloat(e.target.value))}
          style={{ width: '100%', accentColor: 'var(--primary-color)' }}
        />
      )}
      {def.type === 'price' && (
        <button
          onClick={() => onChange(autoPrice || 0)}
          style={{
            padding: '4px 10px', borderRadius: '6px', border: '1px solid var(--border)',
            background: 'rgba(59,130,246,0.1)', color: 'var(--primary-color)',
            fontSize: '11px', cursor: 'pointer', marginTop: '4px',
          }}
        >📍 使用当前价格</button>
      )}
      <p style={{ fontSize: '11px', color: 'var(--text-muted)', margin: '4px 0 0' }}>{def.desc}</p>
    </div>
  );
}

// ===== 策略配置表单 =====
function StrategyConfigForm({ template, currentPrice, onSubmit, onCancel }) {
  const [name, setName] = useState(template.name + ' - ' + new Date().toLocaleDateString('zh-CN'));
  const [symbol, setSymbol] = useState('BTCUSDT');
  const [params, setParams] = useState({ ...template.defaultParams });
  const [presetIdx, setPresetIdx] = useState(-1);

  const setParam = useCallback((key, val) => {
    setParams(prev => ({ ...prev, [key]: val }));
    setPresetIdx(-1);
  }, []);

  const applyPreset = (idx) => {
    setPresetIdx(idx);
    setParams(prev => ({ ...prev, ...template.presets[idx].params }));
  };

  // 如果模板有 base_price=0，自动用当前价格
  useEffect(() => {
    if (template.type === 'grid_strategy' && params.base_price === 0 && currentPrice > 0) {
      setParams(prev => ({ ...prev, base_price: currentPrice }));
    }
  }, [currentPrice]);

  const handleSubmit = () => {
    if (!name) return;
    onSubmit({ name, type: template.type, symbol, params });
  };

  return (
    <div>
      {/* 策略说明卡片 */}
      <div style={{
        padding: '16px', borderRadius: '12px',
        background: `${template.color}10`,
        border: `1px solid ${template.color}30`,
        marginBottom: '20px',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '10px' }}>
          <span style={{ fontSize: '28px' }}>{template.icon}</span>
          <div>
            <h3 style={{ fontSize: '16px', fontWeight: 700, margin: '0 0 2px', color: template.color }}>{template.name}</h3>
            <p style={{ fontSize: '12px', color: 'var(--text-muted)', margin: 0 }}>{template.desc}</p>
          </div>
        </div>
        <div style={{ display: 'flex', gap: '8px', marginBottom: '10px' }}>
          <span style={{ padding: '2px 8px', borderRadius: '4px', fontSize: '11px', background: 'rgba(34,197,94,0.15)', color: 'var(--success-color)' }}>{template.difficulty}</span>
          <span style={{ padding: '2px 8px', borderRadius: '4px', fontSize: '11px', background: 'rgba(59,130,246,0.15)', color: 'var(--primary-color)' }}>{template.market}</span>
          <span style={{ padding: '2px 8px', borderRadius: '4px', fontSize: '11px', background: 'rgba(245,158,11,0.15)', color: '#f59e0b' }}>{template.risk}</span>
        </div>
        <div style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
          {template.howItWorks.map((step, i) => (
            <div key={i} style={{ display: 'flex', gap: '6px', marginBottom: '3px' }}>
              <span style={{ color: template.color, fontWeight: 700 }}>{i + 1}.</span>
              <span>{step}</span>
            </div>
          ))}
        </div>
      </div>

      {/* 可视化预览 */}
      <div style={{ marginBottom: '20px' }}>
        <label style={{ fontSize: '13px', color: 'var(--text-secondary)', fontWeight: 500, marginBottom: '8px', display: 'block' }}>策略效果预览</label>
        {template.type === 'grid_strategy' && <GridStrategyVisual params={params} currentPrice={currentPrice} />}
        {template.type === 'ma_strategy' && <MAStrategyVisual params={params} />}
      </div>

      {/* 快捷预设 */}
      {template.presets && (
        <div style={{ marginBottom: '20px' }}>
          <label style={{ fontSize: '13px', color: 'var(--text-secondary)', fontWeight: 500, marginBottom: '8px', display: 'block' }}>快捷配置</label>
          <div style={{ display: 'flex', gap: '8px' }}>
            {template.presets.map((p, i) => (
              <button
                key={i}
                onClick={() => applyPreset(i)}
                style={{
                  flex: 1, padding: '8px', borderRadius: '8px',
                  border: presetIdx === i ? `2px solid ${template.color}` : '1px solid var(--border)',
                  background: presetIdx === i ? `${template.color}15` : 'var(--surface)',
                  color: presetIdx === i ? template.color : 'var(--text-secondary)',
                  fontSize: '12px', fontWeight: 600, cursor: 'pointer',
                  transition: 'all 0.2s',
                }}
              >{p.name}</button>
            ))}
          </div>
        </div>
      )}

      {/* 交易对选择 */}
      <div style={{ marginBottom: '16px' }}>
        <label style={{ fontSize: '13px', color: 'var(--text-secondary)', fontWeight: 500, marginBottom: '6px', display: 'block' }}>交易币种</label>
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          {[
            { sym: 'BTCUSDT', icon: '₿', name: 'BTC' },
            { sym: 'ETHUSDT', icon: 'Ξ', name: 'ETH' },
            { sym: 'SOLUSDT', icon: '◎', name: 'SOL' },
            { sym: 'BNBUSDT', icon: '◆', name: 'BNB' },
          ].map(({ sym, icon, name }) => (
            <button
              key={sym}
              onClick={() => setSymbol(sym)}
              style={{
                padding: '8px 16px', borderRadius: '8px',
                border: symbol === sym ? '2px solid var(--primary-color)' : '1px solid var(--border)',
                background: symbol === sym ? 'rgba(59,130,246,0.15)' : 'var(--surface)',
                color: symbol === sym ? 'var(--primary-color)' : 'var(--text-secondary)',
                fontSize: '13px', fontWeight: 600, cursor: 'pointer',
                display: 'flex', alignItems: 'center', gap: '6px',
              }}
            >{icon} {name}</button>
          ))}
        </div>
      </div>

      {/* 策略名称 */}
      <div style={{ marginBottom: '16px' }}>
        <label style={{ fontSize: '13px', color: 'var(--text-secondary)', fontWeight: 500, marginBottom: '6px', display: 'block' }}>策略名称</label>
        <input
          value={name}
          onChange={e => setName(e.target.value)}
          placeholder="给策略起个名字"
          style={{
            width: '100%', padding: '10px 14px', borderRadius: '8px',
            border: '1px solid var(--border)', background: 'var(--surface)',
            color: 'var(--text-primary)', fontSize: '14px', boxSizing: 'border-box',
          }}
        />
      </div>

      {/* 参数配置 */}
      <div style={{
        padding: '16px', borderRadius: '12px',
        background: 'var(--surface)', border: '1px solid var(--border)',
        marginBottom: '20px',
      }}>
        <h4 style={{ fontSize: '13px', fontWeight: 600, margin: '0 0 12px', color: 'var(--text-secondary)' }}>参数设置</h4>
        {template.paramDefs.map(def => (
          <ParamField
            key={def.key}
            def={def}
            value={params[def.key]}
            onChange={val => setParam(def.key, val)}
            autoPrice={currentPrice}
          />
        ))}
      </div>

      {/* 操作按钮 */}
      <div style={{ display: 'flex', gap: '10px' }}>
        <button onClick={onCancel} style={{
          flex: 1, padding: '12px', borderRadius: '8px',
          border: '1px solid var(--border)', background: 'transparent',
          color: 'var(--text-secondary)', fontSize: '14px', cursor: 'pointer',
        }}>取消</button>
        <button onClick={handleSubmit} style={{
          flex: 2, padding: '12px', borderRadius: '8px', border: 'none',
          background: template.color, color: '#fff',
          fontSize: '14px', fontWeight: 600, cursor: 'pointer',
        }}>创建并启动</button>
      </div>
    </div>
  );
}

// ===== 运行中策略手动调节面板 =====
function StrategyAdjustPanel({ strategy, template, currentPrice, onSaved, onCancelled }) {
  const [params, setParams] = useState({ ...(strategy.params || {}) });
  const [symbol, setSymbol] = useState(strategy.symbol);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState('');

  const setParam = (key, val) => {
    setParams(prev => ({ ...prev, [key]: val }));
  };

  const handleSave = async () => {
    setSaving(true);
    setMsg('');
    try {
      await strategyApi.updateStrategyConfig(strategy.id, {
        name: strategy.name,
        type: strategy.type,
        symbol,
        params,
      });
      setMsg('✅ 参数已保存，新参数将即时生效');
      onSaved();
    } catch (e) {
      setMsg('保存失败: ' + (e.response?.data?.detail || e.message));
    }
    setSaving(false);
  };

  // 获取模板中的参数定义
  const paramDefs = template?.paramDefs || [];

  return (
    <div style={{
      background: 'var(--card-bg)', borderRadius: '14px',
      border: `2px solid ${template?.color || 'var(--primary-color)'}`,
      padding: '20px', position: 'relative', overflow: 'hidden',
    }}>
      <div style={{ position: 'absolute', top: 0, left: 0, right: 0, height: '3px', background: template?.color || 'var(--primary-color)' }} />

      {/* 标题 */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <span style={{ fontSize: '24px' }}>{template?.icon || '⚙️'}</span>
          <div>
            <h3 style={{ fontSize: '16px', fontWeight: 700, margin: '0 0 2px' }}>{strategy.name}</h3>
            <span style={{ fontSize: '12px', color: 'var(--success-color)' }}>● 运行中 — 调节参数</span>
          </div>
        </div>
        <button onClick={onCancelled} style={{
          padding: '6px 12px', borderRadius: '6px', border: '1px solid var(--border)',
          background: 'transparent', color: 'var(--text-muted)', fontSize: '12px', cursor: 'pointer',
        }}>✕ 关闭</button>
      </div>

      {/* 实时可视化 */}
      <div style={{ marginBottom: '16px' }}>
        <label style={{ fontSize: '12px', color: 'var(--text-muted)', marginBottom: '6px', display: 'block' }}>策略效果（实时）</label>
        {template?.type === 'grid_strategy' && <GridStrategyVisual params={params} currentPrice={currentPrice} />}
        {template?.type === 'ma_strategy' && <MAStrategyVisual params={params} />}
      </div>

      {/* 币种切换 */}
      <div style={{ marginBottom: '16px' }}>
        <label style={{ fontSize: '12px', color: 'var(--text-muted)', marginBottom: '6px', display: 'block' }}>交易币种</label>
        <div style={{ display: 'flex', gap: '6px' }}>
          {[
            { sym: 'BTCUSDT', icon: '₿', name: 'BTC' },
            { sym: 'ETHUSDT', icon: 'Ξ', name: 'ETH' },
            { sym: 'SOLUSDT', icon: '◎', name: 'SOL' },
            { sym: 'BNBUSDT', icon: '◆', name: 'BNB' },
          ].map(({ sym, icon, name }) => (
            <button key={sym} onClick={() => setSymbol(sym)} style={{
              flex: 1, padding: '8px', borderRadius: '8px',
              border: symbol === sym ? '2px solid var(--primary-color)' : '1px solid var(--border)',
              background: symbol === sym ? 'rgba(59,130,246,0.15)' : 'var(--surface)',
              color: symbol === sym ? 'var(--primary-color)' : 'var(--text-secondary)',
              fontSize: '12px', fontWeight: 600, cursor: 'pointer',
            }}>{icon} {name}</button>
          ))}
        </div>
      </div>

      {/* 参数滑块 */}
      <div style={{
        padding: '14px', borderRadius: '10px',
        background: 'var(--surface)', border: '1px solid var(--border)',
        marginBottom: '16px',
      }}>
        <h4 style={{ fontSize: '13px', fontWeight: 600, margin: '0 0 12px', color: 'var(--text-secondary)' }}>手动调节参数</h4>
        {paramDefs.map(def => {
          const val = params[def.key] ?? def.min ?? 0;
          const displayVal = def.type === 'percent' ? (val * 100).toFixed(1) : (typeof val === 'number' && val < 10 ? val.toFixed(3) : val);
          return (
            <div key={def.key} style={{ marginBottom: '14px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '4px' }}>
                <label style={{ fontSize: '13px', color: 'var(--text-secondary)', fontWeight: 500 }}>{def.label}</label>
                <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                  <input
                    type="number"
                    value={displayVal}
                    onChange={e => {
                      const v = parseFloat(e.target.value) || 0;
                      setParam(def.key, def.type === 'percent' ? v / 100 : v);
                    }}
                    style={{
                      width: '70px', padding: '4px 8px', borderRadius: '6px',
                      border: '1px solid var(--border)', background: 'var(--card-bg)',
                      color: 'var(--text-primary)', fontSize: '13px', fontFamily: 'monospace',
                      textAlign: 'right',
                    }}
                  />
                  <span style={{ fontSize: '11px', color: 'var(--text-muted)', width: '28px' }}>{def.unit}</span>
                </div>
              </div>
              {def.type === 'slider' && (
                <input
                  type="range"
                  min={def.min}
                  max={def.max}
                  step={def.step}
                  value={val}
                  onChange={e => setParam(def.key, parseFloat(e.target.value))}
                  style={{ width: '100%', accentColor: template?.color || 'var(--primary-color)' }}
                />
              )}
              {def.type === 'price' && (
                <button
                  onClick={() => setParam(def.key, currentPrice || 0)}
                  style={{
                    padding: '3px 8px', borderRadius: '4px', border: '1px solid var(--border)',
                    background: 'rgba(59,130,246,0.1)', color: 'var(--primary-color)',
                    fontSize: '10px', cursor: 'pointer', marginTop: '2px',
                  }}
                >📍 当前价格</button>
              )}
            </div>
          );
        })}
      </div>

      {/* 快捷预设 */}
      {template?.presets && (
        <div style={{ marginBottom: '16px' }}>
          <label style={{ fontSize: '12px', color: 'var(--text-muted)', marginBottom: '6px', display: 'block' }}>快捷切换</label>
          <div style={{ display: 'flex', gap: '6px' }}>
            {template.presets.map((p, i) => (
              <button key={i} onClick={() => setParams(prev => ({ ...prev, ...p.params }))} style={{
                flex: 1, padding: '6px', borderRadius: '6px',
                border: '1px solid var(--border)', background: 'var(--surface)',
                color: 'var(--text-secondary)', fontSize: '11px', fontWeight: 600, cursor: 'pointer',
              }}>{p.name}</button>
            ))}
          </div>
        </div>
      )}

      {/* 提示消息 */}
      {msg && (
        <div style={{
          padding: '8px 12px', borderRadius: '8px', marginBottom: '12px',
          background: 'rgba(34,197,94,0.1)', border: '1px solid rgba(34,197,94,0.3)',
          color: 'var(--success-color)', fontSize: '12px', textAlign: 'center',
        }}>{msg}</div>
      )}

      {/* 操作按钮 */}
      <div style={{ display: 'flex', gap: '8px' }}>
        <button onClick={onCancelled} style={{
          flex: 1, padding: '10px', borderRadius: '8px',
          border: '1px solid var(--border)', background: 'transparent',
          color: 'var(--text-secondary)', fontSize: '13px', cursor: 'pointer',
        }}>取消</button>
        <button onClick={handleSave} disabled={saving} style={{
          flex: 2, padding: '10px', borderRadius: '8px', border: 'none',
          background: template?.color || 'var(--primary-color)',
          color: '#fff', fontSize: '13px', fontWeight: 600,
          cursor: saving ? 'not-allowed' : 'pointer',
          opacity: saving ? 0.7 : 1,
        }}>{saving ? '保存中...' : '💾 保存参数'}</button>
      </div>
    </div>
  );
}

// ===== 主页面 =====
export default function StrategyPage() {
  const [strategies, setStrategies] = useState([]);
  const [showCreate, setShowCreate] = useState(false);
  const [selectedTemplate, setSelectedTemplate] = useState(null);
  const [selectedStrategy, setSelectedStrategy] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [currentPrices, setCurrentPrices] = useState({});
  const [adjustingStrategy, setAdjustingStrategy] = useState(null);
  const pollRef = useRef(null);

  useEffect(() => {
    loadStrategies();
    fetchCurrentPrices();
    pollRef.current = setInterval(() => {
      loadStrategies();
      fetchCurrentPrices();
    }, 5000);
    return () => clearInterval(pollRef.current);
  }, []);

  const loadStrategies = async () => {
    try {
      const res = await strategyApi.listStrategies();
      setStrategies(Array.isArray(res) ? res : []);
    } catch (e) { console.error('loadStrategies:', e); }
    setLoading(false);
  };

  const fetchCurrentPrices = async () => {
    try {
      const symbols = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT'];
      const prices = {};
      for (const sym of symbols) {
        try {
          const res = await fetch(`/api/v1/market/price?symbol=${sym.replace('USDT', '-USDT')}`);
          const data = await res.json();
          if (data.price) prices[sym] = parseFloat(data.price);
        } catch {}
      }
      setCurrentPrices(prices);
    } catch {}
  };

  const handleCreate = async (config) => {
    setSubmitting(true);
    try {
      await strategyApi.createStrategy(config);
      // 立即启动
      const sid = `${config.type}_${config.symbol}`;
      await strategyApi.startStrategy(sid);
      setShowCreate(false);
      setSelectedTemplate(null);
      loadStrategies();
    } catch (e) {
      alert('创建失败: ' + (e.response?.data?.detail || e.message));
    }
    setSubmitting(false);
  };

  const toggleStrategy = async (id) => {
    const s = strategies.find(s => s.id === id);
    try {
      if (s.status === 'running') await strategyApi.stopStrategy(id);
      else await strategyApi.startStrategy(id);
      loadStrategies();
    } catch (e) { alert('操作失败: ' + (e.response?.data?.detail || e.message)); }
  };

  const deleteStrategy = async (id) => {
    if (!confirm('确定删除该策略？')) return;
    try { await strategyApi.deleteStrategy(id); loadStrategies(); setSelectedStrategy(null); }
    catch (e) { alert('删除失败: ' + (e.response?.data?.detail || e.message)); }
  };

  const runningCount = strategies.filter(s => s.status === 'running').length;
  const totalPnl = strategies.reduce((sum, s) => sum + (s.pnl || 0), 0);

  return (
    <>
      <Head><title>策略管理 - 道量化</title></Head>
      <Layout>
        <div style={{ maxWidth: '1200px', margin: '0 auto' }}>
          {/* Header */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '24px' }}>
            <div>
              <h1 style={{ fontSize: '22px', fontWeight: 700, margin: '0 0 4px', color: 'var(--text-primary)' }}>策略中心</h1>
              <p style={{ fontSize: '13px', color: 'var(--text-muted)', margin: 0 }}>
                选择策略模板，3步即可创建 · 运行中 {runningCount} 个
              </p>
            </div>
            <button
              onClick={() => setShowCreate(true)}
              style={{
                padding: '12px 24px', borderRadius: '10px', border: 'none',
                background: 'linear-gradient(135deg, #3b82f6, #8b5cf6)',
                color: '#fff', fontSize: '14px', fontWeight: 600, cursor: 'pointer',
                boxShadow: '0 4px 12px rgba(59,130,246,0.3)',
              }}
            >+ 创建策略</button>
          </div>

          {/* Stats */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '12px', marginBottom: '24px' }}>
            <StatCard label="策略总数" value={strategies.length} icon="📋" />
            <StatCard label="运行中" value={runningCount} icon="🟢" color="var(--success-color)" />
            <StatCard label="总盈亏" value={`$${totalPnl.toFixed(2)}`} icon="💰" color={totalPnl >= 0 ? 'var(--success-color)' : 'var(--danger-color)'} />
          </div>

          {/* Strategy List */}
          {loading ? (
            <div style={{ textAlign: 'center', padding: '4rem', color: 'var(--text-muted)' }}>加载中...</div>
          ) : strategies.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-muted)' }}>
              <p style={{ fontSize: '56px', marginBottom: '16px' }}>🤖</p>
              <p style={{ fontSize: '16px', marginBottom: '8px', color: 'var(--text-secondary)' }}>还没有策略</p>
              <p style={{ fontSize: '13px', marginBottom: '20px' }}>选择一个策略模板，只需几步就能开始</p>
              <button onClick={() => setShowCreate(true)} style={{
                padding: '12px 24px', borderRadius: '10px', border: 'none',
                background: 'var(--primary-color)', color: '#fff',
                fontSize: '14px', cursor: 'pointer',
              }}>开始创建</button>
            </div>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(360px, 1fr))', gap: '16px', marginBottom: '28px' }}>
              {strategies.map(s => {
                const tmpl = STRATEGY_TEMPLATES.find(t => t.type === s.type);
                const cp = currentPrices[s.symbol] || 0;

                // 调节模式
                if (adjustingStrategy === s.id) {
                  return (
                    <StrategyAdjustPanel
                      key={s.id}
                      strategy={s}
                      template={tmpl}
                      currentPrice={cp}
                      onSaved={() => { setAdjustingStrategy(null); loadStrategies(); }}
                      onCancelled={() => setAdjustingStrategy(null)}
                    />
                  );
                }

                return (
                  <div key={s.id} style={{
                    background: 'var(--card-bg)', borderRadius: '14px',
                    border: `1px solid ${s.status === 'running' ? 'rgba(34,197,94,0.3)' : 'var(--border)'}`,
                    padding: '20px', position: 'relative', overflow: 'hidden',
                    transition: 'border-color 0.3s',
                  }}>
                    <div style={{ position: 'absolute', top: 0, left: 0, right: 0, height: '3px', background: s.status === 'running' ? 'var(--success-color)' : 'var(--text-muted)' }} />
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '14px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                        <span style={{ fontSize: '28px' }}>{tmpl?.icon || '⚙️'}</span>
                        <div>
                          <h3 style={{ fontSize: '16px', fontWeight: 600, margin: '0 0 2px' }}>{s.name}</h3>
                          <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>{tmpl?.name || s.type} · {s.symbol}</span>
                        </div>
                      </div>
                      <span style={{
                        padding: '4px 10px', borderRadius: '12px', fontSize: '12px', fontWeight: 500,
                        background: s.status === 'running' ? 'rgba(34,197,94,0.15)' : 'rgba(156,163,175,0.15)',
                        color: s.status === 'running' ? 'var(--success-color)' : 'var(--text-muted)',
                      }}>
                        {s.status === 'running' ? '● 运行中' : '○ 已停止'}
                      </span>
                    </div>

                    {/* 快速参数预览 */}
                    <div style={{ display: 'flex', gap: '8px', marginBottom: '14px', flexWrap: 'wrap' }}>
                      {Object.entries(s.params || {}).slice(0, 4).map(([k, v]) => (
                        <span key={k} style={{
                          padding: '3px 8px', borderRadius: '4px', fontSize: '11px',
                          background: 'var(--surface)', color: 'var(--text-secondary)',
                          fontFamily: 'monospace',
                        }}>
                          {k}: {typeof v === 'number' && v < 1 ? (v * 100).toFixed(1) + '%' : v}
                        </span>
                      ))}
                    </div>

                    {/* PnL */}
                    <div style={{
                      padding: '10px 14px', borderRadius: '8px',
                      background: (s.pnl || 0) >= 0 ? 'rgba(34,197,94,0.08)' : 'rgba(239,68,68,0.08)',
                      marginBottom: '14px', display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                    }}>
                      <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>盈亏</span>
                      <span style={{ fontSize: '16px', fontWeight: 700, fontFamily: 'monospace', color: (s.pnl || 0) >= 0 ? 'var(--success-color)' : 'var(--danger-color)' }}>
                        ${(s.pnl || 0).toFixed(2)}
                      </span>
                    </div>

                    {/* Actions */}
                    <div style={{ display: 'flex', gap: '8px' }}>
                      <button onClick={() => toggleStrategy(s.id)} style={{
                        flex: 1, padding: '10px', borderRadius: '8px', border: 'none',
                        background: s.status === 'running' ? 'rgba(239,68,68,0.15)' : 'rgba(34,197,94,0.15)',
                        color: s.status === 'running' ? 'var(--danger-color)' : 'var(--success-color)',
                        fontSize: '13px', fontWeight: 600, cursor: 'pointer',
                      }}>
                        {s.status === 'running' ? '⏹ 停止' : '▶ 启动'}
                      </button>
                      {s.status === 'running' && (
                        <button onClick={() => setAdjustingStrategy(s.id)} style={{
                          padding: '10px 14px', borderRadius: '8px',
                          border: '1px solid var(--primary-color)', background: 'rgba(59,130,246,0.1)',
                          color: 'var(--primary-color)', fontSize: '13px', cursor: 'pointer',
                        }}>手动调节</button>
                      )}
                      <button onClick={() => setSelectedStrategy(s)} style={{
                        padding: '10px 14px', borderRadius: '8px',
                        border: '1px solid var(--border)', background: 'transparent',
                        color: 'var(--text-secondary)', fontSize: '13px', cursor: 'pointer',
                      }}>详情</button>
                      <button onClick={() => deleteStrategy(s.id)} style={{
                        padding: '10px 14px', borderRadius: '8px',
                        border: '1px solid var(--border)', background: 'transparent',
                        color: 'var(--text-muted)', fontSize: '13px', cursor: 'pointer',
                      }}>🗑</button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* 创建策略弹窗 */}
        {showCreate && (
          <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.6)', display: 'flex', justifyContent: 'center', alignItems: 'center', zIndex: 100, backdropFilter: 'blur(4px)' }} onClick={() => { setShowCreate(false); setSelectedTemplate(null); }}>
            <div style={{
              background: 'var(--card-bg)', borderRadius: '16px',
              border: '1px solid var(--border)', padding: '24px',
              width: '95%', maxWidth: '560px', maxHeight: '90vh', overflowY: 'auto',
            }} onClick={e => e.stopPropagation()}>
              <h2 style={{ fontSize: '18px', fontWeight: 700, marginBottom: '20px', color: 'var(--text-primary)' }}>
                选择策略类型
              </h2>

              {!selectedTemplate ? (
                <div style={{ display: 'grid', gap: '12px' }}>
                  {STRATEGY_TEMPLATES.map(tmpl => (
                    <div
                      key={tmpl.id}
                      onClick={() => setSelectedTemplate(tmpl)}
                      style={{
                        padding: '20px', borderRadius: '12px',
                        border: `1px solid ${tmpl.color}30`,
                        cursor: 'pointer', transition: 'all 0.2s',
                        background: `${tmpl.color}08`,
                      }}
                      onMouseEnter={e => { e.currentTarget.style.borderColor = tmpl.color; e.currentTarget.style.background = `${tmpl.color}15`; }}
                      onMouseLeave={e => { e.currentTarget.style.borderColor = `${tmpl.color}30`; e.currentTarget.style.background = `${tmpl.color}08`; }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
                        <span style={{ fontSize: '36px' }}>{tmpl.icon}</span>
                        <div style={{ flex: 1 }}>
                          <h3 style={{ fontSize: '17px', fontWeight: 700, margin: '0 0 4px', color: tmpl.color }}>{tmpl.name}</h3>
                          <p style={{ fontSize: '13px', color: 'var(--text-muted)', margin: '0 0 8px' }}>{tmpl.desc}</p>
                          <div style={{ display: 'flex', gap: '8px' }}>
                            <span style={{ padding: '2px 8px', borderRadius: '4px', fontSize: '11px', background: 'rgba(34,197,94,0.15)', color: 'var(--success-color)' }}>{tmpl.difficulty}</span>
                            <span style={{ padding: '2px 8px', borderRadius: '4px', fontSize: '11px', background: 'rgba(59,130,246,0.15)', color: 'var(--primary-color)' }}>{tmpl.market}</span>
                            <span style={{ padding: '2px 8px', borderRadius: '4px', fontSize: '11px', background: 'rgba(245,158,11,0.15)', color: '#f59e0b' }}>{tmpl.risk}</span>
                          </div>
                        </div>
                        <span style={{ fontSize: '20px', color: 'var(--text-muted)' }}>→</span>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <StrategyConfigForm
                  template={selectedTemplate}
                  currentPrice={currentPrices[selectedTemplate.type === 'grid_strategy' ? 'ETHUSDT' : 'BTCUSDT'] || 0}
                  onSubmit={handleCreate}
                  onCancel={() => { setShowCreate(false); setSelectedTemplate(null); }}
                />
              )}
            </div>
          </div>
        )}

        {/* 详情弹窗 */}
        {selectedStrategy && (
          <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.6)', display: 'flex', justifyContent: 'center', alignItems: 'center', zIndex: 100, backdropFilter: 'blur(4px)' }} onClick={() => setSelectedStrategy(null)}>
            <div style={{
              background: 'var(--card-bg)', borderRadius: '16px',
              border: '1px solid var(--border)', padding: '24px',
              width: '90%', maxWidth: '500px',
            }} onClick={e => e.stopPropagation()}>
              <h2 style={{ fontSize: '18px', fontWeight: 700, marginBottom: '16px' }}>{selectedStrategy.name}</h2>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px', marginBottom: '16px' }}>
                <DetailItem label="类型" value={selectedStrategy.type} />
                <DetailItem label="交易对" value={selectedStrategy.symbol} />
                <DetailItem label="状态" value={selectedStrategy.status === 'running' ? '运行中' : '已停止'} />
                <DetailItem label="创建时间" value={new Date(selectedStrategy.created_at).toLocaleString('zh-CN')} />
              </div>

              <div style={{ marginBottom: '16px' }}>
                <h4 style={{ fontSize: '13px', fontWeight: 600, marginBottom: '8px', color: 'var(--text-secondary)' }}>策略参数</h4>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
                  {Object.entries(selectedStrategy.params || {}).map(([k, v]) => (
                    <span key={k} style={{
                      padding: '4px 10px', borderRadius: '6px', fontSize: '12px',
                      background: 'var(--surface)', color: 'var(--text-secondary)',
                      fontFamily: 'monospace',
                    }}>
                      {k}: {typeof v === 'number' && v < 1 ? (v * 100).toFixed(1) + '%' : v}
                    </span>
                  ))}
                </div>
              </div>

              <div style={{ display: 'flex', gap: '8px' }}>
                <button onClick={() => { toggleStrategy(selectedStrategy.id); setSelectedStrategy(null); }} style={{
                  flex: 1, padding: '10px', borderRadius: '8px', border: 'none',
                  background: selectedStrategy.status === 'running' ? 'rgba(239,68,68,0.15)' : 'rgba(34,197,94,0.15)',
                  color: selectedStrategy.status === 'running' ? 'var(--danger-color)' : 'var(--success-color)',
                  fontSize: '14px', fontWeight: 600, cursor: 'pointer',
                }}>
                  {selectedStrategy.status === 'running' ? '停止策略' : '启动策略'}
                </button>
                <button onClick={() => setSelectedStrategy(null)} style={{
                  flex: 1, padding: '10px', borderRadius: '8px',
                  border: '1px solid var(--border)', background: 'transparent',
                  color: 'var(--text-secondary)', fontSize: '14px', cursor: 'pointer',
                }}>关闭</button>
              </div>
            </div>
          </div>
        )}
      </Layout>
    </>
  );
}

function StatCard({ label, value, icon, color }) {
  return (
    <div style={{
      background: 'var(--card-bg)', borderRadius: '12px',
      border: '1px solid var(--border)', padding: '16px',
      display: 'flex', alignItems: 'center', gap: '14px',
    }}>
      <span style={{ fontSize: '24px' }}>{icon}</span>
      <div>
        <p style={{ fontSize: '12px', color: 'var(--text-muted)', margin: '0 0 2px' }}>{label}</p>
        <p style={{ fontSize: '22px', fontWeight: 700, margin: 0, fontFamily: 'monospace', color: color || 'var(--text-primary)' }}>{value}</p>
      </div>
    </div>
  );
}

function DetailItem({ label, value }) {
  return (
    <div style={{
      background: 'var(--surface)', borderRadius: '8px', padding: '10px',
    }}>
      <p style={{ fontSize: '11px', color: 'var(--text-muted)', margin: '0 0 4px' }}>{label}</p>
      <p style={{ fontSize: '14px', fontWeight: 500, margin: 0, color: 'var(--text-primary)' }}>{value}</p>
    </div>
  );
}
