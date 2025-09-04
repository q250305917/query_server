# Universal Query API 接口文档

## 概述

Universal Query API 是一个通用的查询API服务，支持多种数据源的SQL查询构建、验证和执行。该API提供完整的认证和授权机制。

**基础URL**: `http://127.0.0.1:8001`  
**API版本**: `v1`

## 认证

API使用API密钥进行认证。支持两种认证方式：

### 1. X-API-Key 头部
```bash
X-API-Key: your_api_key_here
```

### 2. Authorization Bearer 头部
```bash
Authorization: Bearer your_api_key_here
```

## API端点

### 1. 健康检查

获取API服务的健康状态和基本信息。

**端点**: `GET /api/v1/health`  
**认证**: 不需要  
**权限**: 无

#### 请求示例
```bash
curl -X GET "http://127.0.0.1:8001/api/v1/health"
```

#### 响应示例
```json
{
  "status": "healthy",
  "timestamp": 1756047837.648653,
  "version": "1.0.0",
  "service": "Universal Query API",
  "stats": {
    "total_requests": 1,
    "successful_requests": 1,
    "failed_requests": 0,
    "dry_run_requests": 0,
    "execution_requests": 0,
    "success_rate": 1.0,
    "failure_rate": 0.0
  },
  "components": {
    "sql_builder": "operational",
    "dialect_translator": "operational"
  }
}
```

### 2. 服务统计信息

获取API服务的详细统计信息和配置。

**端点**: `GET /api/v1/stats`  
**认证**: 需要API密钥  
**权限**: `config:read`

#### 请求示例

使用X-API-Key头部：
```bash
curl -X GET "http://127.0.0.1:8001/api/v1/stats" \
  -H "X-API-Key: uqapi_RgnKca5u0ChusVZujfw0hovXmO2bO3GU96Fxc_s8esRoqrKvKgHZ8itbYwE"
```

使用Authorization头部：
```bash
curl -X GET "http://127.0.0.1:8001/api/v1/stats" \
  -H "Authorization: Bearer uqapi_RgnKca5u0ChusVZujfw0hovXmO2bO3GU96Fxc_s8esRoqrKvKgHZ8itbYwE"
```

#### 响应示例
```json
{
  "service_stats": {
    "total_requests": 0,
    "successful_requests": 0,
    "failed_requests": 0,
    "dry_run_requests": 0,
    "execution_requests": 0,
    "success_rate": 0.0,
    "failure_rate": 0.0
  },
  "builder_info": {
    "version": "1.3.0",
    "supported_dialects": [
      "mysql",
      "clickhouse",
      "postgresql",
      "sqlite"
    ]
  },
  "dialect_factory": {
    "available_translators": ["sqlglot"],
    "supported_conversions": [
      "mysql->clickhouse",
      "clickhouse->mysql",
      "mysql->postgresql",
      "postgresql->mysql"
    ]
  }
}
```

### 3. 查询执行

执行SQL查询构建和可选的实际执行。

**端点**: `POST /api/v1/query`  
**认证**: 可选（无认证时仅支持干运行）  
**权限**: 
- `query:read` (干运行模式)
- `query:execute` (实际执行模式)

#### 请求参数

| 参数 | 类型 | 必需 | 描述 |
|------|------|------|------|
| data_source | string | 是 | 数据源类型 (mysql, postgresql, clickhouse, sqlite) |
| dry_run | boolean | 否 | 是否仅执行干运行 (默认: true) |
| query | object | 是 | 查询结构体 |

#### 查询结构体参数

**SELECT 查询**:
```json
{
  "select": {
    "fields": [
      {"field": "column_name"},
      {"field": "column2", "alias": "col2"}
    ]
  },
  "from": {
    "source": {"table": "table_name"}
  },
  "where": {
    "condition": {
      "field": "column_name",
      "operator": "eq|neq|gt|gte|lt|lte|in|notIn|like|notLike|ilike|notIlike|isNull|isNotNull|between|notBetween|exists|notExists",
      "value": "value"
    }
  }
}
```

#### 请求示例

简单查询（无认证干运行）：
```bash
curl -X POST "http://127.0.0.1:8001/api/v1/query" \
  -H "Content-Type: application/json" \
  -d '{
    "data_source": "mysql",
    "dry_run": true,
    "query": {
      "select": {
        "fields": [{"field": "id"}]
      },
      "from": {
        "source": {"table": "users"}
      }
    }
  }'
```

复杂查询（带认证）：
```bash
curl -X POST "http://127.0.0.1:8001/api/v1/query" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: uqapi_RgnKca5u0ChusVZujfw0hovXmO2bO3GU96Fxc_s8esRoqrKvKgHZ8itbYwE" \
  -d '{
    "data_source": "mysql",
    "dry_run": true,
    "query": {
      "select": {
        "fields": [
          {"field": "id"},
          {"field": "name"}
        ]
      },
      "from": {
        "source": {"table": "users"}
      },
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

#### 响应示例

成功响应：
```json
{
  "request_id": "req_e7c9298f1c2a",
  "mode": "dryRun",
  "status": "success",
  "sql_result": {
    "sql": "SELECT `id`, `name` FROM `users` WHERE `status` = :param_1",
    "parameters": {
      "param_1": "active"
    },
    "dialect": "mysql",
    "translation_applied": false,
    "translation_warnings": [],
    "tables_referenced": ["users"],
    "estimated_complexity": 1
  },
  "execution_result": null,
  "validation_result": null,
  "processing_time": 0.0013000965118408203,
  "timestamp": "2025-08-24T15:04:23.662969",
  "metadata": {
    "api_version": "1.0.0",
    "server_info": "Universal Query API v2.0.0",
    "target_dialect": "mysql",
    "source_dialect": "standard"
  }
}
```

## 错误响应

### 401 - 未授权
当未提供API密钥或API密钥无效时：

```json
{
  "detail": {
    "error": "API_KEY_REQUIRED",
    "message": "API key is required for this operation",
    "required_permission": "config:read"
  }
}
```

无效API密钥格式：
```bash
curl -X GET "http://127.0.0.1:8001/api/v1/stats" \
  -H "X-API-Key: invalid_key"
```

```json
{
  "detail": {
    "error": "INVALID_API_KEY",
    "message": "Invalid API key format",
    "details": {}
  }
}
```

### 403 - 权限不足
当API密钥缺少所需权限时：

```json
{
  "detail": {
    "error": "INSUFFICIENT_PERMISSION",
    "message": "This operation requires 'query:execute' permission",
    "required_permission": "query:execute"
  }
}
```

### 422 - 请求参数验证错误
当请求参数不符合要求时：

```json
{
  "detail": [
    {
      "type": "missing",
      "loc": ["body", "query", "from"],
      "msg": "Field required",
      "input": {...}
    }
  ]
}
```

## 支持的操作符

查询条件中支持的操作符：

| 操作符 | 描述 | 示例 |
|--------|------|------|
| eq | 等于 | `{"operator": "eq", "value": "active"}` |
| neq | 不等于 | `{"operator": "neq", "value": "inactive"}` |
| gt | 大于 | `{"operator": "gt", "value": 18}` |
| gte | 大于等于 | `{"operator": "gte", "value": 18}` |
| lt | 小于 | `{"operator": "lt", "value": 65}` |
| lte | 小于等于 | `{"operator": "lte", "value": 65}` |
| in | 在列表中 | `{"operator": "in", "value": ["admin", "user"]}` |
| notIn | 不在列表中 | `{"operator": "notIn", "value": ["banned"]}` |
| like | 模糊匹配 | `{"operator": "like", "value": "%john%"}` |
| notLike | 不匹配 | `{"operator": "notLike", "value": "%test%"}` |
| ilike | 不区分大小写匹配 | `{"operator": "ilike", "value": "%JOHN%"}` |
| notIlike | 不区分大小写不匹配 | `{"operator": "notIlike", "value": "%TEST%"}` |
| isNull | 为空 | `{"operator": "isNull"}` |
| isNotNull | 不为空 | `{"operator": "isNotNull"}` |
| between | 区间 | `{"operator": "between", "value": [18, 65]}` |
| notBetween | 不在区间 | `{"operator": "notBetween", "value": [0, 17]}` |

## 支持的数据源

- **mysql**: MySQL数据库
- **postgresql**: PostgreSQL数据库  
- **clickhouse**: ClickHouse数据库
- **sqlite**: SQLite数据库

## API密钥权限

API密钥支持以下权限：

- **query:read**: 查询读取权限（干运行模式）
- **query:execute**: 查询执行权限（实际执行）
- **config:read**: 配置读取权限（访问统计信息）
- **config:write**: 配置写入权限（修改配置）
- **admin**: 管理员权限（所有操作）

## 测试示例脚本

您可以使用以下脚本来测试所有API端点：

```bash
#!/bin/bash

# 设置基础URL和API密钥
BASE_URL="http://127.0.0.1:8001"
API_KEY="uqapi_RgnKca5u0ChusVZujfw0hovXmO2bO3GU96Fxc_s8esRoqrKvKgHZ8itbYwE"

echo "🚀 Universal Query API 测试"
echo "=========================="

# 1. 健康检查
echo "1. 测试健康检查端点..."
curl -X GET "$BASE_URL/api/v1/health" | jq '.'
echo -e "\n"

# 2. 无认证访问统计（应该失败）
echo "2. 测试无认证访问统计端点（应该返回401）..."
curl -X GET "$BASE_URL/api/v1/stats"
echo -e "\n"

# 3. 有效API密钥访问统计
echo "3. 测试有效API密钥访问统计端点..."
curl -X GET "$BASE_URL/api/v1/stats" -H "X-API-Key: $API_KEY" | jq '.'
echo -e "\n"

# 4. 无效API密钥测试
echo "4. 测试无效API密钥（应该返回401）..."
curl -X GET "$BASE_URL/api/v1/stats" -H "X-API-Key: invalid_key"
echo -e "\n"

# 5. 简单查询测试
echo "5. 测试简单查询（干运行，无认证）..."
curl -X POST "$BASE_URL/api/v1/query" \
  -H "Content-Type: application/json" \
  -d '{
    "data_source": "mysql",
    "dry_run": true,
    "query": {
      "select": {"fields": [{"field": "id"}]},
      "from": {"source": {"table": "users"}}
    }
  }' | jq '.'
echo -e "\n"

# 6. 复杂查询测试
echo "6. 测试复杂查询（带认证）..."
curl -X POST "$BASE_URL/api/v1/query" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "data_source": "mysql",
    "dry_run": true,
    "query": {
      "select": {
        "fields": [
          {"field": "id"},
          {"field": "name"},
          {"field": "email"}
        ]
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
  }' | jq '.'

echo -e "\n✅ 所有测试完成！"
```

## 注意事项

1. **开发环境**: 当前配置为开发环境，某些端点在无认证时允许访问
2. **生产部署**: 在生产环境中建议启用严格的认证模式
3. **API密钥管理**: 请妥善保管您的API密钥，避免在公共代码库中暴露
4. **速率限制**: API密钥可能有速率限制，请查看具体的密钥配置
5. **错误处理**: 请根据HTTP状态码和错误详情进行适当的错误处理

## 联系信息

如有问题或需要支持，请联系API维护团队。