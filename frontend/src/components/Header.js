import { useRouter } from 'next/router';

export default function Header({ onMenuToggle }) {
  const router = useRouter();

  return (
    <header style={{
      height: '64px',
      background: 'var(--header-bg)',
      borderBottom: '1px solid var(--border)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      padding: '0 24px',
      position: 'sticky',
      top: 0,
      zIndex: 40,
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
        <div
          onClick={onMenuToggle}
          style={{
            cursor: 'pointer',
            fontSize: '20px',
            color: 'var(--text-secondary)',
            padding: '4px',
          }}
        >☰</div>
        <div>
          <div style={{ fontSize: '16px', fontWeight: 600, color: 'var(--text-primary)' }}>
            欢迎回来，张交易员
          </div>
          <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
            今天是 2026年5月5日 星期一
          </div>
        </div>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
        {/* Search */}
        <div style={{
          display: 'flex',
          alignItems: 'center',
          gap: '8px',
          padding: '6px 12px',
          background: 'var(--surface)',
          borderRadius: '8px',
          border: '1px solid var(--border)',
        }}>
          <span style={{ color: 'var(--text-muted)', fontSize: '14px' }}>🔍</span>
          <input
            type="text"
            placeholder="搜索..."
            style={{
              background: 'transparent',
              border: 'none',
              outline: 'none',
              color: 'var(--text-primary)',
              fontSize: '13px',
              width: '160px',
            }}
          />
        </div>

        {/* Notifications */}
        <div style={{
          position: 'relative',
          cursor: 'pointer',
          fontSize: '18px',
          color: 'var(--text-secondary)',
          padding: '4px',
        }}>
          🔔
          <span style={{
            position: 'absolute',
            top: '-2px',
            right: '-4px',
            width: '16px',
            height: '16px',
            borderRadius: '50%',
            background: '#ef4444',
            fontSize: '10px',
            color: '#fff',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}>12</span>
        </div>

        {/* User */}
        <div style={{
          display: 'flex',
          alignItems: 'center',
          gap: '8px',
          cursor: 'pointer',
          padding: '4px 8px',
          borderRadius: '8px',
        }}
        onMouseEnter={e => e.currentTarget.style.background = 'var(--surface-hover)'}
        onMouseLeave={e => e.currentTarget.style.background = 'transparent'}
        >
          <div style={{
            width: '32px',
            height: '32px',
            borderRadius: '50%',
            background: 'linear-gradient(135deg, #3b82f6, #8b5cf6)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontSize: '14px',
            color: '#fff',
          }}>张</div>
          <div>
            <div style={{ fontSize: '13px', fontWeight: 500, color: 'var(--text-primary)' }}>张交易员</div>
            <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>专业版</div>
          </div>
          <span style={{ color: 'var(--text-muted)', fontSize: '12px' }}>▾</span>
        </div>
      </div>
    </header>
  );
}
