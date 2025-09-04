# Universal Query API 监控系统

这个目录包含Universal Query API的完整监控解决方案，包括Prometheus指标收集、Grafana可视化和AlertManager告警管理。

## 目录结构

```
monitoring/
├── docker-compose.monitoring.yml  # 完整监控堆栈部署
├── prometheus/                     # Prometheus配置
│   ├── prometheus.yml             # 主配置文件
│   ├── alert_rules.yml           # 告警规则
│   └── alertmanager.yml          # 告警管理配置
├── grafana/                       # Grafana配置
│   ├── dashboards/               # 仪表板配置
│   │   ├── universal-query-api-overview.json
│   │   └── database-connection-pools.json
│   └── provisioning/             # 自动配置
│       ├── datasources/
│       └── dashboards/
└── README.md                     # 本文件
```

## 监控指标

### HTTP请求指标
- `http_requests_total` - HTTP请求总数（按方法、端点、状态码）
- `http_request_duration_seconds` - HTTP请求响应时间分布
- `active_requests` - 当前活跃请求数

### 数据库连接池指标
- `db_pool_active_connections` - 活跃连接数
- `db_pool_idle_connections` - 空闲连接数
- `db_pool_wait_time_seconds` - 连接获取等待时间分布

### 查询执行指标
- `query_execution_total` - 查询执行总数（按数据库类型、查询类型、状态）
- `query_execution_duration_seconds` - 查询执行时间分布
- `query_result_rows` - 查询结果行数分布

### 错误和系统指标
- `errors_total` - 系统错误总数（按错误类型、组件）
- `app_info` - 应用基本信息

## 快速启动

### 1. 启动完整监控堆栈

```bash
# 在项目根目录下
cd monitoring
docker-compose -f docker-compose.monitoring.yml up -d
```

这会启动以下服务：
- Universal Query API (端口8000)
- Prometheus (端口9090)
- Grafana (端口3000)
- AlertManager (端口9093)
- ClickHouse (端口8123/9000)
- MySQL (端口3306)

### 2. 访问监控界面

- **Grafana仪表板**: http://localhost:3000
  - 用户名: admin
  - 密码: admin123
  
- **Prometheus**: http://localhost:9090
- **AlertManager**: http://localhost:9093
- **API端点**: http://localhost:8000
- **API指标**: http://localhost:8000/metrics

### 3. 导入仪表板

仪表板会自动加载，包括：
- **Universal Query API - 概览**: 系统整体监控
- **数据库连接池监控**: 详细的连接池监控

## 告警配置

### 已配置的告警规则

1. **API告警**
   - HTTP错误率过高 (>5%)
   - API响应时间过长 (95th > 2s)
   - 活跃请求数过多 (>100)

2. **数据库告警**
   - 连接池近乎耗尽 (利用率>90%)
   - 连接获取等待时间过长 (95th > 0.5s)
   - 查询执行错误率过高 (>10%)
   - 查询执行时间过长 (95th > 10s)

3. **系统告警**
   - 服务下线
   - 系统错误率过高 (>1/s)

### 告警通知

默认配置使用webhook通知，你可以修改`prometheus/alertmanager.yml`来配置：
- 邮件通知
- Slack通知
- 企业微信通知
- 自定义webhook

## 性能调优建议

### 1. 指标保留策略

Prometheus默认保留15天的数据。如需调整：

```yaml
# 在docker-compose.monitoring.yml中修改
command:
  - '--storage.tsdb.retention.time=30d'  # 保留30天
```

### 2. 采集间隔优化

根据需要调整采集频率：

```yaml
# prometheus.yml
scrape_configs:
  - job_name: 'universal-query-api'
    scrape_interval: 15s  # 15秒采集一次
```

### 3. 仪表板性能优化

对于高流量环境，建议：
- 使用较长的时间范围查询
- 减少实时刷新频率
- 使用recording rules预计算指标

## 自定义监控

### 1. 添加自定义指标

```python
from src.query_api.monitoring.metrics import get_metrics_registry

# 在你的代码中
registry = get_metrics_registry()
registry.record_custom_metric("my_custom_counter", labels={"type": "custom"})
```

### 2. 创建自定义仪表板

1. 在Grafana中创建新仪表板
2. 导出JSON配置
3. 保存到`grafana/dashboards/`目录
4. 重启Grafana容器

### 3. 添加自定义告警

编辑`prometheus/alert_rules.yml`：

```yaml
- alert: MyCustomAlert
  expr: my_custom_metric > 10
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "自定义告警触发"
    description: "自定义指标超过阈值"
```

## 故障排查

### 1. 指标收集问题

检查API是否正确暴露指标：
```bash
curl http://localhost:8000/metrics
```

### 2. Prometheus连接问题

检查Prometheus targets状态：
http://localhost:9090/targets

### 3. 告警问题

检查AlertManager状态：
http://localhost:9093/#/status

### 4. 仪表板数据问题

1. 检查数据源连接状态
2. 验证PromQL查询语法
3. 检查时间范围设置

## 生产环境部署

### 1. 安全配置

- 修改默认密码
- 配置HTTPS
- 限制网络访问
- 配置认证

### 2. 高可用部署

- Prometheus集群
- Grafana负载均衡  
- 持久化存储

### 3. 备份策略

定期备份：
- Grafana配置和仪表板
- Prometheus配置
- 历史监控数据

## 相关文档

- [Prometheus文档](https://prometheus.io/docs/)
- [Grafana文档](https://grafana.com/docs/)
- [AlertManager文档](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [PromQL查询语言](https://prometheus.io/docs/prometheus/latest/querying/basics/)