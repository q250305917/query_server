# Universal Query API - 快速开始

## 🚀 快速开始

Universal Query API 是一个通用的SQL查询构建和执行API服务。

**服务地址**: `http://127.0.0.1:8001`

### 1. 健康检查
```bash
curl -X GET "http://127.0.0.1:8001/api/v1/health"
```

### 2. 简单查询（无需认证）
```bash
curl -X POST "http://127.0.0.1:8001/api/v1/query" \
  -H "Content-Type: application/json" \
  -d '{
    "data_source": "mysql",
    "dry_run": true,
    "query": {
      "select": {"fields": [{"field": "id"}]},
      "from": {"source": {"table": "users"}}
    }
  }'
```

### 3. 带认证的查询
```bash
# 使用您的API密钥
API_KEY="uqapi_RgnKca5u0ChusVZujfw0hovXmO2bO3GU96Fxc_s8esRoqrKvKgHZ8itbYwE"

curl -X POST "http://127.0.0.1:8001/api/v1/query" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "data_source": "mysql", 
    "dry_run": true,
    "query": {
      "select": {
        "fields": [{"field": "id"}, {"field": "name"}]
      },
      "from": {"source": {"table": "users"}},
      "where": {
        "condition": {
          "field": "status",
          "operator": "eq", 
          "value": "active"
        }
      }
    }
  }'
```

### 4. 获取统计信息（需要认证）
```bash
curl -X GET "http://127.0.0.1:8001/api/v1/stats" \
  -H "X-API-Key: $API_KEY"
```

## 📖 完整文档

详细的API文档请查看 [API_Documentation.md](./API_Documentation.md)

## 🧪 测试所有功能

运行自动化测试脚本：
```bash
./test_api_examples.sh
```

## ✨ 主要特性

- ✅ 多数据源支持 (MySQL, PostgreSQL, ClickHouse, SQLite)
- ✅ 干运行模式 (SQL生成和验证)
- ✅ 实际执行模式 (需要认证)
- ✅ 灵活的认证系统 (API密钥)
- ✅ 权限控制 (基于角色的访问)
- ✅ 详细的错误信息
- ✅ 请求追踪和统计