#!/bin/bash

# 道量化 - 启动后端服务

echo "🚀 启动道量化后端服务..."

cd "$(dirname "$0")/../backend"

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 未安装"
    exit 1
fi

# 提升文件描述符上限，减少 reload/watch 模式下的 EMFILE 风险
ulimit -n 65536 2>/dev/null || true

# 安装依赖
if [ ! -d "venv" ]; then
    echo "📦 创建虚拟环境..."
    python3 -m venv venv
fi

source venv/bin/activate

echo "📦 安装依赖..."
pip install -r requirements.txt

# 复制环境配置
if [ ! -f ".env" ]; then
    echo "📝 复制环境配置..."
    cp .env.example .env
fi

# 启动服务
echo "🚀 启动 FastAPI 服务..."
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000