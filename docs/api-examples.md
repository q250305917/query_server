# Universal Query API - 完整示例集合

本文档包含Universal Query API的完整请求和响应示例，帮助开发者快速上手使用。

## 🔐 认证方式

所有API请求都需要在请求头中添加有效的API密钥：

```http
X-API-Key: your-api-key-here
```

## 📋 目录

1. [查询请求示例](#查询请求示例)
2. [健康检查](#健康检查)
3. [服务统计](#服务统计)
4. [配置管理](#配置管理)
5. [认证管理](#认证管理)
6. [错误响应](#错误响应)
7. [cURL命令示例](#curl命令示例)

---

## 查询请求示例

### 1. 简单SELECT查询 (DryRun模式)

**请求:**
```http
POST /api/v1/query
Content-Type: application/json
X-API-Key: your-api-key-here

{
  "query": {
    "select": {
      "fields": [
        {"field": "id"},
        {"field": "name", "alias": "user_name"},
        {"field": "email"},
        {"field": "created_at"}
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
  "target_dialect": "mysql",
  "options": {
    "optimize": true,
    "validate_syntax": true
  }
}
```

**响应:**
```json
{
  "request_id": "req_1642951234567_abc123",
  "mode": "dryRun", 
  "status": "success",
  "sql_result": {
    "sql": "SELECT u.id, u.name AS user_name, u.email, u.created_at FROM users u WHERE u.active = ? ORDER BY u.name ASC LIMIT 10",
    "parameters": [true],
    "dialect": "mysql",
    "translation_applied": false,
    "translation_warnings": [],
    "tables_referenced": ["users"],
    "estimated_complexity": "low"
  },
  "processing_time": 0.045,
  "metadata": {
    "api_version": "2.0.0",
    "server_info": "Universal Query API v2.0.0",
    "target_dialect": "mysql"
  }
}
```

### 2. 复杂JOIN查询 (方言转换)

**请求:**
```http
POST /api/v1/query
Content-Type: application/json
X-API-Key: your-api-key-here

{
  "query": {
    "select": {
      "fields": [
        {"field": "u.name", "alias": "user_name"},
        {"field": "COUNT(o.id)", "alias": "order_count"},
        {"field": "SUM(o.amount)", "alias": "total_amount"},
        {"field": "AVG(o.amount)", "alias": "avg_amount"}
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
      },
      {
        "type": "INNER",
        "target": {"table": "products", "alias": "p"},
        "on": {
          "field": "o.product_id",
          "operator": "EQ",
          "value": {"field": "p.id"}
        }
      }
    ],
    "where": {
      "condition": {
        "type": "AND",
        "conditions": [
          {
            "field": "u.active",
            "operator": "EQ",
            "value": true
          },
          {
            "field": "o.created_at",
            "operator": "GTE",
            "value": "2024-01-01"
          }
        ]
      }
    },
    "group_by": {
      "fields": ["u.id", "u.name"]
    },
    "having": {
      "condition": {
        "field": "COUNT(o.id)",
        "operator": "GT",
        "value": 5
      }
    },
    "order_by": {
      "fields": [
        {"field": "total_amount", "direction": "DESC"}
      ]
    },
    "limit": 20
  },
  "mode": "dryRun",
  "target_dialect": "clickhouse",
  "source_dialect": "mysql",
  "options": {
    "optimize": true,
    "preserve_formatting": true
  }
}
```

**响应:**
```json
{
  "request_id": "req_1642951234567_ghi789",
  "mode": "dryRun",
  "status": "success",
  "sql_result": {
    "sql": "SELECT u.name AS user_name, COUNT(o.id) AS order_count, SUM(o.amount) AS total_amount, AVG(o.amount) AS avg_amount FROM users u LEFT JOIN orders o ON u.id = o.user_id INNER JOIN products p ON o.product_id = p.id WHERE u.active = 1 AND o.created_at >= '2024-01-01' GROUP BY u.id, u.name HAVING COUNT(o.id) > 5 ORDER BY total_amount DESC LIMIT 20",
    "parameters": [],
    "dialect": "clickhouse",
    "translation_applied": true,
    "translation_warnings": [
      "ClickHouse建议在GROUP BY中包含所有SELECT的非聚合字段",
      "布尔值被转换为整数类型(1/0)"
    ],
    "tables_referenced": ["users", "orders", "products"],
    "estimated_complexity": "medium"
  },
  "processing_time": 0.089,
  "metadata": {
    "api_version": "2.0.0",
    "server_info": "Universal Query API v2.0.0",
    "target_dialect": "clickhouse",
    "source_dialect": "mysql"
  }
}
```

### 3. 窗口函数查询

**请求:**
```http
POST /api/v1/query
Content-Type: application/json
X-API-Key: your-api-key-here

{
  "query": {
    "select": {
      "fields": [
        {"field": "department"},
        {"field": "employee_name"},
        {"field": "salary"},
        {
          "field": "RANK()",
          "alias": "salary_rank",
          "window": {
            "partition_by": ["department"],
            "order_by": [
              {"field": "salary", "direction": "DESC"}
            ]
          }
        },
        {
          "field": "AVG(salary)",
          "alias": "dept_avg_salary",
          "window": {
            "partition_by": ["department"]
          }
        }
      ]
    },
    "from_clause": {
      "source": {"table": "employees", "alias": "e"}
    },
    "where": {
      "condition": {
        "field": "e.active",
        "operator": "EQ",
        "value": true
      }
    },
    "order_by": {
      "fields": [
        {"field": "department", "direction": "ASC"},
        {"field": "salary_rank", "direction": "ASC"}
      ]
    }
  },
  "mode": "dryRun",
  "target_dialect": "postgresql"
}
```

### 4. 查询验证模式

**请求:**
```http
POST /api/v1/query
Content-Type: application/json
X-API-Key: your-api-key-here

{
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
  "mode": "validate",
  "target_dialect": "standard",
  "options": {
    "strict_mode": true,
    "check_table_existence": false
  }
}
```

**成功响应:**
```json
{
  "request_id": "req_1642951234567_def456",
  "mode": "validate",
  "status": "success",
  "validation_result": {
    "is_valid": true,
    "errors": [],
    "warnings": [
      "建议为大型表添加WHERE条件以提升查询性能"
    ],
    "syntax_valid": true,
    "semantic_valid": true
  },
  "processing_time": 0.023,
  "metadata": {
    "api_version": "2.0.0",
    "server_info": "Universal Query API v2.0.0",
    "target_dialect": "standard"
  }
}
```

**验证失败响应:**
```json
{
  "request_id": "req_1642951234567_jkl012",
  "mode": "validate", 
  "status": "validation_failed",
  "validation_result": {
    "is_valid": false,
    "errors": [
      "SELECT语句缺少必需的字段列表",
      "FROM子句中的表名不能为空"
    ],
    "warnings": [],
    "syntax_valid": false,
    "semantic_valid": false
  },
  "processing_time": 0.015,
  "metadata": {
    "api_version": "2.0.0",
    "server_info": "Universal Query API v2.0.0",
    "target_dialect": "mysql"
  }
}
```

---

## 健康检查

### 获取服务状态

**请求:**
```http
GET /api/v1/health
```

**响应:**
```json
{
  "status": "healthy",
  "timestamp": 1642951234.567,
  "version": "2.0.0",
  "service": "Universal Query API",
  "stats": {
    "dry_run_requests": 1234,
    "validate_requests": 567,
    "execute_requests": 0,
    "success_rate": 0.98,
    "avg_response_time": 0.045
  },
  "components": {
    "sql_builder": "operational",
    "dialect_translator": "operational"
  }
}
```

---

## 服务统计

### 获取详细统计信息

**请求:**
```http
GET /api/v1/stats
X-API-Key: your-api-key-here
```

**响应:**
```json
{
  "service_stats": {
    "dry_run_requests": 1234,
    "validate_requests": 567,
    "execute_requests": 0,
    "success_rate": 0.98,
    "avg_response_time": 0.045,
    "total_errors": 25
  },
  "builder_info": {
    "version": "1.3.0",
    "supported_dialects": ["mysql", "clickhouse", "postgresql", "sqlite"]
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

---

## 配置管理

### 获取数据源列表

**请求:**
```http
GET /api/v1/config/datasources
X-API-Key: your-api-key-here
```

**响应:**
```json
{
  "request_id": "req_datasources_123",
  "total_count": 3,
  "enabled_count": 2,
  "default_datasource": "main_mysql",
  "datasources": [
    {
      "name": "main_mysql",
      "type": "mysql",
      "enabled": true,
      "status": "healthy",
      "host": "mysql.example.com",
      "port": 3306,
      "database": "main_db",
      "connection_count": 5,
      "query_count": 1234,
      "error_count": 2,
      "avg_response_time": 0.045,
      "uptime_percentage": 99.8,
      "description": "主要的MySQL数据库",
      "tags": ["primary", "production"],
      "last_check": "2024-01-23T10:30:00Z"
    }
  ],
  "type_counts": {
    "mysql": 2,
    "clickhouse": 1
  },
  "status_counts": {
    "healthy": 2,
    "warning": 1
  }
}
```

### 系统状态

**请求:**
```http
GET /api/v1/config/status
X-API-Key: your-api-key-here
```

**响应:**
```json
{
  "request_id": "req_status_456",
  "status": "healthy",
  "app_name": "Universal Query API",
  "version": "2.0.0",
  "environment": "production",
  "datasource_summary": {
    "total_datasources": 3,
    "enabled_datasources": 2,
    "healthy_datasources": 2
  },
  "query_service_stats": {
    "dry_run_requests": 1234,
    "validate_requests": 567,
    "success_rate": 0.98
  },
  "uptime": 86400.5
}
```

---

## 认证管理

### 生成新的API密钥

**请求:**
```http
POST /api/v1/auth/keys
Content-Type: application/json
X-API-Key: admin-api-key-here

{
  "name": "development-key",
  "permissions": ["QUERY_READ", "QUERY_EXECUTE"],
  "expires_in_days": 30,
  "description": "开发环境使用的API密钥"
}
```

**响应:**
```json
{
  "request_id": "req_auth_789",
  "key_id": "ak_1642951234567_dev",
  "api_key": "uqa_dev_1642951234567abcdef1234567890abcdef",
  "name": "development-key",
  "permissions": ["QUERY_READ", "QUERY_EXECUTE"],
  "expires_at": "2024-02-22T10:30:00Z",
  "created_at": "2024-01-23T10:30:00Z",
  "description": "开发环境使用的API密钥",
  "status": "active"
}
```

### 列出API密钥

**请求:**
```http
GET /api/v1/auth/keys
X-API-Key: admin-api-key-here
```

**响应:**
```json
{
  "request_id": "req_list_keys_012",
  "keys": [
    {
      "key_id": "ak_1642951234567_dev",
      "name": "development-key",
      "permissions": ["QUERY_READ", "QUERY_EXECUTE"],
      "status": "active",
      "created_at": "2024-01-23T10:30:00Z",
      "expires_at": "2024-02-22T10:30:00Z",
      "last_used_at": "2024-01-23T15:45:00Z",
      "usage_count": 156
    }
  ],
  "total_count": 1,
  "active_count": 1
}
```

---

## 错误响应

### 请求验证错误 (422)

```json
{
  "request_id": "req_1642951234567_error1",
  "status": "validation_error",
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "query.select.fields字段不能为空",
    "field": "query.select.fields",
    "details": {
      "type": "missing",
      "input": null
    }
  },
  "errors": [
    {
      "code": "VALIDATION_ERROR",
      "message": "select.fields是必需字段",
      "field": "query.select.fields"
    }
  ],
  "metadata": {
    "api_version": "2.0.0",
    "validation_errors_count": 1
  }
}
```

### 认证失败错误 (401)

```json
{
  "request_id": "req_1642951234567_error2",
  "status": "error",
  "error": {
    "code": "UNAUTHORIZED",
    "message": "无效的API密钥",
    "details": {
      "authentication_type": "api_key",
      "header": "X-API-Key"
    }
  },
  "metadata": {
    "api_version": "2.0.0",
    "timestamp": "2024-01-23T10:30:00Z"
  }
}
```

### 权限不足错误 (403)

```json
{
  "request_id": "req_1642951234567_error3",
  "status": "error",
  "error": {
    "code": "FORBIDDEN",
    "message": "Execute模式需要QUERY_EXECUTE权限",
    "details": {
      "required_permission": "QUERY_EXECUTE",
      "user_permissions": ["QUERY_READ", "CONFIG_READ"]
    }
  },
  "metadata": {
    "api_version": "2.0.0",
    "timestamp": "2024-01-23T10:30:00Z"
  }
}
```

### 服务器内部错误 (500)

```json
{
  "request_id": "req_1642951234567_error4",
  "status": "error",
  "error": {
    "code": "INTERNAL_SERVER_ERROR",
    "message": "SQL构建过程中发生内部错误",
    "details": {
      "error_id": "err_1642951234567_internal",
      "component": "sql_builder"
    }
  },
  "metadata": {
    "api_version": "2.0.0",
    "timestamp": "2024-01-23T10:30:00Z"
  }
}
```

---

## cURL命令示例

### 1. 简单查询示例

```bash
curl -X POST "http://localhost:8000/api/v1/query" \
     -H "Content-Type: application/json" \
     -H "X-API-Key: your-api-key-here" \
     -d '{
       "query": {
         "select": {
           "fields": [
             {"field": "id"},
             {"field": "name", "alias": "user_name"}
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
         }
       },
       "mode": "dryRun",
       "target_dialect": "mysql"
     }'
```

### 2. 健康检查（无需认证）

```bash
curl -X GET "http://localhost:8000/api/v1/health"
```

### 3. 获取服务统计（需要认证）

```bash
curl -X GET "http://localhost:8000/api/v1/stats" \
     -H "X-API-Key: your-api-key-here"
```

### 4. 获取数据源列表

```bash
curl -X GET "http://localhost:8000/api/v1/config/datasources" \
     -H "X-API-Key: your-api-key-here"
```

### 5. 生成API密钥（管理员权限）

```bash
curl -X POST "http://localhost:8000/api/v1/auth/keys" \
     -H "Content-Type: application/json" \
     -H "X-API-Key: admin-api-key-here" \
     -d '{
       "name": "test-key",
       "permissions": ["QUERY_READ"],
       "expires_in_days": 7,
       "description": "测试用API密钥"
     }'
```

### 6. 查询验证

```bash
curl -X POST "http://localhost:8000/api/v1/query" \
     -H "Content-Type: application/json" \
     -H "X-API-Key: your-api-key-here" \
     -d '{
       "query": {
         "select": {
           "fields": [{"field": "*"}]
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

## 📝 使用建议

1. **开发阶段**: 使用dryRun模式验证查询逻辑
2. **测试阶段**: 使用validate模式检查语法正确性
3. **监控运维**: 定期检查health和stats端点
4. **安全管理**: 定期轮换API密钥，使用最小权限原则
5. **性能优化**: 根据stats信息调整查询策略

## 🔗 相关链接

- [API文档 (Swagger UI)](http://localhost:8000/docs)
- [API文档 (ReDoc)](http://localhost:8000/redoc)
- [OpenAPI规范](http://localhost:8000/openapi.json)