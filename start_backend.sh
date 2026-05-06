#!/bin/bash
echo "🚀 正在启动道量化后端服务..."
cd ~/道辉量化/daohuilianghua/backend

# 激活虚拟环境
if [ -d "venv" ]; then
    source venv/bin/activate
else
    echo "❌ 未找到 venv 目录"
    exit 1
fi

# 启动服务
echo "✅ 后端已启动: http://localhost:8001"
echo "⏸️  按 Ctrl+C 停止服务"
exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
