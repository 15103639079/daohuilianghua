/**
 * 交易状态管理
 */
import { create } from 'zustand';
import { tradingApi } from '../services/api';

const useTradingStore = create((set, get) => ({
  // 状态
  orders: [],
  positions: [],
  currentSymbol: 'BTCUSDT',
  
  // 操作
  setOrders: (orders) => set({ orders }),
  setPositions: (positions) => set({ positions }),
  setCurrentSymbol: (symbol) => set({ currentSymbol: symbol }),
  
  // 下单
  placeOrder: async (order) => {
    try {
      const result = await tradingApi.createOrder(order);
      // 添加到订单列表
      set({ orders: [...get().orders, result] });
      return result;
    } catch (error) {
      console.error('下单失败:', error);
      throw error;
    }
  },
  
  // 撤单
  cancelOrder: async (orderId) => {
    try {
      await tradingApi.cancelOrder(orderId);
      // 更新订单列表
      set({
        orders: get().orders.filter(o => o.order_id !== orderId)
      });
    } catch (error) {
      console.error('撤单失败:', error);
      throw error;
    }
  },
  
  // 获取订单
  fetchOrders: async () => {
    try {
      const data = await tradingApi.getOrders();
      set({ orders: data.orders });
    } catch (error) {
      console.error('获取订单失败:', error);
    }
  },
  
  // 获取持仓
  fetchPositions: async () => {
    try {
      const data = await tradingApi.getPositions();
      set({ positions: data.positions });
    } catch (error) {
      console.error('获取持仓失败:', error);
    }
  },
}));

export default useTradingStore;