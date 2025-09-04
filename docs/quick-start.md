# Universal Query API 快速入门指南

欢迎使用Universal Query API！本指南将帮助您在5分钟内开始使用我们的API。

## 📋 目录

1. [概述](#概述)
2. [获取API密钥](#获取API密钥)
3. [第一个API调用](#第一个API调用)
4. [使用查询构建器](#使用查询构建器)
5. [方言转换](#方言转换)
6. [Python SDK使用](#Python-SDK使用)
7. [下一步](#下一步)

---

## 概述

Universal Query API是一个强大的统一查询接口，支持：

✅ **结构化查询构建** - 使用JSON结构描述复杂SQL  
✅ **多数据库方言转换** - MySQL、ClickHouse、PostgreSQL等  
✅ **三种执行模式** - DryRun、Validate、Execute  
✅ **API密钥认证** - 安全的认证机制  
✅ **完整文档** - 详细的API文档和示例  

### 🌐 支持的数据库

| 数据库 | 方言标识 | 版本要求 |
|--------|----------|----------|
| MySQL | `mysql` | 8.0+ |
| ClickHouse | `clickhouse` | 21.0+ |
| PostgreSQL | `postgresql` | 12.0+ |
| SQLite | `sqlite` | 3.35+ |
| Standard SQL | `standard` | - |

---

## 获取API密钥

### 方式1: 联系管理员

联系您的系统管理员获取API密钥，需要提供：
- 应用名称
- 所需权限（通常是`QUERY_READ`）
- 密钥有效期

### 方式2: 自助生成（如有权限）

如果您有管理员权限，可以自助生成：

```bash
curl -X POST "http://localhost:8000/api/v1/auth/keys" \
     -H "Content-Type: application/json" \
     -H "X-API-Key: admin-api-key-here" \
     -d '{
       "name": "my-first-key",
       "permissions": ["QUERY_READ"],
       "expires_in_days": 30,
       "description": "我的第一个API密钥"
     }'
```

### 密钥格式

API密钥格式如下：
```
uqa_dev_1642951234567abcdef1234567890abcdef
```

**⚠️ 请妥善保管您的API密钥，不要在代码中硬编码！**

---

## 第一个API调用

让我们从最简单的健康检查开始：

### 1. 健康检查（无需认证）

```bash
curl -X GET "http://localhost:8000/api/v1/health"
```

**预期响应:**
```json
{
  "status": "healthy",
  "version": "2.0.0",
  "service": "Universal Query API"
}
```

### 2. 简单查询（需要认证）

```bash
curl -X POST "http://localhost:8000/api/v1/query" \
     -H "Content-Type: application/json" \
     -H "X-API-Key: your-api-key-here" \
     -d '{
       "query": {
         "select": {
           "fields": [
             {"field": "id"},
             {"field": "name"}
           ]
         },
         "from_clause": {
           "source": {"table": "users"}
         }
       },
       "mode": "dryRun",
       "target_dialect": "mysql"
     }'
```

**预期响应:**
```json
{
  "request_id": "req_1642951234567_abc123",
  "mode": "dryRun",
  "status": "success",
  "sql_result": {
    "sql": "SELECT id, name FROM users",
    "parameters": [],
    "dialect": "mysql",
    "tables_referenced": ["users"]
  },
  "processing_time": 0.045
}
```

🎉 **恭喜！您已经成功调用了API！**

---

## 使用查询构建器

现在让我们构建一个更复杂的查询：

### 带WHERE条件的查询

```bash
curl -X POST "http://localhost:8000/api/v1/query" \
     -H "Content-Type: application/json" \
     -H "X-API-Key: your-api-key-here" \
     -d '{
       "query": {
         "select": {
           "fields": [
             {"field": "id"},
             {"field": "name", "alias": "user_name"},
             {"field": "email"}
           ]
         },
         "from_clause": {
           "source": {"table": "users", "alias": "u"}
         },
         "where": {
           "condition": {
             "field": "u.active",
             "operator": "EQ",
             "value": true
           }
         },
         "order_by": {
           "fields": [
             {"field": "u.name", "direction": "ASC"}
           ]
         },
         "limit": 10
       },
       "mode": "dryRun",
       "target_dialect": "mysql"
     }'
```

### JOIN查询示例

```bash
curl -X POST "http://localhost:8000/api/v1/query" \
     -H "Content-Type: application/json" \
     -H "X-API-Key: your-api-key-here" \
     -d '{
       "query": {
         "select": {
           "fields": [
             {"field": "u.name", "alias": "user_name"},
             {"field": "COUNT(o.id)", "alias": "order_count"}
           ]
         },
         "from_clause": {
           "source": {"table": "users", "alias": "u"}
         },
         "joins": [
           {
             "type": "LEFT",
             "target": {"table": "orders", "alias": "o"},
             "on": {
               "field": "u.id",
               "operator": "EQ",
               "value": {"field": "o.user_id"}
             }
           }
         ],
         "group_by": {
           "fields": ["u.id", "u.name"]
         },
         "having": {
           "condition": {
             "field": "COUNT(o.id)",
             "operator": "GT",
             "value": 0
           }
         },
         "order_by": {
           "fields": [
             {"field": "order_count", "direction": "DESC"}
           ]
         }
       },
       "mode": "dryRun",
       "target_dialect": "mysql"
     }'
```

---

## 方言转换

Universal Query API的一个强大功能是数据库方言转换：

### MySQL → ClickHouse 转换

```bash
curl -X POST "http://localhost:8000/api/v1/query" \
     -H "Content-Type: application/json" \
     -H "X-API-Key: your-api-key-here" \
     -d '{
       "query": {
         "select": {
           "fields": [
             {"field": "user_id"},
             {"field": "COUNT(*)", "alias": "order_count"},
             {"field": "SUM(amount)", "alias": "total_amount"}
           ]
         },
         "from_clause": {
           "source": {"table": "orders"}
         },
         "where": {
           "condition": {
             "field": "created_at",
             "operator": "GTE",
             "value": "2024-01-01"
           }
         },
         "group_by": {
           "fields": ["user_id"]
         }
       },
       "mode": "dryRun",
       "source_dialect": "mysql",
       "target_dialect": "clickhouse"
     }'
```

**响应会包含转换信息:**
```json
{
  "sql_result": {
    "sql": "SELECT user_id, COUNT(*) AS order_count, SUM(amount) AS total_amount FROM orders WHERE created_at >= '2024-01-01' GROUP BY user_id",
    "dialect": "clickhouse",
    "translation_applied": true,
    "translation_warnings": [
      "ClickHouse建议使用具体的聚合函数而不是COUNT(*)"
    ]
  }
}
```

### 查询验证

使用`validate`模式检查查询有效性：

```bash
curl -X POST "http://localhost:8000/api/v1/query" \
     -H "Content-Type: application/json" \
     -H "X-API-Key: your-api-key-here" \
     -d '{
       "query": {
         "select": {
           "fields": [{"field": "name"}]
         },
         "from_clause": {
           "source": {"table": "users"}
         }
       },
       "mode": "validate",
       "target_dialect": "mysql"
     }'
```

---

## Python SDK使用

我们提供了Python SDK让集成更加简单：

### 1. 下载SDK

```bash
# 下载SDK模板
curl -O "http://localhost:8000/docs/sdk/python-client-template.py"
```

### 2. 安装依赖

```bash
pip install aiohttp
```

### 3. 使用示例

```python
import asyncio
from python_client_template import create_client, QueryField

async def main():
    # 创建客户端
    client = create_client(
        base_url="http://localhost:8000",
        api_key="your-api-key-here"
    )
    
    # 健康检查
    health = await client.get_health()
    print(f"服务状态: {health['status']}")
    
    # 构建查询
    query = (client.query()
            .select_fields([
                QueryField("id"),
                QueryField("name", alias="user_name"),
                QueryField("email")
            ])
            .from_table("users", alias="u")
            .where_condition("u.active", "EQ", True)
            .limit_rows(10))
    
    # 执行查询
    result = await client.dry_run_query(query, target_dialect="mysql")
    
    print(f"生成的SQL: {result['sql_result']['sql']}")
    print(f"请求ID: {result['request_id']}")

# 运行
asyncio.run(main())
```

### 4. 错误处理

```python
from python_client_template import (
    AuthenticationError, PermissionError, 
    ValidationError, ServerError
)

try:
    result = await client.dry_run_query(query)
except AuthenticationError as e:
    print(f"认证失败: {e.message}")
except PermissionError as e:
    print(f"权限不足: {e.message}")
except ValidationError as e:
    print(f"查询验证失败: {e.message}")
except ServerError as e:
    print(f"服务器错误: {e.message}")
```

---

## 下一步

🎯 现在您已经掌握了基础用法，可以探索更多功能：

### 🔍 深入学习
- [完整API文档](http://localhost:8000/docs) - 交互式文档和测试
- [API示例集合](./api-examples.md) - 更多详细示例
- [认证指南](./authentication-guide.md) - 深入了解认证机制

### 🛠️ 高级功能
- **窗口函数**: 支持RANK()、ROW_NUMBER()等
- **CTE查询**: 支持WITH子句和递归查询
- **子查询**: 支持嵌套查询和相关子查询
- **复杂条件**: 支持AND/OR组合条件

### 📊 监控和运维
```bash
# 获取服务统计
curl -X GET "http://localhost:8000/api/v1/stats" \
     -H "X-API-Key: your-api-key-here"

# 获取数据源信息
curl -X GET "http://localhost:8000/api/v1/config/datasources" \
     -H "X-API-Key: your-api-key-here"
```

### 🔧 开发工具
- **Swagger UI**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc**: [http://localhost:8000/redoc](http://localhost:8000/redoc)
- **OpenAPI规范**: [http://localhost:8000/openapi.json](http://localhost:8000/openapi.json)

### 💡 最佳实践
1. **使用环境变量**存储API密钥
2. **实施重试机制**处理网络异常
3. **启用请求日志**便于调试
4. **定期轮换API密钥**保证安全
5. **使用dryRun模式**验证查询后再执行

---

## 🆘 需要帮助？

- **文档**: [完整文档](https://docs.universalqueryapi.com)
- **支持邮箱**: support@universalqueryapi.com  
- **GitHub Issue**: [提交问题](https://github.com/universalqueryapi/api/issues)
- **API状态页面**: [status.universalqueryapi.com](https://status.universalqueryapi.com)

---

## 🎉 欢迎反馈

如果这个快速入门指南对您有帮助，或者您有任何改进建议，请告诉我们！

开始您的Universal Query API之旅吧！ 🚀