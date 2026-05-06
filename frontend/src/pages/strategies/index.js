import { useState, useEffect } from 'react';
import Layout from '@/components/Layout';
import { strategyApi, tradingApi } from '@/services/api';

const strategyTemplates = [
  { name: '均线交叉策略', type: 'ma_strategy', desc: '基于短期和长期均线交叉信号', icon: '📈', defaultParams: { fast_period: 10, slow_period: 20, quantity: 0.01 } },
  { name: '网格交易策略', type: 'grid_strategy', desc: '在价格区间内自动低买高卖', icon: '🔲', defaultParams: { grid_size: 10, grid_spacing: 0.01, quantity_per_grid: 0.01 } },
];

export default function StrategyPage() {
  const [strategies, setStrategies] = useState([]);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [selectedTemplate, setSelectedTemplate] = useState(null);
  const [formData, setFormData] = useState({ name: '', symbol: 'BTCUSDT', type: '', params: {} });
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    loadStrategies();
    const interval = setInterval(loadStrategies, 15000);
    return () => clearInterval(interval);
  }, []);

  const loadStrategies = async () => {
    try {
      const res = await strategyApi.listStrategies();
      setStrategies(Array.isArray(res) ? res : []);
    } catch (e) { console.error('loadStrategies:', e); }
    setLoading(false);
  };

  const handleCreate = async () => {
    if (!formData.name || !formData.type || !formData.symbol) return;
    setSubmitting(true);
    try {
      await strategyApi.createStrategy({
        name: formData.name,
        type: formData.type,
        symbol: formData.symbol,
        params: formData.params || strategyTemplates.find(t => t.type === formData.type)?.defaultParams || {},
      });
      setShowCreateModal(false);
      setFormData({ name: '', symbol: 'BTCUSDT', type: '', params: {} });
      setSelectedTemplate(null);
      loadStrategies();
    } catch (e) { alert('创建失败: ' + (e.response?.data?.detail || e.message)); }
    setSubmitting(false);
  };

  const toggleStrategy = async (id) => {
    const s = strategies.find(s => s.id === id);
    try {
      if (s.status === 'running') await strategyApi.stopStrategy(id);
      else await strategyApi.startStrategy(id);
      loadStrategies();
    } catch (e) { console.error(e); }
  };

  const deleteStrategy = async (id) => {
    if (!confirm('确定删除？')) return;
    try { await strategyApi.deleteStrategy(id); loadStrategies(); } catch (e) { console.error(e); }
  };

  const selectTemplate = (t) => {
    setSelectedTemplate(t);
    setFormData({ name: t.name, symbol: 'BTCUSDT', type: t.type, params: { ...t.defaultParams } });
  };

  return (
    <Layout>
      <div style={{ maxWidth: '1200px', margin: '0 auto' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
          <h1 style={{ fontSize: '20px', fontWeight: 600, margin: 0 }}>策略管理</h1>
          <button onClick={() => setShowCreateModal(true)} style={{ padding: '10px 20px', borderRadius: '8px', border: 'none', background: 'var(--primary-color)', color: '#fff', fontSize: '14px', fontWeight: 500, cursor: 'pointer' }}>+ 创建策略</button>
        </div>

        {loading ? <p style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>加载中...</p> : strategies.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '4rem', color: 'var(--text-muted)' }}>
            <p style={{ fontSize: '48px', marginBottom: '16px' }}>🤖</p>
            <p>还没有策略，点击上方按钮创建</p>
          </div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(340px, 1fr))', gap: '16px', marginBottom: '28px' }}>
            {strategies.map(s => (
              <div key={s.id} style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '20px', position: 'relative', overflow: 'hidden' }}>
                <div style={{ position: 'absolute', top: 0, left: 0, right: 0, height: '3px', background: s.status === 'running' ? 'var(--success-color)' : 'var(--text-muted)' }} />
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '12px' }}>
                  <div>
                    <h3 style={{ fontSize: '16px', fontWeight: 600, margin: 0 }}>{s.name}</h3>
                    <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>{s.type} · {s.symbol}</span>
                  </div>
                  <span style={{ padding: '4px 10px', borderRadius: '12px', fontSize: '12px', fontWeight: 500, background: s.status === 'running' ? 'rgba(34,197,94,0.15)' : 'rgba(156,163,175,0.15)', color: s.status === 'running' ? 'var(--success-color)' : 'var(--text-muted)' }}>
                    {s.status === 'running' ? '运行中' : '已停止'}
                  </span>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '8px', marginBottom: '16px' }}>
                  <div style={{ background: 'var(--surface)', borderRadius: '8px', padding: '10px' }}>
                    <p style={{ fontSize: '11px', color: 'var(--text-muted)', margin: '0 0 4px' }}>盈亏</p>
                    <p style={{ fontSize: '14px', fontWeight: 600, color: s.pnl >= 0 ? 'var(--success-color)' : 'var(--danger-color)', margin: 0, fontFamily: 'monospace' }}>${s.pnl?.toFixed(2) || '0.00'}</p>
                  </div>
                  <div style={{ background: 'var(--surface)', borderRadius: '8px', padding: '10px' }}>
                    <p style={{ fontSize: '11px', color: 'var(--text-muted)', margin: '0 0 4px' }}>创建时间</p>
                    <p style={{ fontSize: '12px', margin: 0, fontFamily: 'monospace' }}>{s.created_at ? new Date(s.created_at).toLocaleDateString() : '--'}</p>
                  </div>
                  <div style={{ background: 'var(--surface)', borderRadius: '8px', padding: '10px' }}>
                    <p style={{ fontSize: '11px', color: 'var(--text-muted)', margin: '0 0 4px' }}>参数</p>
                    <p style={{ fontSize: '12px', margin: 0, fontFamily: 'monospace' }}>{Object.keys(s.params || {}).length} 个</p>
                  </div>
                </div>
                <div style={{ display: 'flex', gap: '8px' }}>
                  <button onClick={() => toggleStrategy(s.id)} style={{ flex: 1, padding: '8px', borderRadius: '8px', border: '1px solid var(--border)', background: s.status === 'running' ? 'rgba(239,68,68,0.1)' : 'rgba(34,197,94,0.1)', color: s.status === 'running' ? 'var(--danger-color)' : 'var(--success-color)', fontSize: '13px', fontWeight: 500, cursor: 'pointer' }}>
                    {s.status === 'running' ? '停止' : '启动'}
                  </button>
                  <button onClick={() => deleteStrategy(s.id)} style={{ padding: '8px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'transparent', color: 'var(--text-muted)', fontSize: '13px', cursor: 'pointer' }}>删除</button>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Create Modal */}
        {showCreateModal && (
          <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.5)', display: 'flex', justifyContent: 'center', alignItems: 'center', zIndex: 100 }} onClick={() => setShowCreateModal(false)}>
            <div style={{ background: 'var(--card-bg)', borderRadius: '16px', border: '1px solid var(--border)', padding: '24px', width: '90%', maxWidth: '500px', maxHeight: '80vh', overflowY: 'auto' }} onClick={e => e.stopPropagation()}>
              <h2 style={{ fontSize: '18px', fontWeight: 600, marginBottom: '16px' }}>创建策略</h2>

              {!selectedTemplate ? (
                <div style={{ display: 'grid', gap: '12px', marginBottom: '16px' }}>
                  {strategyTemplates.map(t => (
                    <div key={t.type} onClick={() => selectTemplate(t)} style={{ padding: '16px', borderRadius: '12px', border: '1px solid var(--border)', cursor: 'pointer', transition: 'all 0.2s' }}
                      onMouseEnter={e => { e.currentTarget.style.borderColor = 'var(--primary-color)'; e.currentTarget.style.background = 'rgba(59,130,246,0.05)'; }}
                      onMouseLeave={e => { e.currentTarget.style.borderColor = 'var(--border)'; e.currentTarget.style.background = 'transparent'; }}
                    >
                      <div style={{ fontSize: '24px', marginBottom: '8px' }}>{t.icon}</div>
                      <h3 style={{ fontSize: '15px', fontWeight: 600, margin: '0 0 4px' }}>{t.name}</h3>
                      <p style={{ fontSize: '13px', color: 'var(--text-muted)', margin: 0 }}>{t.desc}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <>
                  <div style={{ marginBottom: '12px' }}>
                    <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '4px', display: 'block' }}>策略名称</label>
                    <input value={formData.name} onChange={e => setFormData({...formData, name: e.target.value})} style={{ width: '100%', padding: '10px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', boxSizing: 'border-box' }} />
                  </div>
                  <div style={{ marginBottom: '12px' }}>
                    <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '4px', display: 'block' }}>交易对</label>
                    <select value={formData.symbol} onChange={e => setFormData({...formData, symbol: e.target.value})} style={{ width: '100%', padding: '10px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', boxSizing: 'border-box' }}>
                      {['BTCUSDT','ETHUSDT','BNBUSDT','SOLUSDT','XRPUSDT','DOGEUSDT'].map(s => <option key={s} value={s}>{s}</option>)}
                    </select>
                  </div>
                  <div style={{ marginBottom: '16px' }}>
                    <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '4px', display: 'block' }}>策略参数 (JSON)</label>
                    <textarea value={JSON.stringify(formData.params, null, 2)} onChange={e => { try { setFormData({...formData, params: JSON.parse(e.target.value)}); } catch(x){} }} rows={4} style={{ width: '100%', padding: '10px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '13px', fontFamily: 'monospace', boxSizing: 'border-box' }} />
                  </div>
                  <div style={{ display: 'flex', gap: '8px' }}>
                    <button onClick={() => { setSelectedTemplate(null); setFormData({ name: '', symbol: 'BTCUSDT', type: '', params: {} }); }} style={{ flex: 1, padding: '10px', borderRadius: '8px', border: '1px solid var(--border)', background: 'transparent', color: 'var(--text-secondary)', fontSize: '14px', cursor: 'pointer' }}>返回</button>
                    <button onClick={handleCreate} disabled={submitting} style={{ flex: 2, padding: '10px', borderRadius: '8px', border: 'none', background: 'var(--primary-color)', color: '#fff', fontSize: '14px', fontWeight: 600, cursor: submitting ? 'not-allowed' : 'pointer' }}>{submitting ? '创建中...' : '创建策略'}</button>
                  </div>
                </>
              )}
            </div>
          </div>
        )}
      </div>
    </Layout>
  );
}
