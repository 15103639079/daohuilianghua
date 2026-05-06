/**
 * 后端API请求服务 - 完整版
 */
import axios from 'axios';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 请求拦截器 - 添加token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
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
    if (error.response?.status === 401) {
      localStorage.removeItem('token');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

// ===== 用户 =====
export const userApi = {
  login: (username, password) => api.post('/user/login', { username, password }),
  register: (username, password, email) => api.post('/user/register', { username, password, email }),
  getCurrentUser: () => api.get('/user/me'),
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

// ===== WebSocket =====
export const wsConnect = (onMessage, path = '/ws/market') => {
  const ws = new WebSocket(`ws://${window.location.host}${path}`);
  ws.onopen = () => console.log('WebSocket connected');
  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);
      onMessage(data);
    } catch (e) {
      console.error('WebSocket parse error:', e);
    }
  };
  ws.onerror = (err) => console.error('WebSocket error:', err);
  ws.onclose = () => console.log('WebSocket disconnected');
  return ws;
};

export default api;
