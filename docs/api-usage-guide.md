# Universal Query API 使用指南

本指南介绍如何使用Universal Query API的核心端点来构建和转换SQL查询。

## API概览

Universal Query API v2.0提供了一个统一的接口，用于：

- **查询构建**: 使用结构化JSON构建复杂SQL查询
- **方言转换**: 在不同数据库方言之间转换SQL语句
- **查询验证**: 验证查询语法和语义正确性
- **dryRun模式**: 生成SQL而不执行，便于调试和验证

## 基础信息

- **Base URL**: `http://localhost:8000` (开发环境)
- **API版本**: v2.0.0
- **主要端点**: `/api/v1/query`
- **文档地址**: `/docs` (Swagger UI), `/redoc` (ReDoc)

## 认证和权限

当前版本不需要认证。生产环境建议添加API密钥或其他认证机制。

## 核心端点

### POST /api/v1/query

核心查询端点，支持三种模式：

#### 请求参数

```json
{
    "query": {
        // QueryObject结构，详见下文
    },
    "mode": "dryRun" | "validate" | "execute",
    "target_dialect": "mysql" | "clickhouse" | "postgresql" | "sqlite" | "standard",
    "source_dialect": "mysql" | "clickhouse" | "postgresql" | "sqlite" | "standard",
    "options": {
        "validate_result": true,
        "optimize_query": false,
        "preserve_comments": true
    },
    "client_info": {
        "app_name": "your_app",
        "version": "1.0.0"
    }
}
```

#### QueryObject结构

完整的查询对象结构：

```json
{
    "query": {
        "select": {
            "distinct": false,
            "fields": [
                {
                    "field": "id"
                },
                {
                    "field": "name",
                    "alias": "user_name"
                },
                {
                    "function": "COUNT",
                    "field": "orders.id", 
                    "alias": "order_count"
                },
                {
                    "expression": "CASE WHEN age >= 18 THEN 'adult' ELSE 'minor' END",
                    "alias": "age_group"
                }
            ]
        },
        "from_clause": {
            "source": {
                "table": "users",
                "alias": "u"
                // 或者使用子查询:
                // "subquery": "SELECT * FROM active_users",
                // "alias": "au"
            }
        },
        "where": {
            "condition": {
                // 单个条件
                "field": "u.active",
                "operator": "EQ",
                "value": true
                
                // 或者逻辑组合
                // "operator": "AND",
                // "conditions": [...]
            }
        },
        "order_by": {
            "fields": [
                {
                    "field": "u.created_at",
                    "direction": "DESC",
                    "nulls_first": false
                }
            ]
        },
        "pagination": {
            "limit": 20,
            "offset": 0
        }
    }
}
```

#### 响应格式

成功响应：

```json
{
    "request_id": "req_abc123def456",
    "mode": "dryRun",
    "status": "success",
    "sql_result": {
        "sql": "SELECT `u`.`id`, `u`.`name` AS `user_name` FROM `users` AS `u` WHERE `u`.`active` = :param_1 LIMIT :limit_1 OFFSET :offset_1",
        "parameters": {
            "param_1": true,
            "limit_1": 20,
            "offset_1": 0
        },
        "dialect": "mysql",
        "translation_applied": true,
        "translation_warnings": [],
        "tables_referenced": ["users"],
        "estimated_complexity": 2
    },
    "processing_time": 0.025,
    "timestamp": "2024-01-23T10:30:00.000Z",
    "metadata": {
        "api_version": "2.0.0",
        "server_info": "Universal Query API v2.0.0",
        "target_dialect": "mysql",
        "source_dialect": "standard"
    }
}
```

错误响应：

```json
{
    "request_id": "req_abc123def456",
    "status": "error",
    "error": {
        "code": "VALIDATION_ERROR",
        "message": "Query validation failed",
        "field": "query.select.fields",
        "details": {
            "validation_errors": ["Field name cannot be empty"]
        }
    },
    "timestamp": "2024-01-23T10:30:00.000Z",
    "processing_time": 0.005,
    "metadata": {
        "api_version": "2.0.0"
    }
}
```

## 查询模式详解

### 1. dryRun模式

生成SQL语句而不执行，用于验证和调试。

**使用场景**:
- 验证查询逻辑
- 调试复杂查询
- 获取参数化SQL用于其他系统
- 方言转换测试

**示例**:

```bash
curl -X POST "http://localhost:8000/api/v1/query" \\
  -H "Content-Type: application/json" \\
  -H "X-Request-ID: req_example_001" \\
  -d '{
    "query": {
      "select": {
        "fields": [
          {"field": "id"},
          {"field": "email"}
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

### 2. validate模式

验证查询语法和语义正确性。

**使用场景**:
- 查询提交前的预检查
- 用户输入验证
- 自动化测试

**示例**:

```bash
curl -X POST "http://localhost:8000/api/v1/query" \\
  -H "Content-Type: application/json" \\
  -d '{
    "query": {
      "select": {
        "fields": [{"field": "invalid field name with spaces"}]
      },
      "from_clause": {
        "source": {"table": ""}
      }
    },
    "mode": "validate"
  }'
```

响应：

```json
{
    "request_id": "req_validation_001",
    "mode": "validate",
    "status": "validation_failed",
    "validation_result": {
        "is_valid": false,
        "errors": [
            "Invalid field name format",
            "Empty table name not allowed"
        ],
        "warnings": [],
        "syntax_valid": false,
        "semantic_valid": false
    },
    "processing_time": 0.010
}
```

### 3. execute模式（未来支持）

当前版本不支持execute模式，会返回501错误。

## 方言转换

API支持以下数据库方言之间的转换：

### 支持的方言

| 方言 | 标识符 | 描述 |
|------|--------|------|
| Standard SQL | `standard` | 标准SQL-92/99 |
| MySQL | `mysql` | MySQL 8.0+ |
| ClickHouse | `clickhouse` | ClickHouse 21.0+ |
| PostgreSQL | `postgresql` | PostgreSQL 12.0+ |
| SQLite | `sqlite` | SQLite 3.35+ |

### 转换示例

#### MySQL → ClickHouse

```json
{
    "query": {
        "select": {
            "fields": [
                {"field": "user_id"},
                {"function": "GROUP_CONCAT", "field": "tags", "alias": "tag_list"}
            ]
        },
        "from_clause": {
            "source": {"table": "user_tags"}
        }
    },
    "mode": "dryRun",
    "source_dialect": "mysql",
    "target_dialect": "clickhouse"
}
```

转换结果会将`GROUP_CONCAT`映射为ClickHouse的`arrayStringConcat`函数。

#### ClickHouse → MySQL

```json
{
    "query": {
        "select": {
            "fields": [
                {"field": "user_id"},
                {"function": "uniq", "field": "session_id", "alias": "unique_sessions"}
            ]
        },
        "from_clause": {
            "source": {"table": "events"}
        },
        "where": {
            "condition": {
                "field": "event_date",
                "operator": "GTE", 
                "value": "2024-01-01"
            }
        }
    },
    "mode": "dryRun",
    "source_dialect": "clickhouse",
    "target_dialect": "mysql"
}
```

转换时会将`uniq`函数映射为`COUNT(DISTINCT ...)`。

## 复杂查询示例

### 多表连接查询

```json
{
    "query": {
        "select": {
            "fields": [
                {"field": "u.id", "alias": "user_id"},
                {"field": "u.name", "alias": "user_name"},
                {"function": "COUNT", "field": "o.id", "alias": "order_count"},
                {"function": "SUM", "field": "o.total_amount", "alias": "total_spent"}
            ]
        },
        "from_clause": {
            "source": {"table": "users", "alias": "u"}
        },
        "joins": [
            {
                "type": "LEFT",
                "target": {"table": "orders", "alias": "o"},
                "condition": {
                    "field": "u.id",
                    "operator": "EQ",
                    "value": {"field": "o.user_id"}
                }
            }
        ],
        "where": {
            "condition": {
                "operator": "AND",
                "conditions": [
                    {
                        "field": "u.active",
                        "operator": "EQ",
                        "value": true
                    },
                    {
                        "field": "u.created_at", 
                        "operator": "GTE",
                        "value": "2024-01-01"
                    },
                    {
                        "field": "o.status",
                        "operator": "IN",
                        "value": ["completed", "shipped"]
                    }
                ]
            }
        },
        "group_by": {
            "fields": ["u.id", "u.name"]
        },
        "having": {
            "condition": {
                "function": "COUNT",
                "field": "o.id",
                "operator": "GT",
                "value": 0
            }
        },
        "order_by": {
            "fields": [
                {"field": "total_spent", "direction": "DESC"},
                {"field": "u.name", "direction": "ASC"}
            ]
        },
        "pagination": {
            "limit": 50,
            "offset": 0
        }
    },
    "mode": "dryRun",
    "target_dialect": "mysql"
}
```

### 子查询示例

```json
{
    "query": {
        "select": {
            "fields": [
                {"field": "category"},
                {"field": "avg_price"}
            ]
        },
        "from_clause": {
            "source": {
                "subquery": "SELECT category, AVG(price) as avg_price FROM products WHERE active = true GROUP BY category",
                "alias": "category_avg"
            }
        },
        "where": {
            "condition": {
                "field": "avg_price",
                "operator": "GT",
                "value": 100.0
            }
        },
        "order_by": {
            "fields": [
                {"field": "avg_price", "direction": "DESC"}
            ]
        }
    },
    "mode": "dryRun",
    "target_dialect": "postgresql"
}
```

## 其他端点

### GET /api/v1/health

健康检查端点。

**响应**:

```json
{
    "status": "healthy",
    "timestamp": 1706012345.678,
    "version": "1.0.0",
    "service": "Universal Query API",
    "stats": {
        "total_requests": 1543,
        "successful_requests": 1489,
        "failed_requests": 54,
        "success_rate": 0.965
    },
    "components": {
        "sql_builder": "operational",
        "dialect_translator": "operational"
    }
}
```

### GET /api/v1/stats

获取详细的服务统计信息。

**响应**:

```json
{
    "service_stats": {
        "total_requests": 1543,
        "successful_requests": 1489,
        "failed_requests": 54,
        "dry_run_requests": 1200,
        "execution_requests": 0,
        "success_rate": 0.965,
        "failure_rate": 0.035,
        "average_translation_time": 0.025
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

### GET /

根端点，返回API基本信息。

### GET /version

返回详细的版本信息。

## 错误处理

API使用标准HTTP状态码和统一的错误格式：

### 常见错误码

- **200**: 成功
- **400**: 请求参数错误
- **422**: 数据验证错误
- **500**: 服务器内部错误
- **501**: 功能未实现（如execute模式）

### 错误响应格式

```json
{
    "request_id": "req_error_001",
    "status": "error",
    "error": {
        "code": "ERROR_CODE",
        "message": "Human readable error message",
        "field": "specific.field.path",
        "details": {
            "additional": "error details"
        }
    },
    "timestamp": "2024-01-23T10:30:00.000Z",
    "processing_time": 0.005,
    "metadata": {
        "api_version": "2.0.0"
    }
}
```

## 请求追踪

每个请求都会分配一个唯一的请求ID：

- **自动生成**: 如果没有提供X-Request-ID头部，API会自动生成
- **自定义ID**: 通过X-Request-ID头部提供自定义请求ID
- **响应头**: 请求ID会在响应头中返回
- **日志关联**: 所有日志都包含请求ID，便于问题追踪

```bash
curl -X POST "http://localhost:8000/api/v1/query" \\
  -H "Content-Type: application/json" \\
  -H "X-Request-ID: my-custom-request-001" \\
  -d '{...}'
```

## SDK和工具

### Python SDK示例

```python
import requests
import json

class UniversalQueryAPI:
    def __init__(self, base_url="http://localhost:8000"):
        self.base_url = base_url
        self.session = requests.Session()
    
    def dry_run(self, query_obj, target_dialect="mysql", source_dialect="standard"):
        payload = {
            "query": query_obj,
            "mode": "dryRun",
            "target_dialect": target_dialect,
            "source_dialect": source_dialect
        }
        
        response = self.session.post(
            f"{self.base_url}/api/v1/query",
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        
        response.raise_for_status()
        return response.json()
    
    def validate(self, query_obj):
        payload = {
            "query": query_obj,
            "mode": "validate"
        }
        
        response = self.session.post(
            f"{self.base_url}/api/v1/query",
            json=payload
        )
        
        response.raise_for_status()
        return response.json()

# 使用示例
api = UniversalQueryAPI()

query = {
    "select": {
        "fields": [
            {"field": "id"},
            {"field": "name"}
        ]
    },
    "from_clause": {
        "source": {"table": "users"}
    }
}

result = api.dry_run(query, target_dialect="mysql")
print(f"Generated SQL: {result['sql_result']['sql']}")
```

### JavaScript/TypeScript示例

```typescript
interface QueryObject {
  select: {
    fields: Array<{
      field?: string;
      alias?: string;
      function?: string;
      expression?: string;
    }>;
  };
  from_clause: {
    source: {
      table?: string;
      alias?: string;
      subquery?: string;
    };
  };
  // ... 其他字段
}

class UniversalQueryAPI {
  constructor(private baseUrl: string = "http://localhost:8000") {}
  
  async dryRun(
    query: QueryObject,
    targetDialect: string = "mysql",
    sourceDialect: string = "standard"
  ) {
    const response = await fetch(`${this.baseUrl}/api/v1/query`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        query,
        mode: "dryRun",
        target_dialect: targetDialect,
        source_dialect: sourceDialect,
      }),
    });
    
    if (!response.ok) {
      throw new Error(`API Error: ${response.status}`);
    }
    
    return await response.json();
  }
}

// 使用示例
const api = new UniversalQueryAPI();

const query: QueryObject = {
  select: {
    fields: [
      { field: "id" },
      { field: "name", alias: "user_name" }
    ]
  },
  from_clause: {
    source: { table: "users", alias: "u" }
  }
};

api.dryRun(query, "mysql")
  .then(result => {
    console.log("Generated SQL:", result.sql_result.sql);
  })
  .catch(error => {
    console.error("API Error:", error);
  });
```

## 最佳实践

### 1. 请求优化
- 使用自定义请求ID便于追踪
- 合理设置超时时间
- 复用HTTP连接

### 2. 错误处理
- 始终检查响应状态
- 处理网络错误和超时
- 记录错误详情用于调试

### 3. 查询设计
- 使用参数化查询避免注入攻击
- 合理使用别名提高可读性
- 对复杂查询先使用validate模式验证

### 4. 方言转换
- 了解不同方言的兼容性限制
- 注意转换警告信息
- 在目标数据库中测试转换结果

### 5. 监控和调试
- 监控API响应时间
- 检查服务统计信息
- 使用请求ID追踪问题

## 常见问题

### Q: 支持哪些SQL特性？
A: 支持标准的SELECT查询，包括JOIN、子查询、聚合、排序、分页等。具体支持的特性取决于目标方言。

### Q: 如何处理复杂的WHERE条件？
A: 使用嵌套的条件结构，支持AND、OR、NOT逻辑组合。

### Q: 方言转换会丢失功能吗？
A: 可能会，转换结果会包含警告信息说明哪些特性无法转换。

### Q: 如何调试生成的SQL？
A: 使用dryRun模式查看生成的SQL，检查参数绑定和语法。

### Q: API的性能如何？
A: 大部分查询在100ms内完成。复杂查询和方言转换可能需要更长时间。

---

*更新时间: 2024-01-23*  
*API版本: 2.0.0*  
*文档版本: 1.5.0*