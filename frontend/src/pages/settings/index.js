import { useState, useEffect } from 'react';
import Layout from '@/components/Layout';
import { exchangeApi } from '@/services/api';

export default function SettingsPage() {
  const [config, setConfig] = useState(null);
  const [apiKey, setApiKey] = useState('');
  const [apiSecret, setApiSecret] = useState('');
  const [testnet, setTestnet] = useState(true);
  const [exchange, setExchange] = useState('binance');
  const [testing, setTesting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testResult, setTestResult] = useState(null);
  const [message, setMessage] = useState(null);

  useEffect(() => {
    loadConfig();
  }, []);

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

  return (
    <Layout>
      <div style={{ maxWidth: '800px', margin: '0 auto' }}>
        <h1 style={{ fontSize: '20px', fontWeight: 600, marginBottom: '24px' }}>系统设置</h1>

        {message && (
          <div style={{ padding: '12px 16px', borderRadius: '8px', marginBottom: '16px', background: message.type === 'success' ? 'rgba(34,197,94,0.1)' : 'rgba(239,68,68,0.1)', color: message.type === 'success' ? 'var(--success-color)' : 'var(--danger-color)', border: `1px solid ${message.type === 'success' ? 'rgba(34,197,94,0.3)' : 'rgba(239,68,68,0.3)'}` }}>
            {message.text}
          </div>
        )}

        {/* Exchange Config */}
        <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '24px', marginBottom: '20px' }}>
          <h2 style={{ fontSize: '16px', fontWeight: 600, marginBottom: '20px' }}>🔑 交易所配置</h2>

          {/* Exchange Selection */}
          <div style={{ marginBottom: '16px' }}>
            <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '6px', display: 'block', fontWeight: 500 }}>交易所</label>
            <select value={exchange} onChange={e => setExchange(e.target.value)} style={{ width: '100%', maxWidth: '300px', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px' }}>
              <option value="binance">Binance (币安)</option>
              <option value="okx">OKX</option>
            </select>
            {exchange === 'okx' && (
              <p style={{ marginTop: '10px', fontSize: '12px', color: 'var(--text-muted)', lineHeight: 1.6, maxWidth: '560px' }}>
                若测试连接失败：在后端目录 <code style={{ fontSize: '11px' }}>backend/.env</code> 增加 <code style={{ fontSize: '11px' }}>OKX_HTTP_PROXY=http://127.0.0.1:7890</code>（与 Clash / V2 的本地 HTTP 端口一致），保存后<strong>重启后端</strong>。
                若已在终端配置了 <code style={{ fontSize: '11px' }}>HTTPS_PROXY</code>，保持 <code style={{ fontSize: '11px' }}>OKX_REQUESTS_TRUST_ENV=true</code>（默认）即可让后端走系统代理。
              </p>
            )}
          </div>

          {/* API Key */}
          <div style={{ marginBottom: '16px' }}>
            <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '6px', display: 'block', fontWeight: 500 }}>API Key</label>
            <input type="text" value={apiKey} onChange={e => setApiKey(e.target.value)} placeholder={config?.api_key_set ? `当前: ${config.api_key_preview}` : '请输入 API Key'} style={{ width: '100%', maxWidth: '500px', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', fontFamily: 'monospace', boxSizing: 'border-box' }} />
          </div>

          {/* API Secret */}
          <div style={{ marginBottom: '16px' }}>
            <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '6px', display: 'block', fontWeight: 500 }}>API Secret</label>
            <input type="password" value={apiSecret} onChange={e => setApiSecret(e.target.value)} placeholder="请输入 API Secret" style={{ width: '100%', maxWidth: '500px', padding: '10px 12px', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text-primary)', fontSize: '14px', fontFamily: 'monospace', boxSizing: 'border-box' }} />
          </div>

          {/* Testnet Toggle */}
          <div style={{ marginBottom: '20px', display: 'flex', alignItems: 'center', gap: '12px' }}>
            <label style={{ fontSize: '13px', color: 'var(--text-secondary)', fontWeight: 500 }}>测试网模式</label>
            <button onClick={() => setTestnet(!testnet)} style={{ width: '48px', height: '26px', borderRadius: '13px', border: 'none', background: testnet ? 'var(--success-color)' : 'var(--text-muted)', position: 'relative', cursor: 'pointer', transition: 'background 0.2s' }}>
              <div style={{ width: '22px', height: '22px', borderRadius: '50%', background: '#fff', position: 'absolute', top: '2px', left: testnet ? '24px' : '2px', transition: 'left 0.2s' }} />
            </button>
            <span style={{ fontSize: '12px', color: testnet ? 'var(--success-color)' : 'var(--text-muted)' }}>{testnet ? '测试网' : '正式网'}</span>
          </div>

          {/* Action Buttons */}
          <div style={{ display: 'flex', gap: '12px' }}>
            <button onClick={handleTest} disabled={testing} style={{ padding: '10px 20px', borderRadius: '8px', border: '1px solid var(--border)', background: 'transparent', color: 'var(--text-primary)', fontSize: '14px', fontWeight: 500, cursor: testing ? 'not-allowed' : 'pointer', opacity: testing ? 0.6 : 1 }}>
              {testing ? '测试中...' : '🔗 测试连接'}
            </button>
            <button onClick={handleSave} disabled={saving} style={{ padding: '10px 20px', borderRadius: '8px', border: 'none', background: 'var(--primary-color)', color: '#fff', fontSize: '14px', fontWeight: 500, cursor: saving ? 'not-allowed' : 'pointer', opacity: saving ? 0.6 : 1 }}>
              {saving ? '保存中...' : '💾 保存配置'}
            </button>
          </div>

          {/* Test Result */}
          {testResult && (
            <div style={{ marginTop: '16px', padding: '12px 16px', borderRadius: '8px', background: testResult.success ? 'rgba(34,197,94,0.1)' : 'rgba(239,68,68,0.1)', border: `1px solid ${testResult.success ? 'rgba(34,197,94,0.3)' : 'rgba(239,68,68,0.3)'}` }}>
              <p style={{ margin: '0 0 4px', fontWeight: 600, color: testResult.success ? 'var(--success-color)' : 'var(--danger-color)' }}>
                {testResult.success ? '✅ 连接成功' : '❌ 连接失败'}
              </p>
              <p style={{ margin: 0, fontSize: '13px', color: 'var(--text-secondary)' }}>{testResult.message}</p>
              {testResult.balance != null && <p style={{ margin: '4px 0 0', fontSize: '13px', fontFamily: 'monospace' }}>余额: {Number(testResult.balance).toFixed(2)}</p>}
              {testResult.markets_loaded && <p style={{ margin: '4px 0 0', fontSize: '13px' }}>交易对: {testResult.markets_loaded} 个</p>}
            </div>
          )}
        </div>

        {/* Info */}
        <div style={{ background: 'var(--card-bg)', borderRadius: '12px', border: '1px solid var(--border)', padding: '24px' }}>
          <h2 style={{ fontSize: '16px', fontWeight: 600, marginBottom: '16px' }}>ℹ️ 使用说明</h2>
          <div style={{ fontSize: '14px', lineHeight: 1.8, color: 'var(--text-secondary)' }}>
            <p style={{ margin: '0 0 8px' }}><b>如何获取 API Key：</b></p>
            <ol style={{ margin: '0 0 16px', paddingLeft: '20px' }}>
              <li>登录 Binance → 个人中心 → API 管理</li>
              <li>创建新 API Key，开启现货交易权限</li>
              <li>将 API Key 和 Secret 填入上方输入框</li>
            </ol>
            <p style={{ margin: '0 0 8px' }}><b>安全提示：</b></p>
            <ul style={{ margin: 0, paddingLeft: '20px' }}>
              <li>建议先用测试网验证，确认无误后再切换正式网</li>
              <li>不要将 API Key 分享给他人</li>
              <li>建议限制 API Key 只允许现货交易，禁止提币</li>
            </ul>
          </div>
        </div>
      </div>
    </Layout>
  );
}
