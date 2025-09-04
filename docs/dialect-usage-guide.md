# SQL方言转换使用指南

本指南介绍如何在Universal Query API中使用SQL方言转换功能。

## 快速开始

### 基本使用

```python
from query_api.dialect import DialectFactory, DialectConfig, SupportedDialect

# 创建工厂
factory = DialectFactory()

# 创建转换器
translator = factory.create_translator(
    source_dialect=SupportedDialect.MYSQL,
    target_dialect=SupportedDialect.CLICKHOUSE
)

# 执行转换
sql = "SELECT id, name FROM users WHERE active = 1 LIMIT 10, 20"
result = translator.translate(sql)

print(f"转换后SQL: {result.translated_sql}")
print(f"转换耗时: {result.translation_time:.3f}s")
print(f"警告信息: {result.warnings}")
```

### 增强转换器使用

```python
from query_api.dialect import DialectConfig, SupportedDialect
from query_api.dialect.enhanced_translator import EnhancedDialectTranslator

# 创建配置
config = DialectConfig(
    source_dialect=SupportedDialect.MYSQL,
    target_dialect=SupportedDialect.CLICKHOUSE,
    validate_result=True,  # 验证转换结果
    optimize_query=True,   # 应用优化
    preserve_comments=True  # 保留注释
)

# 创建增强转换器
translator = EnhancedDialectTranslator(config)

# 执行转换
result = translator.translate("""
    SELECT 
        u.id,
        u.name,
        GROUP_CONCAT(t.name) as tags
    FROM users u
    LEFT JOIN user_tags ut ON u.id = ut.user_id
    LEFT JOIN tags t ON ut.tag_id = t.id
    WHERE u.created_at >= '2024-01-01'
    GROUP BY u.id, u.name
    ORDER BY u.name
    LIMIT 10, 20
""")

# 查看详细结果
print(f"转换后SQL:\\n{result.translated_sql}")
print(f"是否通过验证: {result.is_validated}")
print(f"警告数量: {len(result.warnings)}")
for warning in result.warnings:
    print(f"  - {warning}")

# 获取转换统计
stats = translator.get_translation_stats()
print(f"成功率: {stats['success_rate']:.2%}")
print(f"平均耗时: {stats['average_translation_time']:.3f}s")
```

## 转换配置详解

### DialectConfig参数说明

```python
config = DialectConfig(
    # 必需参数
    source_dialect=SupportedDialect.MYSQL,      # 源方言
    target_dialect=SupportedDialect.CLICKHOUSE, # 目标方言
    
    # 转换选项
    preserve_comments=True,    # 保留SQL注释
    validate_result=True,      # 验证转换结果
    optimize_query=False,      # 应用查询优化
    
    # 方言特定选项
    clickhouse_options={
        'use_global_join': True,      # 使用GLOBAL JOIN
        'optimize_array_join': True,  # 优化ARRAY JOIN
        'preserve_final': True        # 保留FINAL修饰符
    },
    mysql_options={
        'use_backticks': True,        # 使用反引号标识符
        'convert_limit_syntax': True, # 转换LIMIT语法
        'optimize_group_concat': True # 优化GROUP_CONCAT
    }
)
```

## 常见转换场景

### 1. MySQL到ClickHouse转换

**典型场景**: OLTP查询转换为OLAP查询

```python
# MySQL查询
mysql_sql = """
SELECT 
    DATE_FORMAT(created_at, '%Y-%m') as month,
    status,
    COUNT(*) as order_count,
    SUM(amount) as total_amount,
    GROUP_CONCAT(DISTINCT customer_type) as customer_types
FROM orders
WHERE created_at >= '2024-01-01'
    AND status IN ('completed', 'shipped')
GROUP BY DATE_FORMAT(created_at, '%Y-%m'), status
ORDER BY month DESC, total_amount DESC
LIMIT 100;
"""

translator = factory.create_translator(
    SupportedDialect.MYSQL,
    SupportedDialect.CLICKHOUSE
)

result = translator.translate(mysql_sql)
print("ClickHouse SQL:")
print(result.translated_sql)

# 预期转换结果会包含:
# - DATE_FORMAT → toYYYYMM 或类似函数
# - GROUP_CONCAT → arrayStringConcat
# - 标识符引用调整
```

### 2. ClickHouse到MySQL转换

**典型场景**: OLAP结果适配OLTP系统

```python
# ClickHouse查询
clickhouse_sql = """
SELECT 
    user_id,
    toYYYYMM(event_date) as month,
    uniq(session_id) as unique_sessions,
    arrayStringConcat(arrayDistinct(event_types), ',') as event_list
FROM user_events 
WHERE event_date >= toDate('2024-01-01')
GLOBAL JOIN user_profiles USING user_id
GROUP BY user_id, toYYYYMM(event_date)
ORDER BY unique_sessions DESC
LIMIT 1000;
"""

translator = factory.create_translator(
    SupportedDialect.CLICKHOUSE, 
    SupportedDialect.MYSQL
)

result = translator.translate(clickhouse_sql)
print("MySQL SQL:")
print(result.translated_sql)

# 预期转换结果会包含:
# - toYYYYMM → DATE_FORMAT
# - uniq → COUNT(DISTINCT ...)
# - arrayStringConcat → GROUP_CONCAT
# - GLOBAL JOIN → 普通JOIN (带警告)
```

### 3. 复杂JOIN查询转换

```python
# 包含多种JOIN类型的查询
complex_join_sql = """
SELECT 
    u.id,
    u.name,
    p.profile_data,
    COALESCE(o.order_count, 0) as orders,
    COALESCE(r.review_count, 0) as reviews
FROM users u
LEFT JOIN profiles p ON u.id = p.user_id
LEFT JOIN (
    SELECT 
        user_id, 
        COUNT(*) as order_count 
    FROM orders 
    WHERE status = 'completed'
    GROUP BY user_id
) o ON u.id = o.user_id
FULL OUTER JOIN (
    SELECT 
        user_id, 
        COUNT(*) as review_count 
    FROM reviews 
    WHERE rating >= 4
    GROUP BY user_id
) r ON u.id = r.user_id
WHERE u.active = 1
"""

# MySQL不支持FULL OUTER JOIN，转换时会有警告
translator = factory.create_translator(
    SupportedDialect.POSTGRESQL,
    SupportedDialect.MYSQL
)

result = translator.translate(complex_join_sql)
print("MySQL兼容SQL:")
print(result.translated_sql)
print("\\n转换警告:")
for warning in result.warnings:
    print(f"- {warning}")
```

## 方言特定功能处理

### ClickHouse特有功能

#### ARRAY JOIN转换

```python
# ClickHouse ARRAY JOIN
ch_array_sql = """
SELECT 
    user_id,
    tag
FROM user_data
ARRAY JOIN tags as tag
WHERE tag LIKE 'tech%'
"""

# 转换到PostgreSQL (支持数组)
pg_translator = factory.create_translator(
    SupportedDialect.CLICKHOUSE,
    SupportedDialect.POSTGRESQL
)

result = pg_translator.translate(ch_array_sql)
# PostgreSQL结果会使用 LATERAL JOIN unnest()

# 转换到MySQL (不支持数组)
mysql_translator = factory.create_translator(
    SupportedDialect.CLICKHOUSE,
    SupportedDialect.MYSQL
)

result = mysql_translator.translate(ch_array_sql)
# MySQL结果会有警告，需要手动处理
```

#### GLOBAL JOIN处理

```python
# ClickHouse分布式查询
distributed_sql = """
SELECT 
    l.user_id,
    l.event_count,
    u.name
FROM local_events l
GLOBAL JOIN users u ON l.user_id = u.id
WHERE l.event_date = today()
"""

translator = factory.create_translator(
    SupportedDialect.CLICKHOUSE,
    SupportedDialect.MYSQL
)

result = translator.translate(distributed_sql)
# GLOBAL会被移除，但会有警告说明分布式语义丢失
print("警告:", result.warnings)
```

### MySQL特有功能

#### LIMIT语法转换

```python
# MySQL风格的LIMIT
mysql_limit_sql = "SELECT * FROM users ORDER BY id LIMIT 10, 20"

translator = factory.create_translator(
    SupportedDialect.MYSQL,
    SupportedDialect.POSTGRESQL
)

result = translator.translate(mysql_limit_sql)
# 转换为: SELECT * FROM users ORDER BY id LIMIT 20 OFFSET 10
print("标准LIMIT语法:", result.translated_sql)
```

#### 函数映射

```python
# MySQL特定函数
mysql_func_sql = """
SELECT 
    IFNULL(name, 'Unknown') as display_name,
    UNIX_TIMESTAMP(created_at) as timestamp,
    DATE_FORMAT(created_at, '%Y-%m-%d') as date_str
FROM users
"""

translator = factory.create_translator(
    SupportedDialect.MYSQL,
    SupportedDialect.POSTGRESQL
)

result = translator.translate(mysql_func_sql)
# IFNULL → COALESCE, DATE_FORMAT → TO_CHAR 等
```

## 错误处理和调试

### 处理转换异常

```python
from query_api.dialect.exceptions import (
    DialectTranslationError, 
    UnsupportedDialectError,
    TranslationValidationError,
    SQLGlotIntegrationError
)

try:
    result = translator.translate(sql)
    
except UnsupportedDialectError as e:
    print(f"不支持的方言: {e.dialect}")
    print(f"支持的方言: {e.supported_dialects}")
    
except TranslationValidationError as e:
    print(f"验证失败: {e}")
    print(f"转换后SQL: {e.translated_sql}")
    print(f"验证错误: {e.validation_errors}")
    
except SQLGlotIntegrationError as e:
    print(f"SQLGlot集成错误: {e}")
    print(f"原始错误: {e.sqlglot_error}")
    
except DialectTranslationError as e:
    print(f"转换失败: {e}")
    print(f"源方言: {e.source_dialect}")
    print(f"目标方言: {e.target_dialect}")
```

### 启用调试日志

```python
import logging

# 启用详细日志
logging.basicConfig(level=logging.DEBUG)

# 或者只启用方言转换日志
logger = logging.getLogger('query_api.dialect')
logger.setLevel(logging.DEBUG)
handler = logging.StreamHandler()
formatter = logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
handler.setFormatter(formatter)
logger.addHandler(handler)

# 现在转换时会输出详细日志
result = translator.translate(sql)
```

### 转换结果分析

```python
# 详细分析转换结果
def analyze_translation_result(result):
    print("=== 转换结果分析 ===")
    print(f"源方言: {result.source_dialect}")
    print(f"目标方言: {result.target_dialect}")
    print(f"转换耗时: {result.translation_time:.3f}s")
    print(f"是否验证: {result.is_validated}")
    
    if result.warnings:
        print("\\n警告信息:")
        for i, warning in enumerate(result.warnings, 1):
            print(f"  {i}. {warning}")
    
    if result.unsupported_features:
        print("\\n不支持的特性:")
        for feature in result.unsupported_features:
            print(f"  - {feature}")
    
    if result.metadata:
        print("\\n元数据:")
        for key, value in result.metadata.items():
            print(f"  {key}: {value}")
    
    print("\\n转换后SQL:")
    print(result.translated_sql)

# 使用分析函数
result = translator.translate(sql)
analyze_translation_result(result)
```

## 性能优化

### 转换器复用

```python
# 创建一次，重复使用
translator = factory.create_translator(
    SupportedDialect.MYSQL,
    SupportedDialect.CLICKHOUSE
)

# 批量转换
sqls = [
    "SELECT * FROM users",
    "SELECT * FROM orders", 
    "SELECT * FROM products"
]

for sql in sqls:
    result = translator.translate(sql)
    print(f"转换: {sql} -> {result.translated_sql}")

# 查看统计信息
stats = translator.get_translation_stats()
print(f"总计转换: {stats['total_translations']}")
print(f"平均耗时: {stats['average_translation_time']:.3f}s")
```

### 配置优化

```python
# 对于批量转换，可以关闭一些验证以提升性能
fast_config = DialectConfig(
    source_dialect=SupportedDialect.MYSQL,
    target_dialect=SupportedDialect.CLICKHOUSE,
    validate_result=False,     # 关闭验证
    preserve_comments=False,   # 不保留注释
    optimize_query=False       # 不优化查询
)

fast_translator = EnhancedDialectTranslator(fast_config)
```

## 集成建议

### 与查询构建器集成

```python
from query_api.builders import SQLBuilder
from query_api.models import QueryObject, SelectClause, SelectField

# 1. 构建查询
builder = SQLBuilder()
query = QueryObject(
    select=SelectClause(fields=[
        SelectField(field="id"),
        SelectField(field="name")
    ]),
    # ... 其他子句
)

# 2. 生成SQL
built_result = builder.build_query(query)
sql = built_result.query.sql

# 3. 转换方言
translator = factory.create_translator(
    SupportedDialect.STANDARD,
    SupportedDialect.CLICKHOUSE
)
dialect_result = translator.translate(sql)

print(f"最终SQL: {dialect_result.translated_sql}")
```

### 在API中使用

```python
from fastapi import HTTPException

async def translate_query(
    sql: str,
    source_dialect: str,
    target_dialect: str
):
    try:
        # 创建转换器
        translator = factory.create_translator(
            SupportedDialect(source_dialect),
            SupportedDialect(target_dialect)
        )
        
        # 执行转换
        result = translator.translate(sql)
        
        return {
            "translated_sql": result.translated_sql,
            "warnings": result.warnings,
            "translation_time": result.translation_time,
            "metadata": result.metadata
        }
        
    except UnsupportedDialectError as e:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的方言: {e.dialect}"
        )
    except DialectTranslationError as e:
        raise HTTPException(
            status_code=500,
            detail=f"转换失败: {str(e)}"
        )
```

## 最佳实践

### 1. 选择合适的转换方向
- 从功能简单的数据库转向功能丰富的数据库
- 避免从OLAP数据库转向OLTP数据库的复杂查询

### 2. 验证转换结果
- 始终启用结果验证
- 在目标数据库中测试转换后的SQL
- 比较转换前后的查询结果

### 3. 处理警告信息
- 仔细阅读所有警告信息
- 对于功能丢失的警告要特别注意
- 必要时手动调整转换后的SQL

### 4. 性能考虑
- 复用转换器实例
- 对于批量转换考虑关闭某些验证
- 监控转换性能统计

### 5. 错误处理
- 始终捕获和处理转换异常
- 提供用户友好的错误信息
- 记录转换失败的详细日志

---

*更新时间: 2024-01-23*  
*版本: 1.0.0*