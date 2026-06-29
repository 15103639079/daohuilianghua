/**
 * 后端API请求服务 - 完整版
 */
import axios from 'axios';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8001/api/v1';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
  withCredentials: true,
});

// 请求拦截器 - 从 cookie 或 localStorage 读取 token（兼容模式）
const getToken = () => {
  if (typeof window === 'undefined') return null;
  // 优先从 httpOnly cookie 读取（后端 Set-Cookie）
  const match = document.cookie.match(/token=([^;]+)/);
  if (match) return match[1];
  // 兼容旧 localStorage 模式
  return localStorage.getItem('token');
};

api.interceptors.request.use(
  (config) => {
    const token = getToken();
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// 响应拦截器
api.interceptors.response.use(
  (response) => response.data,
  (error) => {
    if (typeof window !== 'undefined') {
      if (error.response?.status === 401) {
        localStorage.removeItem('token');
        // 清除 cookie token
        document.cookie = 'token=; Path=/; Expires=Thu, 01 Jan 1970 00:00:01 GMT;';
        // 只在非登录页重定向
        if (!window.location.pathname.includes('/login')) {
          window.location.href = '/login';
        }
      }
    }
    // 增强错误信息
    let message = '网络连接失败，请检查后端服务是否启动';
    if (error.code === 'ECONNABORTED') {
      message = '请求超时，请稍后重试';
    } else if (error.response) {
      message = error.response.data?.detail || error.response.data?.message || `服务器错误 (${error.response.status})`;
    } else if (error.message === 'Network Error') {
      message = '无法连接服务器，请确认后端已启动 (http://localhost:8001)';
    }
    return Promise.reject({ ...error, userMessage: message });
  }
);

// ===== 用户 =====
export const userApi = {
  login: (username, password) => api.post('/user/login', { username, password }),
  register: (username, password, email) => api.post('/user/register', { username, password, email }),
  getCurrentUser: () => api.get('/user/me'),
  updateProfile: (data) => api.put('/user/profile', data),
  changePassword: (data) => api.put('/user/password', data),
};

// ===== 交易 =====
export const tradingApi = {
  // 下单
  createOrder: (order) => api.post('/trading/order', order),
  // 撤单
  cancelOrder: (orderId, symbol) => api.post(`/trading/order/${orderId}/cancel`, null, { params: { symbol } }),
  // 查询订单状态
  getOrderStatus: (orderId, symbol) => api.get(`/trading/order/${orderId}/status`, { params: { symbol } }),
  // 当前挂单
  getOpenOrders: (symbol) => api.get('/trading/orders/open', { params: { symbol } }),
  // 历史订单
  getOrderHistory: (symbol, limit) => api.get('/trading/orders/history', { params: { symbol, limit } }),
  // 成交记录
  getTrades: (symbol, limit) => api.get('/trading/trades', { params: { symbol, limit } }),
  // 持仓（真实交易所）
  getPositions: () => api.get('/trading/positions'),
  // 本地持仓
  getLocalPositions: () => api.get('/trading/positions/local'),
  // 实时价格
  getPrice: (symbol) => api.get(`/trading/price/${symbol}`),
  // 订单簿
  getOrderBook: (symbol, limit = 20) => api.get(`/trading/orderbook/${symbol}`, { params: { limit } }),
  // K线
  getKlines: (symbol, interval = '1h', limit = 100) => api.get('/trading/klines', { params: { symbol, interval, limit } }),
  // 所有交易对
  getMarkets: () => api.get('/trading/markets'),
  // 本地数据库订单
  getLocalOrders: (symbol, limit) => api.get('/trading/orders', { params: { symbol, limit } }),
  // 最近成交（实时市场）
  getRecentTrades: (symbol, limit = 20) => api.get('/trading/trades/recent', { params: { symbol, limit } }),
};

// ===== 策略 =====
export const strategyApi = {
  createStrategy: (config) => api.post('/strategy/create', config),
  listStrategies: () => api.get('/strategy/list'),
  startStrategy: (strategyId) => api.post(`/strategy/${strategyId}/start`),
  stopStrategy: (strategyId) => api.post(`/strategy/${strategyId}/stop`),
  updateStrategyConfig: (strategyId, config) => api.put(`/strategy/${strategyId}/config`, config),
  deleteStrategy: (strategyId) => api.delete(`/strategy/${strategyId}`),
  getStrategyTypes: () => api.get('/strategy/types'),
};

// ===== 账户 =====
export const accountApi = {
  getBalance: () => api.get('/account/balance'),
  getTradeHistory: (limit, symbol) => api.get('/account/history', { params: { limit, symbol } }),
  getDailyPnl: () => api.get('/account/pnl/daily'),
  getPnlHistory: (days) => api.get('/account/pnl/history', { params: { days } }),
};

// ===== 交易所管理 =====
export const exchangeApi = {
  getConfig: () => api.get('/exchange/config'),
  testConnection: (config) => api.post('/exchange/test', config || {}),
  updateConfig: (config) => api.post('/exchange/config', config),
  getRiskConfig: () => api.get('/exchange/risk-config'),
  updateRiskConfig: (config) => api.post('/exchange/risk-config', config),
};

// ===== 仪表盘 =====
export const dashboardApi = {
  getStats: () => api.get('/dashboard/stats'),
  getChart: (days) => api.get('/dashboard/chart', { params: { days } }),
  getHoldings: () => api.get('/dashboard/holdings'),
  getRecentTrades: (limit) => api.get('/dashboard/recent-trades', { params: { limit } }),
  getStrategyPerformance: () => api.get('/dashboard/strategy-performance'),
  getRiskMetrics: () => api.get('/dashboard/risk-metrics'),
};

// ===== 行情 =====
export const marketApi = {
  getPrice: (symbol) => api.get('/market/price', { params: { symbol } }),
  getKlines: (symbol, interval, limit) => api.get('/market/klines', { params: { symbol, interval, limit } }),
  getTicker24hr: (symbol) => api.get('/market/ticker/24hr', { params: { symbol } }),
  getOverview: () => api.get('/market/overview'),
  getExchangeInfo: () => api.get('/market/exchange-info'),
};

// ===== 资产管理 =====
export const portfolioApi = {
  getAssets: () => api.get('/portfolio/assets'),
  getDistribution: () => api.get('/portfolio/distribution'),
  getPnlCurve: (days) => api.get('/portfolio/pnl', { params: { days } }),
};

// ===== 模拟交易 =====
export const paperApi = {
  init: (initialCapital = 100000) => api.post('/paper/init', { initial_capital: initialCapital }),
  getAccount: () => api.get('/paper/account'),
  createOrder: (order) => api.post('/paper/order', order),
  getPositions: () => api.get('/paper/positions'),
  getTrades: (symbol, limit) => api.get('/paper/trades', { params: { symbol, limit } }),
  getOrders: (symbol, limit) => api.get('/paper/orders', { params: { symbol, limit } }),
  reset: (initialCapital = 100000) => api.post('/paper/reset', { initial_capital: initialCapital }),
};

// ===== WebSocket =====
export const wsConnect = (onMessage, path = '/ws/market') => {
  const wsBaseUrl = process.env.NEXT_PUBLIC_WS_URL || `ws://127.0.0.1:8001`;
  const maxReconnects = 10;
  let reconnectCount = 0;
  let heartbeatTimer = null;

  const createWs = () => {
    const token = getToken();
    const url = token ? `${wsBaseUrl}${path}?token=${encodeURIComponent(token)}` : `${wsBaseUrl}${path}`;
    const ws = new WebSocket(url);

    ws.onopen = () => {
      console.log('WebSocket connected');
      reconnectCount = 0;
      // 心跳保活
      if (heartbeatTimer) clearInterval(heartbeatTimer);
      heartbeatTimer = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ op: 'ping' }));
        }
      }, 25000);
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        onMessage(data);
      } catch (e) {
        console.error('WebSocket parse error:', e);
      }
    };

    ws.onerror = (err) => console.error('WebSocket error:', err);

    ws.onclose = () => {
      console.log('WebSocket disconnected');
      if (heartbeatTimer) clearInterval(heartbeatTimer);
      // 断线重连
      if (reconnectCount < maxReconnects) {
        reconnectCount++;
        console.log(`WebSocket reconnecting... (${reconnectCount}/${maxReconnects})`);
        setTimeout(createWs, 3000);
      }
    };

    return ws;
  };

  return createWs();
};

// ===== 回测 API =====
export const backtestApi = {
  run: (data) => api.post('/backtest/run', data, { timeout: 120000 }),
  optimize: (data) => api.post('/backtest/optimize', data, { timeout: 300000 }),
  strategies: () => api.get('/backtest/strategies'),
  dataInfo: (symbol, interval = '1h') => api.get(`/backtest/data/${symbol}?interval=${interval}`),
  results: (limit = 20) => api.get(`/backtest/results?limit=${limit}`),
  resultDetail: (id) => api.get(`/backtest/results/${id}`),
};

export default api;
