# Universal Query API 故障排查指南

## 目录

- [常见问题](#常见问题)
- [启动问题](#启动问题)
- [数据库连接问题](#数据库连接问题)
- [查询执行问题](#查询执行问题)
- [认证授权问题](#认证授权问题)
- [性能问题](#性能问题)
- [监控和日志](#监控和日志)
- [集群部署问题](#集群部署问题)

## 常见问题

### Q1: 服务无法启动

**症状**: 运行`uvicorn`命令后服务立即退出

**可能原因及解决方案**:

1. **端口被占用**
```bash
# 检查端口使用情况
lsof -i :8000
netstat -tlnp | grep :8000

# 杀死占用端口的进程
kill -9 <PID>

# 或使用其他端口启动
uvicorn src.query_api.main:app --port 8001
```

2. **配置文件错误**
```bash
# 检查配置文件语法
python -c "import yaml; yaml.safe_load(open('config.yaml'))"

# 验证环境变量
python -c "from src.query_api.core.config import settings; print(settings)"
```

3. **依赖包缺失**
```bash
# 重新安装依赖
pip install -r requirements/base.txt

# 检查Python版本
python --version  # 需要Python 3.11+
```

### Q2: 健康检查失败

**症状**: `/health`端点返回非200状态码

**诊断步骤**:

```bash
# 1. 检查服务状态
curl -v http://localhost:8000/health

# 2. 查看详细健康检查
curl -v http://localhost:8000/health/detailed

# 3. 检查日志
tail -f logs/app.log | grep health
```

**常见问题**:
- 数据库连接失败 → 检查数据库服务状态
- 缓存服务不可用 → 检查Redis连接
- 磁盘空间不足 → 清理日志文件

### Q3: API返回401错误

**症状**: 请求返回"Unauthorized"错误

**解决步骤**:

1. **检查API密钥**
```bash
# 验证密钥格式
echo "your-api-key" | wc -c  # 应该是合适的长度

# 检查密钥是否存在
curl -H "X-API-Key: your-api-key" http://localhost:8000/api/v1/auth/keys
```

2. **重新生成密钥**
```python
# 使用管理脚本生成新密钥
python scripts/generate_api_key.py --name "test-key" --scopes read,write
```

3. **检查密钥权限**
```python
# 验证密钥作用域
from src.query_api.auth.manager import APIKeyManager
manager = APIKeyManager()
key_info = await manager.validate_key("your-api-key")
print(key_info.scopes if key_info else "密钥无效")
```

## 启动问题

### 服务启动缓慢

**诊断**:
```bash
# 启用调试模式查看启动过程
export LOG_LEVEL=DEBUG
uvicorn src.query_api.main:app --log-level debug

# 检查启动时间各阶段
python -c "
import time
import asyncio
from src.query_api.app import create_app

start = time.time()
app = create_app()
print(f'App creation: {time.time() - start:.2f}s')
"
```

**优化方案**:
- 减少启动时的数据库连接数
- 延迟加载非关键组件
- 使用连接池预热

### 依赖冲突

**症状**: ImportError或ModuleNotFoundError

**解决方法**:
```bash
# 1. 检查依赖冲突
pip check

# 2. 重建虚拟环境
rm -rf .venv
python -m venv .venv
source .venv/bin/activate
pip install -r requirements/base.txt

# 3. 锁定依赖版本
pip freeze > requirements/frozen.txt
```

## 数据库连接问题

### ClickHouse连接失败

**常见错误消息**:
- `Connection refused`
- `Authentication failed`
- `Timeout`

**诊断步骤**:

1. **检查ClickHouse服务**
```bash
# 检查服务状态
systemctl status clickhouse-server
# 或 Docker容器
docker ps | grep clickhouse

# 检查端口监听
netstat -tlnp | grep 8123
```

2. **测试连接**
```bash
# 使用clickhouse-client测试
clickhouse-client --host localhost --port 8123 --query "SELECT 1"

# 使用curl测试HTTP接口
curl "http://localhost:8123/?query=SELECT%201"
```

3. **检查认证**
```bash
# 使用用户名和密码连接
clickhouse-client --host localhost --port 8123 --user default --password
```

**解决方案**:
```yaml
# config.yaml - ClickHouse配置
databases:
  clickhouse:
    host: "localhost"
    port: 8123
    user: "default"
    password: "your-password"
    database: "default"
    timeout: 30
    pool:
      size: 10
      max_overflow: 20
```

### Doris连接问题

**诊断步骤**:

1. **检查Doris FE服务**
```bash
# 检查FE状态
curl http://localhost:8030/api/bootstrap

# 检查BE注册状态
mysql -h localhost -P 9030 -u root -e "SHOW BACKENDS\G"
```

2. **测试MySQL协议连接**
```bash
# 使用mysql客户端测试
mysql -h localhost -P 9030 -u root -p

# 在连接后执行测试查询
SELECT @@version_comment;
SHOW DATABASES;
```

**常见问题及解决**:
- FE未完全启动 → 等待更长时间或检查FE日志
- BE未注册 → 检查BE服务和网络连通性
- 内存不足 → 调整JVM参数

### 连接池耗尽

**症状**: "Pool exhausted"或连接超时错误

**监控连接池**:
```python
# 添加连接池监控
from src.query_api.db.manager import get_connection_pool

async def check_pool_status():
    for db_name in ["clickhouse", "doris"]:
        pool = get_connection_pool(db_name)
        print(f"{db_name} Pool:")
        print(f"  Size: {pool.size()}")
        print(f"  Checked out: {pool.checkedout()}")
        print(f"  Overflow: {pool.overflow()}")
```

**解决方案**:
1. 增加连接池大小
2. 检查连接泄露
3. 优化查询超时时间
4. 实现连接重试机制

## 查询执行问题

### 查询超时

**错误示例**:
```
QueryTimeout: Query execution exceeded 30 seconds
```

**诊断步骤**:

1. **检查查询复杂度**
```sql
-- 使用EXPLAIN分析查询计划
EXPLAIN SELECT * FROM large_table WHERE complex_condition;

-- 检查表大小和索引
SELECT 
    table,
    formatReadableSize(sum(bytes)) as size,
    sum(rows) as rows
FROM system.parts 
WHERE table = 'your_table'
GROUP BY table;
```

2. **监控系统资源**
```bash
# 检查CPU和内存使用
htop

# 检查磁盘I/O
iostat -x 1

# 检查数据库负载
clickhouse-client --query="SHOW PROCESSLIST"
```

**优化方案**:
```python
# 1. 调整查询超时
query_request = QueryRequest(
    database="clickhouse",
    query="SELECT * FROM large_table",
    timeout=300  # 5分钟
)

# 2. 分页查询大结果集
query = f"""
SELECT * FROM large_table 
WHERE condition 
LIMIT {limit} OFFSET {offset}
"""

# 3. 使用流式查询
async def stream_query_results(query: str):
    async for batch in execute_streaming_query(query):
        yield batch
```

### SQL语法错误

**常见错误**:
- `Syntax error at position X`
- `Unknown function`
- `Column not found`

**调试技巧**:

1. **简化查询**
```sql
-- 从最基本的查询开始
SELECT 1;
SELECT * FROM table_name LIMIT 1;
-- 逐步增加复杂度
```

2. **检查方言差异**
```python
# ClickHouse特定语法
clickhouse_query = "SELECT toStartOfDay(now()) as today"

# Doris/MySQL语法
doris_query = "SELECT DATE(NOW()) as today"
```

3. **使用查询验证**
```python
from src.query_api.core.query_validator import QueryValidator

validator = QueryValidator()
try:
    validator.validate_query(query)
    print("查询语法有效")
except ValidationError as e:
    print(f"语法错误: {e}")
```

### 内存不足错误

**症状**: "Memory limit exceeded"或OOM错误

**监控内存使用**:
```sql
-- ClickHouse内存监控
SELECT 
    query,
    memory_usage,
    formatReadableSize(memory_usage) as memory_readable
FROM system.processes
WHERE memory_usage > 1000000000  -- > 1GB
ORDER BY memory_usage DESC;
```

**解决方案**:
1. **增加查询内存限制**
```sql
-- ClickHouse设置
SET max_memory_usage = 10000000000;  -- 10GB
SET max_bytes_before_external_group_by = 20000000000;  -- 20GB
```

2. **优化查询**
```sql
-- 使用列筛选
SELECT col1, col2 FROM table  -- 不要使用 SELECT *

-- 添加过滤条件
SELECT * FROM table WHERE date >= '2024-01-01'

-- 使用聚合后的结果
SELECT sum(value) FROM table GROUP BY date
```

## 认证授权问题

### API密钥失效

**症状**: 之前有效的API密钥现在返回401错误

**检查步骤**:

1. **验证密钥状态**
```python
# 检查密钥是否过期
python scripts/check_api_key.py --key "your-api-key"
```

2. **查看密钥信息**
```bash
# 使用管理员密钥查看所有密钥
curl -H "X-API-Key: admin-key" http://localhost:8000/api/v1/auth/keys
```

3. **检查作用域权限**
```python
# 验证密钥权限是否足够
required_scopes = ["read", "write"]
if not key_info.has_scopes(required_scopes):
    print("权限不足")
```

### 权限提升攻击

**检测异常行为**:
```python
# 监控权限提升尝试
async def detect_privilege_escalation():
    logs = await get_audit_logs(
        event_type="permission_denied",
        time_range="1h"
    )
    
    # 检查频繁的权限拒绝
    user_attempts = {}
    for log in logs:
        user = log.get("user_id")
        if user:
            user_attempts[user] = user_attempts.get(user, 0) + 1
    
    # 报告可疑活动
    for user, count in user_attempts.items():
        if count > 10:  # 阈值
            await alert_security_team(f"用户 {user} 有 {count} 次权限提升尝试")
```

## 性能问题

### 响应时间过长

**诊断工具**:

1. **请求追踪**
```python
import time
from functools import wraps

def trace_execution(func):
    @wraps(func)
    async def wrapper(*args, **kwargs):
        start = time.time()
        result = await func(*args, **kwargs)
        duration = time.time() - start
        print(f"{func.__name__} 执行时间: {duration:.3f}s")
        return result
    return wrapper

@trace_execution
async def execute_query(query_request):
    # 查询执行逻辑
    pass
```

2. **分析慢查询**
```python
# 记录慢查询
class SlowQueryLogger:
    def __init__(self, threshold: float = 1.0):
        self.threshold = threshold
    
    async def log_if_slow(self, query: str, duration: float):
        if duration > self.threshold:
            logger.warning(f"慢查询检测: {duration:.3f}s - {query[:100]}")
            
            # 保存到慢查询日志
            await self.save_slow_query({
                "query": query,
                "duration": duration,
                "timestamp": datetime.utcnow()
            })
```

**优化策略**:

1. **查询缓存**
```python
from functools import lru_cache
import hashlib

# 内存缓存（小结果集）
@lru_cache(maxsize=1000)
def get_cached_result(query_hash: str):
    # 实现缓存逻辑
    pass

# Redis缓存（大结果集）
async def get_or_cache_result(query: str, ttl: int = 3600):
    cache_key = f"query:{hashlib.md5(query.encode()).hexdigest()}"
    
    # 尝试从缓存获取
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)
    
    # 执行查询并缓存
    result = await execute_query(query)
    await redis.setex(cache_key, ttl, json.dumps(result, default=str))
    
    return result
```

2. **连接池调优**
```yaml
# config.yaml
databases:
  clickhouse:
    pool:
      size: 20              # 根据并发需求调整
      max_overflow: 10      # 临时连接数
      timeout: 30           # 获取连接超时
      recycle: 3600         # 连接回收时间
      pre_ping: true        # 健康检查
```

### 内存泄露

**检测内存泄露**:
```python
import psutil
import gc
import tracemalloc

# 启动内存追踪
tracemalloc.start()

async def monitor_memory():
    """监控内存使用"""
    process = psutil.Process()
    
    while True:
        memory_info = process.memory_info()
        print(f"内存使用: RSS={memory_info.rss/1024/1024:.1f}MB")
        
        # 获取内存快照
        snapshot = tracemalloc.take_snapshot()
        top_stats = snapshot.statistics('lineno')
        
        print("内存使用Top 3:")
        for stat in top_stats[:3]:
            print(f"  {stat}")
        
        await asyncio.sleep(60)

# 强制垃圾回收
async def cleanup_memory():
    """定期清理内存"""
    collected = gc.collect()
    print(f"垃圾回收: 清理了 {collected} 个对象")
```

## 监控和日志

### 日志分析

**常用日志查询**:
```bash
# 查看错误日志
grep "ERROR" logs/app.log | tail -50

# 查看慢查询
grep "slow_query" logs/app.log | tail -20

# 统计错误类型
grep "ERROR" logs/app.log | cut -d':' -f4 | sort | uniq -c

# 查看特定时间范围的日志
sed -n '/2024-01-24 10:00/,/2024-01-24 11:00/p' logs/app.log
```

**结构化日志查询** (如果使用JSON格式):
```bash
# 使用jq解析JSON日志
cat logs/app.log | jq 'select(.level=="ERROR") | {time: .timestamp, error: .message}'

# 统计各级别日志数量
cat logs/app.log | jq -r '.level' | sort | uniq -c

# 查看特定用户的活动
cat logs/app.log | jq 'select(.user_id=="12345") | {time: .timestamp, action: .action}'
```

### 指标监控

**关键指标检查**:
```python
# 检查服务指标
import requests

def check_service_metrics():
    response = requests.get("http://localhost:8000/metrics")
    metrics = response.text
    
    # 解析关键指标
    for line in metrics.split('\n'):
        if 'http_requests_total' in line:
            print(line)
        if 'http_request_duration_seconds' in line:
            print(line)
        if 'db_connections_active' in line:
            print(line)
```

### 告警配置

**Prometheus告警规则**:
```yaml
# alerts.yml
groups:
  - name: query_api_alerts
    rules:
      - alert: HighErrorRate
        expr: rate(http_requests_total{status=~"5.."}[5m]) > 0.1
        for: 2m
        annotations:
          summary: "API错误率过高"
          description: "5分钟内5xx错误率超过10%"
      
      - alert: DatabaseConnectionFailure
        expr: up{job="clickhouse"} == 0 or up{job="doris"} == 0
        for: 1m
        annotations:
          summary: "数据库连接失败"
          description: "无法连接到数据库服务"
```

## 集群部署问题

### Kubernetes部署故障

**Pod无法启动**:
```bash
# 检查Pod状态
kubectl get pods -n query-api

# 查看Pod详细信息
kubectl describe pod query-api-xxx -n query-api

# 查看Pod日志
kubectl logs query-api-xxx -n query-api --previous
```

**常见问题**:
1. **镜像拉取失败**
```bash
# 检查镜像仓库访问
docker pull your-registry/query-api:latest

# 检查imagePullSecrets配置
kubectl get secrets -n query-api
```

2. **配置错误**
```bash
# 检查ConfigMap
kubectl get configmap query-api-config -n query-api -o yaml

# 检查Secret
kubectl get secret query-api-secrets -n query-api -o yaml
```

3. **资源不足**
```bash
# 检查节点资源
kubectl top nodes

# 检查Pod资源使用
kubectl top pods -n query-api
```

### 负载均衡问题

**请求分发不均**:
```bash
# 检查Service端点
kubectl get endpoints query-api-service -n query-api

# 检查Ingress配置
kubectl describe ingress query-api-ingress -n query-api
```

**解决方案**:
```yaml
# service.yaml - 会话亲和性配置
apiVersion: v1
kind: Service
spec:
  sessionAffinity: ClientIP
  sessionAffinityConfig:
    clientIP:
      timeoutSeconds: 10800
```

### 自动扩缩容问题

**HPA不工作**:
```bash
# 检查HPA状态
kubectl get hpa -n query-api

# 检查metrics-server
kubectl top nodes
kubectl top pods -n query-api

# 查看HPA详细信息
kubectl describe hpa query-api-hpa -n query-api
```

**调试扩缩容**:
```yaml
# hpa.yaml - 降低扩缩容阈值用于测试
spec:
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 30  # 降低到30%便于测试
```

## 紧急响应程序

### 服务完全不可用

**立即响应**:
1. 检查基础设施（网络、DNS）
2. 重启服务
3. 检查依赖服务状态
4. 如必要，启用维护页面

```bash
# 快速重启脚本
#!/bin/bash
echo "紧急重启Universal Query API..."

# Docker环境
docker restart universal-query-api

# Kubernetes环境
kubectl rollout restart deployment/query-api -n query-api

# 验证重启
sleep 30
curl -f http://localhost:8000/health || echo "服务仍不可用"
```

### 数据库性能严重下降

**应急措施**:
1. 启用查询缓存
2. 限制并发查询数
3. 临时禁用非关键功能
4. 联系DBA进行数据库优化

```python
# 紧急限流
class EmergencyThrottler:
    def __init__(self, max_concurrent: int = 5):
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.enabled = False
    
    async def __aenter__(self):
        if self.enabled:
            await self.semaphore.acquire()
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.enabled:
            self.semaphore.release()

# 使用方式
throttler = EmergencyThrottler()
throttler.enabled = True  # 紧急启用

async def execute_query_with_throttling(query):
    async with throttler:
        return await execute_query(query)
```

### 安全事件响应

**检测到攻击**:
1. 立即阻止可疑IP
2. 撤销可疑API密钥
3. 启用额外日志记录
4. 通知安全团队

```python
# 紧急IP封禁
async def emergency_block_ip(ip_address: str):
    # 添加到黑名单
    await redis.sadd("blocked_ips", ip_address)
    
    # 记录封禁事件
    logger.critical(f"紧急封禁IP: {ip_address}")
    
    # 通知管理员
    await send_security_alert(f"IP {ip_address} 已被紧急封禁")

# 批量撤销API密钥
async def revoke_suspicious_keys(key_patterns: list):
    for pattern in key_patterns:
        keys = await find_api_keys_by_pattern(pattern)
        for key in keys:
            await revoke_api_key(key.id)
            logger.warning(f"撤销可疑密钥: {key.name}")
```

---

**记住**: 故障排查时保持冷静，系统性地分析问题，记录所有操作步骤，以便后续优化。

**最后更新**: 2025-01-24  
**版本**: 1.0.0