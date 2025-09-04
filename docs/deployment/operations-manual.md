# Universal Query API 运维手册

## 目录

- [日常运维](#日常运维)
- [监控告警](#监控告警)
- [性能调优](#性能调优)
- [安全管理](#安全管理)
- [灾难恢复](#灾难恢复)
- [运维脚本](#运维脚本)

## 日常运维

### 健康检查

#### 自动健康检查

系统提供了多层次的健康检查机制：

1. **应用层健康检查**
```bash
# 基础健康检查
curl http://localhost:8000/health

# 详细健康检查
curl http://localhost:8000/health/detailed
```

响应示例：
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "timestamp": "2025-01-24T10:00:00Z",
  "checks": {
    "database": {
      "clickhouse": "healthy",
      "doris": "healthy"
    },
    "cache": {
      "redis": "healthy"
    },
    "api": {
      "response_time_ms": 10,
      "active_connections": 5
    }
  }
}
```

2. **Docker健康检查**
```bash
# 查看容器健康状态
docker inspect universal-query-api | jq '.[0].State.Health'
```

3. **Kubernetes探针**
- **存活探针(Liveness)**：检测应用是否存活
- **就绪探针(Readiness)**：检测应用是否准备好接收流量
- **启动探针(Startup)**：给应用更多启动时间

### 日志管理

#### 日志级别

| 级别 | 用途 | 示例 |
|------|------|------|
| DEBUG | 调试信息 | SQL查询详情、请求参数 |
| INFO | 常规信息 | 请求日志、启动信息 |
| WARNING | 警告信息 | 连接池接近上限、缓存未命中 |
| ERROR | 错误信息 | 查询失败、连接错误 |
| CRITICAL | 严重错误 | 服务不可用、数据损坏 |

#### 日志查看

```bash
# Docker日志
docker logs -f universal-query-api --tail 100

# Kubernetes日志
kubectl logs -f deployment/query-api -n query-api --tail=100

# 按时间查看
kubectl logs deployment/query-api -n query-api --since=1h

# 查看之前的容器日志
kubectl logs deployment/query-api -n query-api --previous
```

#### 日志轮转

配置logrotate：
```bash
cat > /etc/logrotate.d/query-api << EOF
/app/logs/*.log {
    daily
    rotate 30
    compress
    delaycompress
    notifempty
    create 640 appuser appuser
    sharedscripts
    postrotate
        docker exec universal-query-api kill -USR1 1
    endscript
}
EOF
```

### 备份策略

#### 自动备份脚本

```bash
#!/bin/bash
# backup.sh - 自动备份脚本

BACKUP_DIR="/backup/query-api"
DATE=$(date +%Y%m%d_%H%M%S)

# 创建备份目录
mkdir -p $BACKUP_DIR/$DATE

# 备份配置
cp -r /app/config.yaml $BACKUP_DIR/$DATE/
cp -r /app/k8s $BACKUP_DIR/$DATE/

# 备份数据库架构
clickhouse-client --query="SHOW CREATE TABLE database.table" > $BACKUP_DIR/$DATE/schema.sql

# 压缩备份
tar -czf $BACKUP_DIR/backup_$DATE.tar.gz -C $BACKUP_DIR $DATE

# 清理旧备份（保留30天）
find $BACKUP_DIR -name "backup_*.tar.gz" -mtime +30 -delete

# 上传到S3（可选）
aws s3 cp $BACKUP_DIR/backup_$DATE.tar.gz s3://backup-bucket/query-api/
```

设置定时任务：
```bash
# 每天凌晨2点执行备份
0 2 * * * /usr/local/bin/backup.sh >> /var/log/backup.log 2>&1
```

## 监控告警

### Prometheus监控配置

#### 关键指标

```yaml
# prometheus-rules.yml
groups:
  - name: query_api_alerts
    interval: 30s
    rules:
      # API响应时间告警
      - alert: HighResponseTime
        expr: histogram_quantile(0.95, http_request_duration_seconds_bucket) > 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "API响应时间过高"
          description: "95分位响应时间超过1秒，当前值: {{ $value }}s"
      
      # 错误率告警
      - alert: HighErrorRate
        expr: rate(http_requests_total{status=~"5.."}[5m]) > 0.05
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "API错误率过高"
          description: "5xx错误率超过5%，当前值: {{ $value | humanizePercentage }}"
      
      # 数据库连接告警
      - alert: DatabaseConnectionFailure
        expr: up{job="clickhouse"} == 0 or up{job="doris"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "数据库连接失败"
          description: "无法连接到数据库: {{ $labels.job }}"
      
      # 内存使用告警
      - alert: HighMemoryUsage
        expr: container_memory_usage_bytes / container_spec_memory_limit_bytes > 0.9
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "内存使用率过高"
          description: "容器内存使用超过90%，当前值: {{ $value | humanizePercentage }}"
```

#### Grafana仪表板

导入仪表板配置：
```json
{
  "dashboard": {
    "title": "Universal Query API Dashboard",
    "panels": [
      {
        "title": "QPS",
        "targets": [
          {
            "expr": "rate(http_requests_total[1m])"
          }
        ]
      },
      {
        "title": "Response Time",
        "targets": [
          {
            "expr": "histogram_quantile(0.95, http_request_duration_seconds_bucket)"
          }
        ]
      },
      {
        "title": "Error Rate",
        "targets": [
          {
            "expr": "rate(http_requests_total{status=~\"5..\"}[5m])"
          }
        ]
      },
      {
        "title": "Database Query Time",
        "targets": [
          {
            "expr": "histogram_quantile(0.95, db_query_duration_seconds_bucket)"
          }
        ]
      }
    ]
  }
}
```

### 告警通知

#### Slack通知配置

```yaml
# alertmanager.yml
global:
  slack_api_url: 'YOUR_SLACK_WEBHOOK_URL'

route:
  group_by: ['alertname', 'cluster', 'service']
  group_wait: 10s
  group_interval: 10s
  repeat_interval: 1h
  receiver: 'slack-notifications'

receivers:
  - name: 'slack-notifications'
    slack_configs:
      - channel: '#alerts'
        title: 'Query API Alert'
        text: '{{ range .Alerts }}{{ .Annotations.summary }}\n{{ .Annotations.description }}{{ end }}'
        send_resolved: true
```

#### 邮件通知配置

```yaml
receivers:
  - name: 'email-notifications'
    email_configs:
      - to: 'ops-team@example.com'
        from: 'alertmanager@example.com'
        smarthost: 'smtp.example.com:587'
        auth_username: 'alertmanager@example.com'
        auth_password: 'password'
        headers:
          Subject: 'Query API Alert: {{ .GroupLabels.alertname }}'
```

## 性能调优

### 数据库优化

#### ClickHouse优化

```sql
-- 优化表结构
OPTIMIZE TABLE database.table FINAL;

-- 设置合理的分区
ALTER TABLE database.table 
PARTITION BY toYYYYMM(date_column);

-- 创建物化视图加速查询
CREATE MATERIALIZED VIEW mv_aggregated
ENGINE = AggregatingMergeTree()
ORDER BY (dimension1, dimension2)
AS SELECT
    dimension1,
    dimension2,
    sum(metric) as total
FROM database.table
GROUP BY dimension1, dimension2;
```

#### Doris优化

```sql
-- 创建Rollup表加速聚合
ALTER TABLE database.table 
ADD ROLLUP rollup_name (column1, column2, sum(metric));

-- 设置合理的副本数
ALTER TABLE database.table 
SET ("replication_num" = "3");

-- 优化分桶策略
ALTER TABLE database.table
SET ("bucket_num" = "10");
```

### 应用优化

#### 连接池调优

```python
# 根据负载调整连接池参数
POOL_CONFIG = {
    "pool_size": 20,        # 基础连接数
    "max_overflow": 10,     # 最大溢出连接
    "pool_timeout": 30,     # 获取连接超时
    "pool_recycle": 3600,   # 连接回收时间
    "pool_pre_ping": True,  # 连接健康检查
}
```

#### 缓存策略

```python
# Redis缓存配置
CACHE_CONFIG = {
    "default_ttl": 3600,           # 默认过期时间
    "max_connections": 100,         # 最大连接数
    "socket_keepalive": True,       # 保持连接
    "socket_keepalive_options": {
        1: 1,   # TCP_KEEPIDLE
        2: 1,   # TCP_KEEPINTVL
        3: 3,   # TCP_KEEPCNT
    }
}
```

### 系统优化

#### 内核参数优化

```bash
# /etc/sysctl.conf
# 网络优化
net.core.somaxconn = 65535
net.ipv4.tcp_max_syn_backlog = 8192
net.ipv4.tcp_tw_reuse = 1
net.ipv4.tcp_fin_timeout = 30

# 文件描述符
fs.file-max = 1000000
fs.nr_open = 1000000

# 应用配置
sysctl -p
```

#### ulimit设置

```bash
# /etc/security/limits.conf
appuser soft nofile 65536
appuser hard nofile 65536
appuser soft nproc 32768
appuser hard nproc 32768
```

## 安全管理

### API密钥管理

#### 生成API密钥

```python
#!/usr/bin/env python
# generate_api_key.py
from query_api.auth.generator import APIKeyGenerator

generator = APIKeyGenerator()
api_key = generator.generate_api_key(
    name="production-client",
    scopes=["read", "write"],
    expires_in_days=365
)
print(f"API Key: {api_key}")
```

#### 轮换API密钥

```bash
# 定期轮换脚本
#!/bin/bash
# rotate_api_keys.sh

# 生成新密钥
NEW_KEY=$(python generate_api_key.py)

# 更新配置
kubectl create secret generic api-keys \
  --from-literal=api-key=$NEW_KEY \
  --dry-run=client -o yaml | kubectl apply -f -

# 重启应用
kubectl rollout restart deployment/query-api -n query-api

# 通知相关方
echo "API密钥已更新: $NEW_KEY" | mail -s "API Key Rotation" dev-team@example.com
```

### 安全扫描

#### 依赖扫描

```bash
# Python依赖扫描
pip install safety
safety check

# Docker镜像扫描
docker scan universal-query-api:latest

# Kubernetes安全扫描
kubectl apply -f https://raw.githubusercontent.com/aquasecurity/kube-bench/main/job.yaml
```

#### 代码扫描

```bash
# 静态代码分析
pip install bandit
bandit -r src/

# Secret扫描
pip install truffleHog
truffleHog --regex --entropy=False .
```

## 灾难恢复

### 恢复计划

#### RTO和RPO目标

| 场景 | RTO (恢复时间目标) | RPO (恢复点目标) |
|------|-------------------|------------------|
| 应用崩溃 | 5分钟 | 0 |
| 数据库故障 | 30分钟 | 1小时 |
| 数据中心故障 | 2小时 | 4小时 |

#### 恢复流程

1. **应用恢复**
```bash
# 快速恢复
kubectl rollout restart deployment/query-api -n query-api

# 从备份恢复
kubectl apply -f backup/deployment-backup.yaml
```

2. **数据恢复**
```bash
# ClickHouse恢复
clickhouse-client --query="RESTORE TABLE database.table FROM '/backup/'"

# Doris恢复
mysql -h doris-fe -e "RESTORE SNAPSHOT database.snapshot FROM 's3://backup/'"
```

3. **配置恢复**
```bash
# 恢复配置
kubectl apply -f backup/configmap-backup.yaml
kubectl apply -f backup/secret-backup.yaml
```

### 演练计划

每季度进行一次灾难恢复演练：

```bash
# DR演练脚本
#!/bin/bash
# dr_drill.sh

echo "开始灾难恢复演练..."

# 1. 模拟故障
kubectl delete deployment query-api -n query-api

# 2. 执行恢复
./restore.sh

# 3. 验证恢复
curl http://localhost:8000/health || exit 1

# 4. 性能测试
ab -n 1000 -c 10 http://localhost:8000/api/test

echo "演练完成"
```

## 运维脚本

### 部署脚本

```bash
#!/bin/bash
# deploy.sh - 一键部署脚本

set -e

VERSION=${1:-latest}
ENVIRONMENT=${2:-production}

echo "部署版本: $VERSION 到环境: $ENVIRONMENT"

# 构建镜像
docker build -t universal-query-api:$VERSION .

# 推送镜像
docker push registry.example.com/universal-query-api:$VERSION

# 更新Kubernetes
kubectl set image deployment/query-api \
  query-api=registry.example.com/universal-query-api:$VERSION \
  -n $ENVIRONMENT

# 等待部署完成
kubectl rollout status deployment/query-api -n $ENVIRONMENT

# 验证部署
./health_check.sh $ENVIRONMENT

echo "部署完成"
```

### 健康检查脚本

```bash
#!/bin/bash
# health_check.sh - 健康检查脚本

ENVIRONMENT=${1:-production}
MAX_RETRIES=30
RETRY_INTERVAL=10

for i in $(seq 1 $MAX_RETRIES); do
    echo "健康检查尝试 $i/$MAX_RETRIES..."
    
    if curl -f http://api.$ENVIRONMENT.example.com/health; then
        echo "服务健康"
        exit 0
    fi
    
    sleep $RETRY_INTERVAL
done

echo "健康检查失败"
exit 1
```

### 性能测试脚本

```bash
#!/bin/bash
# performance_test.sh - 性能测试脚本

URL=${1:-http://localhost:8000}
CONCURRENT=${2:-10}
REQUESTS=${3:-1000}

echo "性能测试: $URL"
echo "并发数: $CONCURRENT"
echo "请求数: $REQUESTS"

# 使用ab进行测试
ab -n $REQUESTS -c $CONCURRENT \
   -H "X-API-Key: test-key" \
   -H "Content-Type: application/json" \
   $URL/api/query

# 使用wrk进行测试（更准确）
wrk -t4 -c$CONCURRENT -d30s \
    -H "X-API-Key: test-key" \
    --latency \
    $URL/api/query
```

### 日志分析脚本

```python
#!/usr/bin/env python
# analyze_logs.py - 日志分析脚本

import re
import json
from collections import Counter, defaultdict
from datetime import datetime

def analyze_logs(log_file):
    """分析日志文件"""
    
    errors = Counter()
    slow_queries = []
    request_times = []
    
    with open(log_file, 'r') as f:
        for line in f:
            try:
                log = json.loads(line)
                
                # 统计错误
                if log.get('level') == 'ERROR':
                    errors[log.get('message', 'Unknown')] += 1
                
                # 收集慢查询
                if log.get('duration_ms', 0) > 1000:
                    slow_queries.append({
                        'query': log.get('query'),
                        'duration': log.get('duration_ms'),
                        'timestamp': log.get('timestamp')
                    })
                
                # 收集请求时间
                if 'request_time' in log:
                    request_times.append(log['request_time'])
                    
            except json.JSONDecodeError:
                continue
    
    # 输出分析结果
    print(f"错误统计 (Top 10):")
    for error, count in errors.most_common(10):
        print(f"  {error}: {count}")
    
    print(f"\n慢查询 (Top 10):")
    for query in sorted(slow_queries, key=lambda x: x['duration'], reverse=True)[:10]:
        print(f"  {query['duration']}ms: {query['query'][:100]}")
    
    if request_times:
        avg_time = sum(request_times) / len(request_times)
        print(f"\n平均请求时间: {avg_time:.2f}ms")
        print(f"最大请求时间: {max(request_times):.2f}ms")
        print(f"最小请求时间: {min(request_times):.2f}ms")

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        analyze_logs(sys.argv[1])
    else:
        print("Usage: python analyze_logs.py <log_file>")
```

---

更新日期：2025-01-24  
版本：1.0.0