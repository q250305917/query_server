# Docker 容器化开发指南

## 概述

本目录包含Universal Query API的Docker配置文件，支持完整的容器化开发和部署环境。

## 架构组件

### 核心服务
- **query-api**: Universal Query API应用主服务
- **clickhouse**: ClickHouse数据库服务
- **doris-fe**: Apache Doris前端服务（查询层）
- **doris-be**: Apache Doris后端服务（存储层）

### 可选服务
- **redis**: 缓存服务
- **prometheus**: 监控服务

## 快速开始

### 1. 构建和启动所有服务

```bash
# 构建并启动所有服务
docker-compose up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f query-api
```

### 2. 验证服务

```bash
# 检查API健康状态
curl http://localhost:8000/health

# 检查ClickHouse
curl http://localhost:8123/ping

# 检查Doris FE
curl http://localhost:8030/api/show_frontends
```

## 开发模式

### 热重载开发

```bash
# 启动开发模式（仅API服务，映射源码目录）
docker-compose up query-api clickhouse

# 或者创建开发专用的compose文件
cp docker-compose.yml docker-compose.dev.yml
# 编辑dev版本，添加源码映射
```

### 本地开发 + 容器化数据库

```bash
# 只启动数据库服务
docker-compose up -d clickhouse doris-fe doris-be redis

# 本地运行API
python scripts/dev.py serve
```

## 服务端口

| 服务 | 端口 | 用途 |
|------|------|------|
| query-api | 8000 | API服务 |
| clickhouse | 8123, 9000 | HTTP接口, Native接口 |
| doris-fe | 8030, 9030 | Web UI, 查询端口 |
| doris-be | 8040 | Web UI |
| redis | 6379 | 缓存服务 |
| prometheus | 9090 | 监控界面 |

## 配置文件

### ClickHouse
- `clickhouse/config.xml`: 主配置文件
- `clickhouse/users.xml`: 用户和权限配置

### Prometheus
- `prometheus/prometheus.yml`: 监控目标配置

## 数据持久化

所有数据库数据都存储在Docker volumes中：
- `clickhouse_data`: ClickHouse数据
- `doris_fe_data`: Doris FE元数据
- `doris_be_data`: Doris BE数据
- `redis_data`: Redis数据

## 常用命令

### 服务管理

```bash
# 启动所有服务
docker-compose up -d

# 停止所有服务
docker-compose down

# 重启单个服务
docker-compose restart query-api

# 查看服务日志
docker-compose logs -f query-api

# 进入容器shell
docker-compose exec query-api /bin/bash
```

### 数据管理

```bash
# 备份ClickHouse数据
docker-compose exec clickhouse clickhouse-backup create backup-$(date +%Y%m%d)

# 清理所有数据（注意：会删除所有数据）
docker-compose down -v
```

## 故障排除

### 常见问题

1. **端口冲突**
   ```bash
   # 检查端口占用
   netstat -tlnp | grep :8000
   
   # 修改docker-compose.yml中的端口映射
   ```

2. **内存不足**
   ```bash
   # 检查Docker资源限制
   docker system df
   docker system prune
   ```

3. **服务依赖问题**
   ```bash
   # 按顺序启动服务
   docker-compose up -d clickhouse
   docker-compose up -d doris-fe
   docker-compose up -d doris-be
   docker-compose up -d query-api
   ```

### 日志调试

```bash
# 查看所有服务日志
docker-compose logs

# 查看特定服务日志
docker-compose logs query-api

# 实时跟踪日志
docker-compose logs -f --tail=100 query-api
```

## 生产环境注意事项

1. **安全配置**
   - 修改默认密码
   - 限制网络访问
   - 启用TLS/SSL

2. **资源限制**
   - 在docker-compose.yml中添加资源限制
   - 监控资源使用情况

3. **数据备份**
   - 设置定期备份策略
   - 测试恢复流程

4. **监控告警**
   - 配置Prometheus告警规则
   - 集成外部监控系统