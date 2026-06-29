import { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/router';
import useAuthStore from '@/store/authStore';

export default function Header({ onMenuToggle }) {
  const router = useRouter();
  const { user, logout } = useAuthStore();
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  const [searchValue, setSearchValue] = useState('');
  const userMenuRef = useRef(null);
  const notifRef = useRef(null);

  const today = new Date();
  const dayNames = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六'];

  // 点击外部关闭下拉
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (userMenuRef.current && !userMenuRef.current.contains(e.target)) setShowUserMenu(false);
      if (notifRef.current && !notifRef.current.contains(e.target)) setShowNotifications(false);
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleLogout = () => {
    logout();
    router.push('/login');
  };

  const handleSearch = (e) => {
    e.preventDefault();
    if (searchValue.trim()) {
      // 跳转到交易页面并搜索
      router.push(`/trading?symbol=${searchValue.trim().toUpperCase()}`);
      setSearchValue('');
    }
  };

  const displayName = user?.username || '用户';
  const displayInitial = displayName.charAt(0).toUpperCase();

  // 通知数据（待接入真实通知 API）
  const [notifications, setNotifications] = useState([]);

  const unreadCount = notifications.filter(n => !n.read).length;

  const getNotifIcon = (type) => {
    switch (type) {
      case 'strategy': return '⚙';
      case 'trade': return '💹';
      case 'risk': return '⚠';
      case 'system': return '🔔';
      default: return '📌';
    }
  };

  const getNotifColor = (type) => {
    switch (type) {
      case 'strategy': return '#3b82f6';
      case 'trade': return '#22c55e';
      case 'risk': return '#f59e0b';
      case 'system': return '#8b5cf6';
      default: return '#6e7681';
    }
  };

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
            欢迎回来，{displayName}
          </div>
          <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
            {today.getFullYear()}年{today.getMonth() + 1}月{today.getDate()}日 {dayNames[today.getDay()]}
          </div>
        </div>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
        {/* Search */}
        <form onSubmit={handleSearch} style={{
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
            value={searchValue}
            onChange={e => setSearchValue(e.target.value)}
            placeholder="搜索交易对 (如 BTCUSDT)..."
            style={{
              background: 'transparent',
              border: 'none',
              outline: 'none',
              color: 'var(--text-primary)',
              fontSize: '13px',
              width: '200px',
            }}
          />
        </form>

        {/* Notifications */}
        <div ref={notifRef} style={{ position: 'relative' }}>
          <div
            onClick={() => setShowNotifications(!showNotifications)}
            style={{
              cursor: 'pointer',
              fontSize: '18px',
              color: 'var(--text-secondary)',
              padding: '4px',
            }}
          >
            🔔
            {unreadCount > 0 && (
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
              }}>{unreadCount}</span>
            )}
          </div>
          {showNotifications && (
            <div style={{
              position: 'absolute',
              right: 0,
              top: '100%',
              marginTop: '8px',
              width: '340px',
              background: 'var(--card-bg)',
              border: '1px solid var(--border)',
              borderRadius: '12px',
              boxShadow: '0 8px 32px rgba(0,0,0,0.4)',
              overflow: 'hidden',
              zIndex: 100,
            }}>
              <div style={{ padding: '12px 16px', borderBottom: '1px solid var(--border)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: '14px', fontWeight: 600 }}>通知</span>
                <span style={{ fontSize: '12px', color: 'var(--primary-color)', cursor: 'pointer' }}>全部已读</span>
              </div>
              <div style={{ maxHeight: '320px', overflowY: 'auto' }}>
                {notifications.map(n => (
                  <div key={n.id} style={{
                    padding: '12px 16px',
                    borderBottom: '1px solid var(--border)',
                    background: n.read ? 'transparent' : 'rgba(59,130,246,0.04)',
                    cursor: 'pointer',
                  }}
                  onMouseEnter={e => e.currentTarget.style.background = 'var(--surface-hover)'}
                  onMouseLeave={e => e.currentTarget.style.background = n.read ? 'transparent' : 'rgba(59,130,246,0.04)'}
                  >
                    <div style={{ display: 'flex', gap: '10px' }}>
                      <span style={{ fontSize: '16px', flexShrink: 0 }}>{getNotifIcon(n.type)}</span>
                      <div style={{ flex: 1 }}>
                        <div style={{ fontSize: '13px', color: 'var(--text-primary)', lineHeight: 1.4 }}>{n.text}</div>
                        <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '4px' }}>{n.time}</div>
                      </div>
                      {!n.read && (
                        <div style={{ width: '6px', height: '6px', borderRadius: '50%', background: getNotifColor(n.type), flexShrink: 0, marginTop: '6px' }} />
                      )}
                    </div>
                  </div>
                ))}
              </div>
              <div style={{ padding: '10px 16px', borderTop: '1px solid var(--border)', textAlign: 'center' }}>
                <span style={{ fontSize: '13px', color: 'var(--primary-color)', cursor: 'pointer' }}>查看全部通知</span>
              </div>
            </div>
          )}
        </div>

        {/* User */}
        <div ref={userMenuRef} style={{ position: 'relative' }}>
          <div
            onClick={() => setShowUserMenu(!showUserMenu)}
            style={{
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
            }}>{displayInitial}</div>
            <div>
              <div style={{ fontSize: '13px', fontWeight: 500, color: 'var(--text-primary)' }}>{displayName}</div>
              <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>专业版</div>
            </div>
            <span style={{ color: 'var(--text-muted)', fontSize: '12px' }}>▾</span>
          </div>

          {showUserMenu && (
            <div style={{
              position: 'absolute',
              right: 0,
              top: '100%',
              marginTop: '8px',
              width: '180px',
              background: 'var(--card-bg)',
              border: '1px solid var(--border)',
              borderRadius: '12px',
              boxShadow: '0 8px 32px rgba(0,0,0,0.4)',
              overflow: 'hidden',
              zIndex: 100,
            }}>
              <div onClick={() => { router.push('/settings'); setShowUserMenu(false); }} style={{
                padding: '10px 16px',
                cursor: 'pointer',
                fontSize: '13px',
                color: 'var(--text-secondary)',
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
              }}
              onMouseEnter={e => e.currentTarget.style.background = 'var(--surface-hover)'}
              onMouseLeave={e => e.currentTarget.style.background = 'transparent'}
              >
                ⚙ 设置
              </div>
              <div onClick={() => { router.push('/portfolio'); setShowUserMenu(false); }} style={{
                padding: '10px 16px',
                cursor: 'pointer',
                fontSize: '13px',
                color: 'var(--text-secondary)',
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
              }}
              onMouseEnter={e => e.currentTarget.style.background = 'var(--surface-hover)'}
              onMouseLeave={e => e.currentTarget.style.background = 'transparent'}
              >
                💰 资产
              </div>
              <div style={{ borderTop: '1px solid var(--border)' }}>
                <div onClick={handleLogout} style={{
                  padding: '10px 16px',
                  cursor: 'pointer',
                  fontSize: '13px',
                  color: 'var(--danger-color)',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '8px',
                }}
                onMouseEnter={e => e.currentTarget.style.background = 'var(--surface-hover)'}
                onMouseLeave={e => e.currentTarget.style.background = 'transparent'}
                >
                  🚪 退出登录
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
