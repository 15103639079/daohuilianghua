import { useState, useEffect } from 'react';
import Head from 'next/head';
import Layout from '@/components/Layout';
import { exchangeApi, userApi } from '@/services/api';
import useAuthStore from '@/store/authStore';

export default function SettingsPage() {
  const { user } = useAuthStore();
  const [activeSection, setActiveSection] = useState('exchange'); // exchange, risk, profile, about

  // Exchange
  const [config, setConfig] = useState(null);
  const [apiKey, setApiKey] = useState('');
  const [apiSecret, setApiSecret] = useState('');
  const [testnet, setTestnet] = useState(true);
  const [exchange, setExchange] = useState('binance');
  const [testing, setTesting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testResult, setTestResult] = useState(null);
  const [message, setMessage] = useState(null);

  // Risk
  const [riskConfig, setRiskConfig] = useState({
    max_position_pct: 30,
    max_daily_loss_pct: 5,
    max_single_loss_pct: 2,
    stop_loss_pct: 5,
    take_profit_pct: 10,
  });

  // Profile
  const [profileForm, setProfileForm] = useState({
    username: '',
    email: '',
    oldPassword: '',
    newPassword: '',
  });

  useEffect(() => {
    loadConfig();
    if (user) {
      setProfileForm(prev => ({
        ...prev,
        username: user.username || '',
        email: user.email || '',
      }));
    }
  }, [user]);

  const loadConfig = async () => {
    try {
      const res = await exchangeApi.getConfig();
      setConfig(res);
      setTestnet(res.testnet);
      setExchange(res.exchange);
    } catch (e) { console.error('loadConfig:', e); }
  };

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const res = await exchangeApi.testConnection({
        exchange,
        api_key: apiKey || undefined,
        api_secret: apiSecret || undefined,
        testnet,
      });
      setTestResult(res);
    } catch (e) {
      setTestResult({ success: false, message: e.message || '连接失败' });
    }
    setTesting(false);
  };

  const handleSave = async () => {
    setSaving(true);
    setMessage(null);
    try {
      await exchangeApi.updateConfig({
        exchange,
        api_key: apiKey,
        api_secret: apiSecret,
        testnet,
      });
      setMessage({ type: 'success', text: '配置已保存，请重启后端服务生效' });
      loadConfig();
    } catch (e) {
      setMessage({ type: 'error', text: '保存失败: ' + (e.response?.data?.detail || e.message) });
    }
    setSaving(false);
  };

  const handleSaveRisk = () => {
    // 保存风控配置到 localStorage
    localStorage.setItem('risk_config', JSON.stringify(riskConfig));
    setMessage({ type: 'success', text: '风控配置已保存' });
  };

  // 加载风控配置
  useEffect(() => {
    const saved = localStorage.getItem('risk_config');
    if (saved) {
      try { setRiskConfig(JSON.parse(saved)); } catch (e) {}
    }
  }, []);

  const sections = [
    { key: 'exchange', label: '交易所配置', icon: '🔑' },
    { key: 'risk', label: '风控设置', icon: '🛡' },
    { key: 'profile', label: '个人信息', icon: '👤' },
    { key: 'about', label: '关于系统', icon: 'ℹ️' },
  ];

  return (
    <>
      <Head><title>系统设置 - 道量化</title></Head>
      <Layout>
        <div style={{ maxWidth: '900px', margin: '0 auto' }}>
          <h1 style={{ fontSize: '20px', fontWeight: 600, marginBottom: '24px' }}>系统设置</h1>

          {/* Section Navigation */}
          <div style={{ display: 'flex', gap: '8px', marginBottom: '24px', flexWrap: 'wrap' }}>
            {sections.map(s => (
              <button key={s.key} onClick={() => setActiveSection(s.key)} style={{
                padding: '10px 16px', borderRadius: '8px',
                border: `1px solid ${activeSection === s.key ? 'var(--primary-color)' : 'var(--border)'}`,
                background: activeSection === s.key ? 'rgba(59,130,246,0.1)' : 'var(--card-bg)',
                color: activeSection === s.key ? 'var(--primary-color)' : 'var(--text-secondary)',
                fontSize: '13px', fontWeight: 500, cursor: 'pointer',
                display: 'flex', alignItems: 'center', gap: '6px',
              }}>
                <span>{s.icon}</span> {s.label}
              </button>
            ))}
          </div>

          {message && (
            <div style={{ padding: '12px 16px', borderRadius: '8px', marginBottom: '16px', background: message.type === 'success' ? 'rgba(34,197,94,0.1)' : 'rgba(239,68,68,0.1)', color: message.type === 'success' ? 'var(--success-color)' : 'var(--danger-color)', border: `1px solid ${message.type === 'success' ? 'rgba(34,197,94,0.3)' : 'rgba(239,68,68,0.3)'}` }}>
              {message.text}
            </div>
          )}

          {/* Exchange Config */}
          {activeSection === 'exchange' && (
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '24px' }}>
              <h2 style={{ fontSize: '16px', fontWeight: 600, marginBottom: '20px' }}>交易所配置</h2>

              <div style={{ marginBottom: '16px' }}>
                <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '6px', display: 'block', fontWeight: 500 }}>交易所</label>
                <select value={exchange} onChange={e => setExchange(e.target.value)} style={{ width: '100%', maxWidth: '300px', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px' }}>
                  <option value="binance">Binance (币安)</option>
                  <option value="okx">OKX</option>
                </select>
                {exchange === 'okx' && (
                  <p style={{ marginTop: '10px', fontSize: '12px', color: 'var(--text-muted)', lineHeight: 1.6, maxWidth: '560px' }}>
                    若测试连接失败：在 <code style={{ fontSize: '11px' }}>backend/.env</code> 增加 <code style={{ fontSize: '11px' }}>OKX_HTTP_PROXY=http://127.0.0.1:7890</code>，保存后重启后端。
                  </p>
                )}
              </div>

              <div style={{ marginBottom: '16px' }}>
                <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '6px', display: 'block', fontWeight: 500 }}>API Key</label>
                <input type="text" value={apiKey} onChange={e => setApiKey(e.target.value)} placeholder={config?.api_key_set ? `当前: ${config.api_key_preview}` : '请输入 API Key'} style={{ width: '100%', maxWidth: '500px', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', fontFamily: 'monospace', boxSizing: 'border-box' }} />
              </div>

              <div style={{ marginBottom: '16px' }}>
                <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '6px', display: 'block', fontWeight: 500 }}>API Secret</label>
                <input type="password" value={apiSecret} onChange={e => setApiSecret(e.target.value)} placeholder="请输入 API Secret" style={{ width: '100%', maxWidth: '500px', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', fontFamily: 'monospace', boxSizing: 'border-box' }} />
              </div>

              <div style={{ marginBottom: '20px', display: 'flex', alignItems: 'center', gap: '12px' }}>
                <label style={{ fontSize: '13px', color: 'var(--text-secondary)', fontWeight: 500 }}>测试网模式</label>
                <button onClick={() => setTestnet(!testnet)} style={{ width: '48px', height: '26px', borderRadius: '13px', border: 'none', background: testnet ? 'var(--success-color)' : 'var(--text-muted)', position: 'relative', cursor: 'pointer', transition: 'background 0.2s' }}>
                  <div style={{ width: '22px', height: '22px', borderRadius: '50%', background: '#fff', position: 'absolute', top: '2px', left: testnet ? '24px' : '2px', transition: 'left 0.2s' }} />
                </button>
                <span style={{ fontSize: '12px', color: testnet ? 'var(--success-color)' : 'var(--text-muted)' }}>{testnet ? '测试网' : '正式网'}</span>
              </div>

              <div style={{ display: 'flex', gap: '12px' }}>
                <button onClick={handleTest} disabled={testing} style={{ padding: '10px 20px', borderRadius: '8px', border: '1px solid var(--border)', background: 'transparent', color: 'var(--text-primary)', fontSize: '14px', fontWeight: 500, cursor: testing ? 'not-allowed' : 'pointer', opacity: testing ? 0.6 : 1 }}>
                  {testing ? '测试中...' : '测试连接'}
                </button>
                <button onClick={handleSave} disabled={saving} style={{ padding: '10px 20px', borderRadius: '8px', border: 'none', background: 'var(--primary-color)', color: '#fff', fontSize: '14px', fontWeight: 500, cursor: saving ? 'not-allowed' : 'pointer', opacity: saving ? 0.6 : 1 }}>
                  {saving ? '保存中...' : '保存配置'}
                </button>
              </div>

              {testResult && (
                <div style={{ marginTop: '16px', padding: '12px 16px', borderRadius: '8px', background: testResult.success ? 'rgba(34,197,94,0.1)' : 'rgba(239,68,68,0.1)', border: `1px solid ${testResult.success ? 'rgba(34,197,94,0.3)' : 'rgba(239,68,68,0.3)'}` }}>
                  <p style={{ margin: '0 0 4px', fontWeight: 600, color: testResult.success ? 'var(--success-color)' : 'var(--danger-color)' }}>
                    {testResult.success ? '连接成功' : '连接失败'}
                  </p>
                  <p style={{ margin: 0, fontSize: '13px', color: 'var(--text-secondary)' }}>{testResult.message}</p>
                  {testResult.balance != null && <p style={{ margin: '4px 0 0', fontSize: '13px', fontFamily: 'monospace' }}>余额: {Number(testResult.balance).toFixed(2)}</p>}
                  {testResult.markets_loaded && <p style={{ margin: '4px 0 0', fontSize: '13px' }}>交易对: {testResult.markets_loaded} 个</p>}
                </div>
              )}
            </div>
          )}

          {/* Risk Config */}
          {activeSection === 'risk' && (
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '24px' }}>
              <h2 style={{ fontSize: '16px', fontWeight: 600, marginBottom: '20px' }}>风控设置</h2>

              <div style={{ display: 'grid', gap: '20px' }}>
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                    <label style={{ fontSize: '13px', color: 'var(--text-secondary)', fontWeight: 500 }}>单仓位最大占比</label>
                    <span style={{ fontSize: '14px', fontWeight: 600, color: 'var(--primary-color)', fontFamily: 'monospace' }}>{riskConfig.max_position_pct}%</span>
                  </div>
                  <input type="range" min="5" max="100" value={riskConfig.max_position_pct} onChange={e => setRiskConfig({...riskConfig, max_position_pct: parseInt(e.target.value)})} style={{ width: '100%' }} />
                  <p style={{ fontSize: '11px', color: 'var(--text-muted)', margin: '4px 0 0' }}>单个持仓占总资产的最大百分比</p>
                </div>

                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                    <label style={{ fontSize: '13px', color: 'var(--text-secondary)', fontWeight: 500 }}>单日最大亏损</label>
                    <span style={{ fontSize: '14px', fontWeight: 600, color: 'var(--danger-color)', fontFamily: 'monospace' }}>{riskConfig.max_daily_loss_pct}%</span>
                  </div>
                  <input type="range" min="1" max="20" value={riskConfig.max_daily_loss_pct} onChange={e => setRiskConfig({...riskConfig, max_daily_loss_pct: parseInt(e.target.value)})} style={{ width: '100%' }} />
                  <p style={{ fontSize: '11px', color: 'var(--text-muted)', margin: '4px 0 0' }}>单日亏损占总资产的百分比，超过后自动停止所有策略</p>
                </div>

                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                    <label style={{ fontSize: '13px', color: 'var(--text-secondary)', fontWeight: 500 }}>单笔最大亏损</label>
                    <span style={{ fontSize: '14px', fontWeight: 600, color: 'var(--warning-color)', fontFamily: 'monospace' }}>{riskConfig.max_single_loss_pct}%</span>
                  </div>
                  <input type="range" min="1" max="10" value={riskConfig.max_single_loss_pct} onChange={e => setRiskConfig({...riskConfig, max_single_loss_pct: parseInt(e.target.value)})} style={{ width: '100%' }} />
                  <p style={{ fontSize: '11px', color: 'var(--text-muted)', margin: '4px 0 0' }}>单笔交易最大亏损百分比</p>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
                  <div>
                    <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '6px', display: 'block', fontWeight: 500 }}>默认止损 (%)</label>
                    <input type="number" value={riskConfig.stop_loss_pct} onChange={e => setRiskConfig({...riskConfig, stop_loss_pct: parseFloat(e.target.value)})} style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', boxSizing: 'border-box' }} />
                  </div>
                  <div>
                    <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '6px', display: 'block', fontWeight: 500 }}>默认止盈 (%)</label>
                    <input type="number" value={riskConfig.take_profit_pct} onChange={e => setRiskConfig({...riskConfig, take_profit_pct: parseFloat(e.target.value)})} style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', boxSizing: 'border-box' }} />
                  </div>
                </div>
              </div>

              <button onClick={handleSaveRisk} style={{ marginTop: '20px', padding: '10px 20px', borderRadius: '8px', border: 'none', background: 'var(--primary-color)', color: '#fff', fontSize: '14px', fontWeight: 500, cursor: 'pointer' }}>
                保存风控配置
              </button>
            </div>
          )}

          {/* Profile */}
          {activeSection === 'profile' && (
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '24px' }}>
              <h2 style={{ fontSize: '16px', fontWeight: 600, marginBottom: '20px' }}>个人信息</h2>

              <div style={{ display: 'flex', alignItems: 'center', gap: '16px', marginBottom: '24px' }}>
                <div style={{
                  width: '56px', height: '56px', borderRadius: '50%',
                  background: 'linear-gradient(135deg, #3b82f6, #8b5cf6)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  fontSize: '24px', color: '#fff', fontWeight: 700,
                }}>
                  {profileForm.username?.charAt(0)?.toUpperCase() || 'U'}
                </div>
                <div>
                  <h3 style={{ fontSize: '16px', fontWeight: 600, margin: 0 }}>{profileForm.username || '用户'}</h3>
                  <p style={{ fontSize: '13px', color: 'var(--text-muted)', margin: '4px 0 0' }}>{profileForm.email || '未设置邮箱'}</p>
                </div>
              </div>

              <div style={{ display: 'grid', gap: '16px' }}>
                <div>
                  <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '6px', display: 'block', fontWeight: 500 }}>用户名</label>
                  <input type="text" value={profileForm.username} onChange={e => setProfileForm({...profileForm, username: e.target.value})} style={{ width: '100%', maxWidth: '400px', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', boxSizing: 'border-box' }} />
                </div>
                <div>
                  <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '6px', display: 'block', fontWeight: 500 }}>邮箱</label>
                  <input type="email" value={profileForm.email} onChange={e => setProfileForm({...profileForm, email: e.target.value})} style={{ width: '100%', maxWidth: '400px', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', boxSizing: 'border-box' }} />
                </div>

                <div style={{ borderTop: '1px solid var(--border)', paddingTop: '16px' }}>
                  <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px' }}>修改密码</h3>
                  <div style={{ display: 'grid', gap: '12px', maxWidth: '400px' }}>
                    <div>
                      <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '6px', display: 'block', fontWeight: 500 }}>当前密码</label>
                      <input type="password" value={profileForm.oldPassword} onChange={e => setProfileForm({...profileForm, oldPassword: e.target.value})} placeholder="输入当前密码" style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', boxSizing: 'border-box' }} />
                    </div>
                    <div>
                      <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '6px', display: 'block', fontWeight: 500 }}>新密码</label>
                      <input type="password" value={profileForm.newPassword} onChange={e => setProfileForm({...profileForm, newPassword: e.target.value})} placeholder="输入新密码" style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', boxSizing: 'border-box' }} />
                    </div>
                  </div>
                </div>
              </div>

              <button onClick={() => setMessage({ type: 'success', text: '个人信息已更新（前端演示）' })} style={{ marginTop: '20px', padding: '10px 20px', borderRadius: '8px', border: 'none', background: 'var(--primary-color)', color: '#fff', fontSize: '14px', fontWeight: 500, cursor: 'pointer' }}>
                保存信息
              </button>
            </div>
          )}

          {/* About */}
          {activeSection === 'about' && (
            <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '24px' }}>
              <h2 style={{ fontSize: '16px', fontWeight: 600, marginBottom: '20px' }}>关于系统</h2>

              <div style={{ display: 'flex', alignItems: 'center', gap: '16px', marginBottom: '24px' }}>
                <div style={{
                  width: '48px', height: '48px', borderRadius: '12px',
                  background: 'linear-gradient(135deg, #3b82f6, #8b5cf6)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  fontSize: '24px', color: '#fff', fontWeight: 700,
                }}>道</div>
                <div>
                  <h3 style={{ fontSize: '18px', fontWeight: 700, margin: 0 }}>道量化 DaoHuiLiangHua</h3>
                  <p style={{ fontSize: '13px', color: 'var(--text-muted)', margin: '4px 0 0' }}>v1.0.0</p>
                </div>
              </div>

              <div style={{ fontSize: '14px', lineHeight: 1.8, color: 'var(--text-secondary)' }}>
                <p style={{ margin: '0 0 12px' }}>专业级加密货币量化交易系统，支持多策略并行运行、实时风控、回测引擎。</p>

                <div style={{ background: 'var(--surface)', borderRadius: '8px', padding: '16px', marginBottom: '16px' }}>
                  <h4 style={{ fontSize: '13px', fontWeight: 600, margin: '0 0 8px' }}>技术栈</h4>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '6px', fontSize: '13px' }}>
                    <span>后端: FastAPI + SQLAlchemy</span>
                    <span>前端: Next.js + TypeScript</span>
                    <span>策略引擎: Python asyncio</span>
                    <span>数据服务: WebSocket + REST</span>
                    <span>交易所: ccxt (Binance/OKX)</span>
                    <span>部署: Docker + Nginx</span>
                  </div>
                </div>

                <div style={{ background: 'var(--surface)', borderRadius: '8px', padding: '16px' }}>
                  <h4 style={{ fontSize: '13px', fontWeight: 600, margin: '0 0 8px' }}>安全提示</h4>
                  <ul style={{ margin: 0, paddingLeft: '20px' }}>
                    <li>建议先用测试网验证，确认无误后再切换正式网</li>
                    <li>不要将 API Key 分享给他人</li>
                    <li>建议限制 API Key 只允许现货交易，禁止提币</li>
                    <li>定期更换 API Key 和密码</li>
                  </ul>
                </div>
              </div>
            </div>
          )}
        </div>
      </Layout>
    </>
  );
}
