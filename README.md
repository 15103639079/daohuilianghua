# 道量化 (DaoHuiLiangHua)

专业级加密货币量化交易系统

## 项目结构

```
daohuilianghua/
├── backend/          # 后端服务（FastAPI）
├── frontend/         # 前端交易界面（Next.js）
├── strategy-engine/  # 策略引擎（独立模块）
├── data-service/     # 行情数据服务
├── docs/             # 项目文档
├── scripts/          # 启动/部署脚本
└── docker/           # 容器化配置
```

## 快速开始

```bash
# 安装后端依赖
cd backend && pip install -r requirements.txt

# 安装前端依赖
cd frontend && npm install

# 启动开发环境
./scripts/start_backend.sh
./scripts/start_frontend.sh
```

## 核心功能

- ✅ 实时行情数据采集
- ✅ 多策略并行运行
- ✅ 风控系统
- ✅ 回测引擎
- ✅ Web 交易界面

## License

MIT