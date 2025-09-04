# Universal Query API - 模型使用指南

## 概述

Universal Query API 使用 Pydantic 模型定义了一套完整的类型安全数据结构，用于表示查询请求、响应和所有查询组件。本指南详细介绍如何使用这些模型。

## 核心概念

### 1. 请求-响应模式

所有API交互都遵循统一的请求-响应模式：

```python
# 请求结构
QueryRequest -> APIResponse[QueryResult]

# 错误情况
QueryRequest -> ErrorResponse
```

### 2. 查询组件分层

查询定义采用分层结构，镜像SQL语法：

```
QueryObject
├── SELECT (SelectClause)
├── FROM (FromClause) 
├── JOIN (JoinsClause)
├── WHERE (WhereClause)
├── ORDER BY (OrderByClause)
└── LIMIT/OFFSET (PaginationClause)
```

## 基础模型使用

### QueryRequest - 查询请求

完整的查询请求包含查询定义和执行参数：

```python
from query_api.models import QueryRequest, QueryObject

request = QueryRequest(
    query=query_object,           # QueryObject: 查询定义
    data_source="clickhouse_main", # str: 数据源标识
    dry_run=False,                # bool: 仅验证不执行
    timeout_seconds=30,           # int: 超时时间
    cache_ttl_seconds=300,        # int: 缓存时间
    parameters={"user_id": 123}   # Dict: 查询参数
)
```

### QueryObject - 查询定义

表示完整的SELECT查询结构：

```python
from query_api.models import QueryObject, SelectClause, FromClause

query = QueryObject(
    select=SelectClause(...),      # 必需: SELECT子句
    from_clause=FromClause(...),   # 必需: FROM子句
    joins=JoinsClause(...),        # 可选: JOIN子句
    where=WhereClause(...),        # 可选: WHERE子句
    order_by=OrderByClause(...),   # 可选: ORDER BY子句
    pagination=PaginationClause(...)  # 可选: 分页子句
)
```

## SELECT子句模型

### 基础字段选择

```python
from query_api.models import SelectField, SelectClause

# 简单字段
field1 = SelectField(field="user_id")
field2 = SelectField(field="users.name", alias="user_name")

# SELECT子句
select = SelectClause(
    fields=[field1, field2],
    distinct=False
)
```

### 表达式和聚合函数

```python
from query_api.models import SelectExpression, AggregateField
from query_api.models.enums import AggregateFunction

# SQL表达式
expr = SelectExpression(
    expression="CONCAT(first_name, ' ', last_name)",
    alias="full_name"
)

# 聚合函数
agg = AggregateField(
    function=AggregateFunction.COUNT,
    field=None,  # COUNT(*)时为None
    alias="total_count"
)
```

## FROM子句模型

### 表引用

```python
from query_api.models import TableReference, FromClause

# 基础表
table = TableReference(table="users")

# 带schema的表
table = TableReference(table="public.users", alias="u")

# FROM子句
from_clause = FromClause(source=table)
```

### 子查询引用

```python
from query_api.models import SubqueryReference

subquery = SubqueryReference(
    subquery="SELECT user_id, COUNT(*) FROM orders GROUP BY user_id",
    alias="user_orders"
)

from_clause = FromClause(source=subquery)
```

## WHERE子句模型

### 简单条件

```python
from query_api.models import WhereCondition, WhereClause
from query_api.models.enums import ComparisonOperator

# 基础条件
condition = WhereCondition(
    field="age",
    operator=ComparisonOperator.GT,
    value=18
)

where = WhereClause(condition=condition)
```

### 复杂条件组合

```python
from query_api.models import WhereGroup
from query_api.models.enums import LogicalOperator

# 条件组
group = WhereGroup(
    operator=LogicalOperator.AND,
    conditions=[
        WhereCondition(field="age", operator=ComparisonOperator.GTE, value=18),
        WhereCondition(field="status", operator=ComparisonOperator.IN, value=["active", "pending"])
    ]
)

where = WhereClause(condition=group)
```

### 特殊操作符

```python
# NULL检查
null_condition = WhereCondition(
    field="deleted_at",
    operator=ComparisonOperator.IS_NULL,
    value=None
)

# LIKE模式匹配
like_condition = WhereCondition(
    field="email",
    operator=ComparisonOperator.LIKE,
    value="%@gmail.com"
)

# BETWEEN范围
between_condition = WhereCondition(
    field="created_at",
    operator=ComparisonOperator.BETWEEN,
    value=["2024-01-01", "2024-12-31"]
)
```

## JOIN子句模型

### 基础JOIN

```python
from query_api.models import JoinClause, JoinCondition, JoinsClause
from query_api.models.enums import JoinType

join = JoinClause(
    join_type=JoinType.INNER,
    source=TableReference(table="orders", alias="o"),
    conditions=[
        JoinCondition(
            left_field="users.id",
            right_field="o.user_id"
        )
    ]
)

joins = JoinsClause(joins=[join])
```

### 多表JOIN

```python
# 多个JOIN操作
joins = JoinsClause(joins=[
    JoinClause(
        join_type=JoinType.INNER,
        source=TableReference(table="orders", alias="o"),
        conditions=[JoinCondition(left_field="users.id", right_field="o.user_id")]
    ),
    JoinClause(
        join_type=JoinType.LEFT,
        source=TableReference(table="profiles", alias="p"), 
        conditions=[JoinCondition(left_field="users.id", right_field="p.user_id")]
    )
])
```

## ORDER BY和分页

### 排序

```python
from query_api.models import OrderByField, OrderByClause
from query_api.models.enums import SortDirection

order_by = OrderByClause(fields=[
    OrderByField(field="priority", direction=SortDirection.DESC),
    OrderByField(field="created_at", direction=SortDirection.ASC)
])
```

### 分页

```python
from query_api.models import PaginationClause

# 直接指定LIMIT/OFFSET
pagination = PaginationClause(limit=50, offset=100)

# 从页码创建
pagination = PaginationClause.from_page(page=3, page_size=20)
```

## 响应模型

### 成功响应

```python
from query_api.models import SuccessResponse, QueryResult, QueryMetadata

result = QueryResult(
    columns=["id", "name", "email"],
    rows=[[1, "John", "john@example.com"]],
    row_count=1
)

metadata = QueryMetadata(
    execution_time_ms=156.7,
    rows_returned=1,
    data_source="clickhouse_main"
)

response = SuccessResponse.create(data=result, meta=metadata)
```

### 错误响应

```python
from query_api.models import ErrorResponse

error_response = ErrorResponse.create(
    error_code="INVALID_QUERY",
    message="Invalid field name in SELECT clause",
    field="query.select.fields[0].field",
    details={"suggestion": "Available fields: id, name, email"}
)
```

## 完整示例

### 复杂查询构建

```python
from query_api.models import *
from query_api.models.enums import *

# 构建复杂查询：统计用户订单信息
query = QueryObject(
    # SELECT用户信息和订单统计
    select=SelectClause(fields=[
        SelectField(field="u.name", alias="user_name"),
        SelectField(field="u.email"),
        AggregateField(function=AggregateFunction.COUNT, field="o.id", alias="order_count"),
        AggregateField(function=AggregateFunction.SUM, field="o.amount", alias="total_amount")
    ]),
    
    # FROM users表
    from_clause=FromClause(
        source=TableReference(table="users", alias="u")
    ),
    
    # JOIN orders表
    joins=JoinsClause(joins=[
        JoinClause(
            join_type=JoinType.LEFT,
            source=TableReference(table="orders", alias="o"),
            conditions=[
                JoinCondition(left_field="u.id", right_field="o.user_id")
            ]
        )
    ]),
    
    # WHERE活跃用户且有订单
    where=WhereClause(condition=WhereGroup(
        operator=LogicalOperator.AND,
        conditions=[
            WhereCondition(field="u.active", operator=ComparisonOperator.EQ, value=True),
            WhereCondition(field="o.created_at", operator=ComparisonOperator.GTE, value="2024-01-01")
        ]
    )),
    
    # ORDER BY总金额降序
    order_by=OrderByClause(fields=[
        OrderByField(field="total_amount", direction=SortDirection.DESC)
    ]),
    
    # 分页：每页20条，第1页
    pagination=PaginationClause(limit=20, offset=0)
)

# 创建请求
request = QueryRequest(
    query=query,
    data_source="clickhouse_main",
    timeout_seconds=60
)
```

## 最佳实践

### 1. 模型验证

利用Pydantic自动验证：

```python
try:
    request = QueryRequest(**json_data)
except ValidationError as e:
    # 处理验证错误
    print(f"Validation error: {e}")
```

### 2. JSON序列化

```python
# 序列化为JSON
json_data = request.model_dump()
json_string = request.model_dump_json()

# 从JSON反序列化
request = QueryRequest.model_validate(json_data)
request = QueryRequest.model_validate_json(json_string)
```

### 3. 字段引用验证

使用模型提供的方法验证字段引用：

```python
# 获取查询引用的所有表
tables = query.get_referenced_tables()

# 获取WHERE子句引用的字段
if query.where:
    fields = query.where.get_referenced_fields()
```

### 4. 类型安全

利用Python类型提示获得IDE支持：

```python
from typing import List
from query_api.models import SelectField

def build_select_fields(field_names: List[str]) -> List[SelectField]:
    return [SelectField(field=name) for name in field_names]
```

## 错误处理

### 常见验证错误

1. **字段名为空**：`Field name cannot be empty`
2. **操作符值不匹配**：`Value must be a list for IN operator`
3. **JOIN条件缺失**：`INNER JOIN requires at least one join condition`
4. **分页参数无效**：`LIMIT must be greater than 0`

### 错误响应处理

```python
if not response.success:
    error = response.error
    print(f"Error: {error.error_code} - {error.message}")
    
    if error.field:
        print(f"Problem field: {error.field}")
    
    if error.details:
        print(f"Additional info: {error.details}")
```

## JSON Schema支持

所有模型都支持JSON Schema生成：

```python
# 生成模型的JSON Schema
schema = QueryRequest.model_json_schema()

# 生成增强的JSON Schema
enhanced_schema = request.model_dump_json_schema()
```

使用提供的脚本生成所有模型的Schema：

```bash
python scripts/generate_schemas.py
```

生成的Schema文件位于 `docs/schemas/` 目录，可用于：
- API文档生成
- 客户端代码生成  
- 请求验证
- IDE智能提示