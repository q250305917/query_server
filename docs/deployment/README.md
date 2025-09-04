# Universal Query API 部署指南

## 目录

- [快速开始](#快速开始)
- [Docker部署](#docker部署)
- [Kubernetes部署](#kubernetes部署)
- [生产环境配置](#生产环境配置)
- [监控和日志](#监控和日志)
- [故障排查](#故障排查)
- [备份和恢复](#备份和恢复)

## 快速开始

### 系统要求

- Docker 20.10+
- Docker Compose 2.0+ (可选)
- Kubernetes 1.24+ (可选)
- 最小资源要求：
  - CPU: 2核
  - 内存: 2GB
  - 磁盘: 10GB

### 环境准备

1. 克隆代码仓库：
```bash
git clone https://github.com/yourusername/universal-query-api.git
cd universal-query-api
```

2. 复制配置文件：
```bash
cp config.yaml.example config.yaml
cp .env.example .env
```

3. 编辑配置文件，设置数据库连接信息。

## Docker部署

### 1. 构建镜像

```bash
# 构建生产镜像
docker build -t universal-query-api:latest .

# 或使用多平台构建
docker buildx build --platform linux/amd64,linux/arm64 \
  -t universal-query-api:latest .
```

### 2. 使用Docker Compose启动

#### 开发环境

```bash
# 启动所有服务
docker-compose up -d

# 查看日志
docker-compose logs -f query-api

# 停止服务
docker-compose down
```

#### 生产环境

```bash
# 使用生产配置启动
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# 扩展服务实例
docker-compose -f docker-compose.yml -f docker-compose.prod.yml \
  up -d --scale query-api=3
```

### 3. 验证部署

```bash
# 健康检查
curl http://localhost:8000/health

# API文档
open http://localhost:8000/docs
```

## Kubernetes部署

### 1. 准备工作

确保已安装并配置好kubectl，并且能够访问目标Kubernetes集群。

```bash
# 验证集群连接
kubectl cluster-info
kubectl get nodes
```

### 2. 创建命名空间

```bash
kubectl create namespace query-api
```

### 3. 配置Secret

```bash
# 创建数据库密码Secret
kubectl create secret generic query-api-secrets \
  --from-literal=CLICKHOUSE_PASSWORD=your-password \
  --from-literal=DORIS_PASSWORD=your-password \
  --from-literal=API_SECRET_KEY=your-secret-key \
  -n query-api
```

### 4. 部署应用

#### 使用kubectl

```bash
# 应用所有配置
kubectl apply -f k8s/base/ -n query-api

# 查看部署状态
kubectl get all -n query-api

# 查看Pod日志
kubectl logs -f deployment/query-api -n query-api
```

#### 使用Kustomize

```bash
# 部署到开发环境
kubectl apply -k k8s/overlays/dev

# 部署到生产环境
kubectl apply -k k8s/overlays/prod
```

### 5. 配置Ingress

编辑 `k8s/base/ingress.yaml`，修改域名：

```yaml
spec:
  rules:
  - host: your-api-domain.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: query-api-service
            port:
              number: 8000
```

应用Ingress配置：

```bash
kubectl apply -f k8s/base/ingress.yaml -n query-api
```

### 6. 配置自动扩缩容

```bash
# 应用HPA配置
kubectl apply -f k8s/base/hpa.yaml -n query-api

# 查看HPA状态
kubectl get hpa -n query-api
```

## 生产环境配置

### 环境变量

| 变量名 | 说明 | 默认值 | 必需 |
|--------|------|--------|------|
| `ENVIRONMENT` | 运行环境 | development | 否 |
| `API_HOST` | API监听地址 | 0.0.0.0 | 否 |
| `API_PORT` | API端口 | 8000 | 否 |
| `WORKERS` | Worker进程数 | 1 | 否 |
| `LOG_LEVEL` | 日志级别 | INFO | 否 |
| `CLICKHOUSE_HOST` | ClickHouse地址 | localhost | 是 |
| `CLICKHOUSE_PASSWORD` | ClickHouse密码 | - | 是 |
| `DORIS_HOST` | Doris地址 | localhost | 是 |
| `DORIS_PASSWORD` | Doris密码 | - | 是 |
| `REDIS_HOST` | Redis地址 | localhost | 否 |
| `DB_POOL_SIZE` | 连接池大小 | 10 | 否 |
| `CACHE_TTL` | 缓存过期时间(秒) | 3600 | 否 |

### 性能优化

1. **连接池配置**
```yaml
databases:
  clickhouse:
    pool:
      size: 20           # 连接池大小
      max_overflow: 10   # 最大溢出连接数
      timeout: 30        # 连接超时(秒)
      recycle: 3600      # 连接回收时间(秒)
```

2. **Worker配置**
```bash
# 根据CPU核数设置worker数量
WORKERS=$(nproc)
# 或手动设置
WORKERS=4
```

3. **内存限制**
```yaml
resources:
  limits:
    memory: "2Gi"
    cpu: "1000m"
  requests:
    memory: "512Mi"
    cpu: "250m"
```

### 安全配置

1. **API密钥认证**
```bash
# 生成API密钥
python -m query_api.auth.generator generate

# 在请求中使用
curl -H "X-API-Key: your-api-key" http://api.example.com/query
```

2. **TLS/SSL配置**
```yaml
# 在Ingress中启用TLS
spec:
  tls:
  - hosts:
    - api.example.com
    secretName: query-api-tls
```

3. **网络策略**
```yaml
# 限制Pod间通信
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: query-api-netpol
spec:
  podSelector:
    matchLabels:
      app: query-api
  policyTypes:
  - Ingress
  - Egress
```

## 监控和日志

### Prometheus监控

1. 指标端点：`http://localhost:9090/metrics`

2. 关键指标：
- `http_requests_total` - HTTP请求总数
- `http_request_duration_seconds` - 请求延迟
- `db_query_duration_seconds` - 数据库查询延迟
- `cache_hit_ratio` - 缓存命中率

3. 配置Prometheus抓取：
```yaml
scrape_configs:
  - job_name: 'query-api'
    static_configs:
    - targets: ['query-api:9090']
```

### 日志配置

1. **日志级别**
```bash
# 设置日志级别
export LOG_LEVEL=INFO  # DEBUG, INFO, WARNING, ERROR, CRITICAL
```

2. **日志格式**
```bash
# JSON格式（生产环境推荐）
export LOG_FORMAT=json

# 文本格式（开发环境）
export LOG_FORMAT=text
```

3. **日志收集**
```bash
# 使用Fluentd收集
kubectl apply -f k8s/logging/fluentd-daemonset.yaml

# 查看日志
kubectl logs -f deployment/query-api -n query-api
```

## 故障排查

### 常见问题

#### 1. 容器无法启动

检查日志：
```bash
docker logs universal-query-api
# 或
kubectl logs -f pod/query-api-xxx -n query-api
```

常见原因：
- 配置文件错误
- 数据库连接失败
- 端口被占用

#### 2. 健康检查失败

验证健康检查端点：
```bash
curl -v http://localhost:8000/health
```

检查依赖服务：
```bash
# ClickHouse
curl http://localhost:8123/ping

# Redis
redis-cli ping
```

#### 3. 性能问题

查看资源使用：
```bash
# Docker
docker stats universal-query-api

# Kubernetes
kubectl top pods -n query-api
```

查看慢查询日志：
```bash
grep "slow_query" /app/logs/app.log
```

### 调试模式

启用调试模式：
```bash
export API_DEBUG=true
export LOG_LEVEL=DEBUG
```

## 备份和恢复

### 配置备份

```bash
# 备份配置文件
tar -czf config-backup-$(date +%Y%m%d).tar.gz \
  config.yaml \
  k8s/ \
  .env

# 备份Kubernetes资源
kubectl get all -n query-api -o yaml > k8s-backup.yaml
```

### 数据备份

```bash
# ClickHouse备份
clickhouse-client --query="BACKUP DATABASE default TO '/backup/clickhouse/'"

# Doris备份
mysql -h doris-fe -P 9030 -u root \
  -e "BACKUP SNAPSHOT test.snapshot_1 TO 's3://backup/doris/'"
```

### 恢复流程

1. 恢复配置：
```bash
tar -xzf config-backup-20240101.tar.gz
```

2. 恢复Kubernetes资源：
```bash
kubectl apply -f k8s-backup.yaml
```

3. 恢复数据：
```bash
# ClickHouse恢复
clickhouse-client --query="RESTORE DATABASE default FROM '/backup/clickhouse/'"

# Doris恢复
mysql -h doris-fe -P 9030 -u root \
  -e "RESTORE SNAPSHOT test.snapshot_1 FROM 's3://backup/doris/'"
```

## 升级指南

### 滚动更新

```bash
# 更新镜像
kubectl set image deployment/query-api \
  query-api=universal-query-api:v2.0.0 \
  -n query-api

# 查看更新状态
kubectl rollout status deployment/query-api -n query-api
```

### 回滚

```bash
# 查看历史版本
kubectl rollout history deployment/query-api -n query-api

# 回滚到上一版本
kubectl rollout undo deployment/query-api -n query-api

# 回滚到指定版本
kubectl rollout undo deployment/query-api --to-revision=2 -n query-api
```

## 支持

如遇到问题，请：

1. 查看[故障排查](#故障排查)章节
2. 查看[FAQ文档](./FAQ.md)
3. 提交Issue到GitHub仓库
4. 联系技术支持团队

---

更新日期：2025-01-24  
版本：1.0.0