#!/bin/bash
# Docker入口脚本 - 处理启动配置和优雅关闭

set -e

# 打印启动信息
echo "Starting Universal Query API..."
echo "Environment: ${ENVIRONMENT:-production}"
echo "Python Path: ${PYTHONPATH}"
echo "Graceful Shutdown Timeout: ${GRACEFUL_SHUTDOWN_TIMEOUT}s"

# 处理配置文件
if [ ! -f "/app/config.yaml" ] && [ -f "/app/config.yaml.example" ]; then
    echo "Creating config.yaml from example..."
    cp /app/config.yaml.example /app/config.yaml
fi

# 等待依赖服务（如果需要）
if [ -n "${WAIT_FOR_SERVICES}" ]; then
    echo "Waiting for dependent services..."
    for service in ${WAIT_FOR_SERVICES}; do
        host=$(echo $service | cut -d: -f1)
        port=$(echo $service | cut -d: -f2)
        echo "Waiting for $host:$port..."
        
        timeout=30
        while ! nc -z $host $port >/dev/null 2>&1; do
            timeout=$((timeout - 1))
            if [ $timeout -eq 0 ]; then
                echo "Timeout waiting for $host:$port"
                exit 1
            fi
            sleep 1
        done
        echo "$host:$port is available"
    done
fi

# 设置信号处理函数
_term() {
    echo "Caught SIGTERM signal! Starting graceful shutdown..."
    kill -TERM "$child" 2>/dev/null
    wait "$child"
    exit_code=$?
    echo "Application exited with code $exit_code"
    exit $exit_code
}

# 注册信号处理
trap _term SIGTERM SIGINT

# 启动应用
echo "Starting Uvicorn server..."
exec uvicorn query_api.main:app \
    --host ${API_HOST:-0.0.0.0} \
    --port ${API_PORT:-8000} \
    --workers ${WORKERS:-1} \
    --loop uvloop \
    --access-log \
    --log-level ${LOG_LEVEL:-info} \
    ${UVICORN_EXTRA_ARGS} &

# 保存进程ID
child=$!

# 等待进程结束
wait "$child"