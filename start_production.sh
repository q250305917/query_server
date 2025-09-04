#!/bin/bash

# 生产模式启动脚本 - 只记录重要信息
echo "🏭 启动API服务器 (生产模式)"
echo "只显示错误日志和关键信息..."
echo "服务地址: http://127.0.0.1:8001"
echo "按 Ctrl+C 停止服务"
echo ""

PYTHONPATH=/Users/mask/python3/query_server \
LOG_LEVEL=ERROR \
uvicorn src.query_api.app:app --host 127.0.0.1 --port 8001 --log-level error