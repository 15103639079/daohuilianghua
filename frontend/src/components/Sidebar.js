import { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/router';

const menuItems = [
  { path: '/', label: '首页', icon: '🏠' },
  { path: '/dashboard', label: '仪表盘', icon: '📊' },
  { path: '/trading', label: '交易', icon: '💹' },
  { path: '/paper', label: '模拟交易', icon: '🎯' },
  { path: '/strategies', label: '策略', icon: '⚙️' },
  { path: '/backtest', label: '回测', icon: '🔬' },
  { path: '/portfolio', label: '资产', icon: '💰' },
  { path: '/data', label: '数据', icon: '📈' },
  { path: '/settings', label: '设置', icon: '🔧' },
];

export default function Sidebar({ collapsed, onToggle }) {
  const router = useRouter();
  return (
    <aside style={{ width: collapsed ? '64px' : '220px', background: 'var(--sidebar-bg)', borderRight: '1px solid var(--border)', height: '100vh', display: 'flex', flexDirection: 'column', transition: 'width 0.3s ease', position: 'fixed', left: 0, top: 0, zIndex: 50, overflow: 'hidden' }}>
      <div style={{ padding: '20px 16px', display: 'flex', alignItems: 'center', gap: '10px', borderBottom: '1px solid var(--border)', minHeight: '64px' }}>
        <div style={{ width: '32px', height: '32px', borderRadius: '8px', background: 'linear-gradient(135deg, #3b82f6, #8b5cf6)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '18px', flexShrink: 0 }}>道</div>
        {!collapsed && (<div><div style={{ fontSize: '16px', fontWeight: 700, color: 'var(--text-primary)' }}>道量化</div><div style={{ fontSize: '10px', color: 'var(--text-muted)', letterSpacing: '2px' }}>DAO QUANT</div></div>)}
      </div>
      <nav style={{ flex: 1, padding: '12px 8px', display: 'flex', flexDirection: 'column', gap: '4px' }}>
        {menuItems.map(item => {
          const isActive = router.pathname === item.path;
          return (
            <Link key={item.path} href={item.path} style={{ textDecoration: 'none' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '12px', padding: collapsed ? '10px 0' : '10px 12px', justifyContent: collapsed ? 'center' : 'flex-start', borderRadius: '8px', background: isActive ? 'rgba(59, 130, 246, 0.15)' : 'transparent', color: isActive ? 'var(--primary-color)' : 'var(--text-secondary)', cursor: 'pointer', transition: 'all 0.2s', fontSize: '14px', fontWeight: isActive ? 600 : 400, whiteSpace: 'nowrap' }}
              onMouseEnter={e => { if (!isActive) e.currentTarget.style.background = 'var(--surface-hover)'; }}
              onMouseLeave={e => { if (!isActive) e.currentTarget.style.background = 'transparent'; }}>
                <span style={{ fontSize: '16px', flexShrink: 0 }}>{item.icon}</span>
                {!collapsed && <span>{item.label}</span>}
              </div>
            </Link>
          );
        })}
      </nav>
      <div style={{ padding: '12px 8px', borderTop: '1px solid var(--border)' }}>
        <div onClick={onToggle} style={{ display: 'flex', alignItems: 'center', justifyContent: collapsed ? 'center' : 'flex-start', padding: collapsed ? '10px 0' : '10px 12px', borderRadius: '8px', cursor: 'pointer', color: 'var(--text-muted)', fontSize: '13px', gap: '12px' }}
          onMouseEnter={e => e.currentTarget.style.background = 'var(--surface-hover)'}
          onMouseLeave={e => e.currentTarget.style.background = 'transparent'}>
          <span style={{ fontSize: '14px', flexShrink: 0 }}>{collapsed ? '→' : '←'}</span>
          {!collapsed && <span>收起菜单</span>}
        </div>
      </div>
    </aside>
  );
}
