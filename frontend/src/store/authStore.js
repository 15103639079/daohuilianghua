/**
 * 认证状态管理 - 全局用户状态
 */
import { create } from 'zustand';
import { userApi } from '../services/api';

// S9: 优先从 cookie 读取 token，兼容 localStorage
const getToken = () => {
  if (typeof window !== 'undefined') {
    const match = document.cookie.match(/token=([^;]+)/);
    if (match) return match[1];
    return localStorage.getItem('token');
  }
  return null;
};

const setToken = (token) => {
  if (typeof window === 'undefined') return;
  // 同时写入 cookie（httpOnly 需后端设置）和 localStorage（兼容）
  document.cookie = `token=${token}; Path=/; Max-Age=${30 * 60}; SameSite=Lax`;
  localStorage.setItem('token', token);
};

const clearToken = () => {
  if (typeof window === 'undefined') return;
  document.cookie = 'token=; Path=/; Expires=Thu, 01 Jan 1970 00:00:01 GMT;';
  localStorage.removeItem('token');
};

const useAuthStore = create((set, get) => ({
  // 状态
  user: null,
  token: null,
  isAuthenticated: false,
  initialized: false,
  loading: false,

  // 初始化 (客户端调用)
  init: () => {
    const token = getToken();
    if (token) {
      set({ token, isAuthenticated: true, initialized: true });
    } else {
      set({ initialized: true });
    }
  },

  // 登录
  login: async (username, password) => {
    set({ loading: true });
    try {
      const res = await userApi.login(username, password);
      const token = res.access_token;
      setToken(token);
      set({ token, isAuthenticated: true, user: res.user || { username } });
      return res;
    } catch (error) {
      throw error;
    } finally {
      set({ loading: false });
    }
  },

  // 注册
  register: async (username, password, email) => {
    set({ loading: true });
    try {
      const res = await userApi.register(username, password, email);
      return res;
    } catch (error) {
      throw error;
    } finally {
      set({ loading: false });
    }
  },

  // 获取当前用户信息
  fetchUser: async () => {
    try {
      const res = await userApi.getCurrentUser();
      set({ user: res });
      return res;
    } catch (error) {
      console.error('获取用户信息失败:', error);
      // 只在 401 时登出，其他错误保留状态
      if (error?.response?.status === 401) {
        get().logout();
      }
    }
  },

  // 登出
  logout: () => {
    clearToken();
    set({ user: null, token: null, isAuthenticated: false, initialized: true });
  },

  // 设置用户
  setUser: (user) => set({ user }),
}));

export default useAuthStore;
