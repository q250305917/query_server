#!/bin/bash

# 调试模式启动脚本 - 显示所有详细信息
echo "🔍 启动API服务器 (调试模式)"
echo "显示所有调试日志信息..."
echo "服务地址: http://127.0.0.1:8001"
echo "按 Ctrl+C 停止服务"
echo ""

PYTHONPATH=/Users/mask/python3/query_server \
LOG_LEVEL=DEBUG \
uvicorn src.query_api.app:app --host 127.0.0.1 --port 8001 --reload --log-level debug