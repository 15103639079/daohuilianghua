import { useState, useEffect } from 'react';

export default function TestPage() {
  const [result, setResult] = useState('测试中...');
  const [details, setDetails] = useState('');

  useEffect(() => {
    const test = async () => {
      const start = Date.now();
      try {
        const res = await fetch('http://127.0.0.1:8001/api/v1/user/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username: 'admin', password: 'test123' }),
        });
        const data = await res.json();
        const time = Date.now() - start;
        setResult(`✅ 连接成功! (${time}ms)`);
        setDetails(JSON.stringify(data, null, 2));
      } catch (e) {
        const time = Date.now() - start;
        setResult(`❌ 连接失败 (${time}ms)`);
        setDetails(e.message);
      }
    };
    test();
  }, []);

  return (
    <div style={{ padding: '40px', fontFamily: 'monospace' }}>
      <h2>后端连接测试</h2>
      <p style={{ fontSize: '24px', fontWeight: 'bold' }}>{result}</p>
      <pre style={{ background: '#1a1a2e', padding: '16px', borderRadius: '8px', color: '#0f0' }}>
        {details}
      </pre>
    </div>
  );
}
