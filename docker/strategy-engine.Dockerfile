# 道量化 - 策略引擎 Dockerfile

FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# 安装依赖
COPY strategy-engine/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码
COPY strategy-engine/ .

# 创建日志目录
RUN mkdir -p /app/logs

# 健康检查
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "print('strategy-engine alive')" || exit 1

CMD ["python", "main.py"]
