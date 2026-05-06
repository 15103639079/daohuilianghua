/**
 * 策略状态管理
 */
import { create } from 'zustand';
import { strategyApi } from '../services/api';

const useStrategyStore = create((set, get) => ({
  // 状态
  strategies: [],
  activeStrategyId: null,
  
  // 操作
  setStrategies: (strategies) => set({ strategies }),
  setActiveStrategyId: (id) => set({ activeStrategyId: id }),
  
  // 获取策略列表
  fetchStrategies: async () => {
    try {
      const data = await strategyApi.listStrategies();
      set({ strategies: data });
    } catch (error) {
      console.error('获取策略失败:', error);
    }
  },
  
  // 创建策略
  createStrategy: async (config) => {
    try {
      const result = await strategyApi.createStrategy(config);
      set({ strategies: [...get().strategies, result] });
      return result;
    } catch (error) {
      console.error('创建策略失败:', error);
      throw error;
    }
  },
  
  // 启动策略
  startStrategy: async (strategyId) => {
    try {
      await strategyApi.startStrategy(strategyId);
      // 更新策略状态
      set({
        strategies: get().strategies.map(s => 
          s.id === strategyId ? { ...s, status: 'running' } : s
        )
      });
    } catch (error) {
      console.error('启动策略失败:', error);
      throw error;
    }
  },
  
  // 停止策略
  stopStrategy: async (strategyId) => {
    try {
      await strategyApi.stopStrategy(strategyId);
      // 更新策略状态
      set({
        strategies: get().strategies.map(s => 
          s.id === strategyId ? { ...s, status: 'stopped' } : s
        )
      });
    } catch (error) {
      console.error('停止策略失败:', error);
      throw error;
    }
  },
  
  // 删除策略
  deleteStrategy: async (strategyId) => {
    try {
      await strategyApi.deleteStrategy(strategyId);
      set({
        strategies: get().strategies.filter(s => s.id !== strategyId)
      });
    } catch (error) {
      console.error('删除策略失败:', error);
      throw error;
    }
  },
}));

export default useStrategyStore;