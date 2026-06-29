import { useEffect } from 'react';
import { useRouter } from 'next/router';

/**
 * /dashboard 页面重定向到首页
 * 因为首页已经包含完整的仪表盘功能
 */
export default function DashboardRedirect() {
  const router = useRouter();
  useEffect(() => {
    router.replace('/');
  }, []);
  return null;
}
