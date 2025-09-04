# 多阶段构建 - Universal Query API
# 阶段1: 构建阶段 - 安装依赖和编译
FROM python:3.11-slim as builder

# 设置环境变量以优化Python运行
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    POETRY_VERSION=1.7.1

# 安装系统依赖（构建工具）
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        curl \
        gcc \
        g++ \
        libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# 设置工作目录
WORKDIR /build

# 复制requirements文件
COPY requirements/base.txt requirements/base.txt
COPY requirements/prod.txt requirements/prod.txt

# 安装Python依赖并优化
RUN pip install --user --no-cache-dir -r requirements/base.txt \
    && pip install --user --no-cache-dir -r requirements/prod.txt \
    && find /root/.local -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true \
    && find /root/.local -type f -name "*.pyc" -delete

# 阶段2: 生产阶段 - 最小化镜像
FROM python:3.11-slim as production

# 添加元数据标签
LABEL maintainer="Universal Query API Team" \
      version="1.0.0" \
      description="Universal Query API for ClickHouse and Doris"

# 设置环境变量
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PATH=/home/appuser/.local/bin:$PATH \
    # 优雅关闭超时时间
    GRACEFUL_SHUTDOWN_TIMEOUT=30

# 创建非root用户（安全最佳实践）
RUN groupadd -r appuser --gid=1000 \
    && useradd -r -g appuser --uid=1000 --home-dir=/home/appuser --shell=/bin/bash appuser \
    && mkdir -p /home/appuser \
    && chown -R appuser:appuser /home/appuser

# 安装运行时依赖（最小化）
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
        tini \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

# 设置工作目录
WORKDIR /app

# 从构建阶段复制Python包
COPY --from=builder --chown=appuser:appuser /root/.local /home/appuser/.local

# 复制应用代码（分层优化）
COPY --chown=appuser:appuser pyproject.toml ./
COPY --chown=appuser:appuser src/ ./src/
COPY --chown=appuser:appuser config.yaml.example ./
COPY --chown=appuser:appuser scripts/docker-entrypoint.sh /usr/local/bin/

# 创建必要的目录
RUN mkdir -p /app/logs /app/data \
    && chown -R appuser:appuser /app

# 设置入口脚本权限
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

# 切换到非root用户
USER appuser

# 健康检查（更详细的检查）
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import requests; r = requests.get('http://localhost:8000/health', timeout=5); exit(0 if r.status_code == 200 else 1)" \
    || exit 1

# 暴露端口
EXPOSE 8000

# 使用tini作为init进程（处理信号和僵尸进程）
ENTRYPOINT ["tini", "--"]

# 运行应用（支持优雅关闭）
CMD ["/usr/local/bin/docker-entrypoint.sh"]