#!/bin/bash
# 道量化 Docker 快捷脚本

set -e

cd "$(dirname "$0")/docker"

case "${1:-help}" in
  start)
    echo "启动道量化系统..."
    cp .env.example .env 2>/dev/null || true
    docker compose up -d
    echo "服务已启动"
    docker compose ps
    ;;
  stop)
    echo "停止道量化系统..."
    docker compose down
    echo "系统已停止"
    ;;
  restart)
    $0 stop
    sleep 2
    $0 start
    ;;
  logs)
    docker compose logs -f --tail=100 "${2:-}"
    ;;
  status)
    docker compose ps
    ;;
  build)
    echo "重新构建镜像..."
    docker compose build --no-cache "${2:-}"
    ;;
  clean)
    echo "清理所有容器和数据..."
    docker compose down -v --remove-orphans
    ;;
  *)
    echo "用法: $0 {start|stop|restart|logs|status|build|clean}"
    echo ""
    echo "命令:"
    echo "  start   - 启动所有服务"
    echo "  stop    - 停止所有服务"
    echo "  restart - 重启所有服务"
    echo "  logs    - 查看日志 (可选参数: 服务名)"
    echo "  status  - 查看服务状态"
    echo "  build   - 重新构建镜像 (可选参数: 服务名)"
    echo "  clean   - 清理所有容器和数据"
    ;;
esac
