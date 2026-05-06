#!/bin/bash

# 道量化 - 启动前端服务

echo "🚀 启动道量化前端服务..."

cd "$(dirname "$0")/../frontend"

# 检查Node环境
if ! command -v node &> /dev/null; then
    echo "❌ Node.js 未安装"
    exit 1
fi

# 安装依赖
if [ ! -d "node_modules" ]; then
    echo "📦 安装依赖..."
    npm install
fi

# 启动服务
echo "🚀 启动 Next.js 服务..."
npm run dev