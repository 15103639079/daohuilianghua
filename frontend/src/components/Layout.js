import { useState, useEffect } from 'react';
import { useRouter } from 'next/router';
import Sidebar from './Sidebar';
import Header from './Header';
import useAuthStore from '@/store/authStore';

export default function Layout({ children }) {
  const router = useRouter();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const { isAuthenticated, initialized, fetchUser, user, init } = useAuthStore();

  useEffect(() => {
    // 初始化 authStore (从 localStorage 读取 token)
    init();
  }, []);

  useEffect(() => {
    // 等 init 完成后再判断
    if (!initialized) return;
    if (!isAuthenticated && router.pathname !== '/login') {
      router.replace('/login');
      return;
    }
    // 获取用户信息
    if (isAuthenticated && !user) {
      fetchUser();
    }
  }, [isAuthenticated, initialized, user, router, fetchUser]);

  // init 未完成前不渲染，避免误跳转
  if (!initialized) return null;

  if (!isAuthenticated && router.pathname !== '/login') {
    return null;
  }

  return (
    <div style={{ display: 'flex', minHeight: '100vh', background: 'var(--background)' }}>
      <Sidebar collapsed={sidebarCollapsed} onToggle={() => setSidebarCollapsed(!sidebarCollapsed)} />
      <div style={{
        flex: 1,
        marginLeft: sidebarCollapsed ? '64px' : '220px',
        transition: 'margin-left 0.3s ease',
        display: 'flex',
        flexDirection: 'column',
      }}>
        <Header onMenuToggle={() => setSidebarCollapsed(!sidebarCollapsed)} />
        <main style={{ flex: 1, padding: '24px', overflow: 'auto' }}>
          {children}
        </main>
      </div>
    </div>
  );
}
