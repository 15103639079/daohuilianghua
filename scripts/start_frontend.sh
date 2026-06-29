#!/bin/bash

# 道量化 - 启动前端服务

echo "🚀 启动道量化前端服务..."

cd "$(dirname "$0")/../frontend"

# 检查Node环境
if ! command -v node &> /dev/null; then
    echo "❌ Node.js 未安装"
    exit 1
fi

# 清理异常 npm 环境变量，避免 devdir 警告干扰
unset npm_config_devdir
unset NPM_CONFIG_DEVDIR

# 提升文件描述符上限，避免 Next.js 开发模式触发 EMFILE
ulimit -n 65536 2>/dev/null || true

# macOS 下 watch 资源紧张时改为轮询模式，避免频繁 EMFILE
export WATCHPACK_POLLING=true
export CHOKIDAR_USEPOLLING=1

# 安装依赖
if [ ! -d "node_modules" ]; then
    echo "📦 安装依赖..."
    npm install
fi

# 启动服务
echo "🚀 启动 Next.js 服务..."
npm run dev