#!/bin/bash

# 启动服务器 - 静默模式（只显示错误和警告）
echo "🚀 启动API服务器 (静默模式)"
echo "只显示警告和错误日志..."
echo "服务地址: http://127.0.0.1:8001"
echo "按 Ctrl+C 停止服务"
echo ""

PYTHONPATH=/Users/mask/python3/query_server \
LOG_LEVEL=WARNING \
uvicorn src.query_api.app:app --host 127.0.0.1 --port 8001 --reload --log-level warning