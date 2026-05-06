# 道量化 - 快速开始指南

## 1. 系统要求

- Python 3.11+
- Node.js 18+
- PostgreSQL 15+
- Redis 7+

## 2. 快速启动

### 方式一：本地开发

```bash
# 1. 克隆项目
cd daohuilianghua

# 2. 启动后端
./scripts/start_backend.sh

# 3. 启动前端（新终端）
./scripts/start_frontend.sh

# 4. 访问系统
#前端: http://localhost:3000
# 后端: http://localhost:8000
# API文档: http://localhost:8000/docs
```

### 方式二：Docker部署

```bash
# 1. 进入docker目录
cd docker

# 2. 启动所有服务
docker-compose up -d

# 3. 访问系统
# 前端: http://localhost:3000
# 后端: http://localhost:8000
```

## 3. 配置交易所API

编辑 `backend/.env`:

```env
BINANCE_API_KEY=your_api_key
BINANCE_API_SECRET=your_api_secret
```

## 4. 创建第一个策略

1. 登录系统
2. 进入策略管理页面
3. 创建策略（推荐先用网格策略）
4. 配置参数
5. 启动策略

## 5. 监控策略运行

- Dashboard: 查看总体资产和盈亏
- 策略详情: 查看单个策略运行状态
- 交易记录: 查看所有交易历史

## 6. 常见问题

### Q: 如何停止策略?
A: 在策略管理页面点击停止按钮

### Q: 如何查看盈亏?
A: Dashboard 页面显示实时盈亏

### Q: 如何添加新交易所?
A: 参考 `exchange_service.py` 添加新交易所类

## 7. 下一步

- 阅读架构文档: `docs/architecture.md`
- 学习策略开发: `docs/strategy_guide.md`
- 了解风控系统: `docs/risk_control.md`