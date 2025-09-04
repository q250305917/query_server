# SQL方言兼容性矩阵

本文档描述了Universal Query API中不同数据库方言之间的转换兼容性。

## 支持的方言

| 方言 | 版本支持 | 状态 | 描述 |
|------|----------|------|------|
| Standard SQL | SQL-92/99 | ✅ 完全支持 | 标准SQL基线 |
| MySQL | 8.0+ | ✅ 完全支持 | 主要OLTP数据库 |
| ClickHouse | 21.0+ | ✅ 完全支持 | 列式OLAP数据库 |
| PostgreSQL | 12.0+ | 🚧 基础支持 | 关系型数据库 |
| SQLite | 3.35+ | 🚧 基础支持 | 嵌入式数据库 |

## 兼容性矩阵

### 转换质量等级

- **🟢 HIGH (高)**: 几乎所有语法都能正确转换，功能完整
- **🟡 MEDIUM (中)**: 大部分语法支持，可能有功能限制
- **🟠 LOW (低)**: 基础语法支持，需要手动调整
- **🔴 LIMITED (受限)**: 仅支持简单查询，复杂功能不可用

### 转换矩阵表

| 源方言 ↓ / 目标方言 → | Standard | MySQL | ClickHouse | PostgreSQL | SQLite |
|---------------------|----------|-------|------------|------------|--------|
| **Standard SQL**    | 🟢 HIGH | 🟢 HIGH | 🟡 MEDIUM | 🟢 HIGH | 🟢 HIGH |
| **MySQL**           | 🟢 HIGH | 🟢 HIGH | 🟠 LOW | 🟡 MEDIUM | 🟡 MEDIUM |
| **ClickHouse**      | 🟡 MEDIUM | 🟠 LOW | 🟢 HIGH | 🟠 LOW | 🔴 LIMITED |
| **PostgreSQL**      | 🟢 HIGH | 🟡 MEDIUM | 🟠 LOW | 🟢 HIGH | 🟡 MEDIUM |
| **SQLite**          | 🟢 HIGH | 🟡 MEDIUM | 🔴 LIMITED | 🟡 MEDIUM | 🟢 HIGH |

## 详细兼容性说明

### MySQL ↔ Standard SQL
**兼容性: 🟢 HIGH**

**MySQL → Standard SQL**
- ✅ 基本SELECT/FROM/WHERE/JOIN
- ✅ 聚合函数 (COUNT, SUM, AVG, etc.)
- ✅ 子查询和CTE
- ⚠️  MySQL特定函数需要映射
- ⚠️  LIMIT语法转换

**Standard SQL → MySQL**
- ✅ 标准SQL语法完全支持
- ✅ 自动添加MySQL标识符引用(反引号)
- ✅ 性能优化建议

### MySQL ↔ ClickHouse
**兼容性: 🟠 LOW**

**MySQL → ClickHouse**
- ✅ 基本查询结构
- ✅ 聚合查询转换
- ❌ UPDATE/DELETE操作不支持
- ❌ 事务语法移除
- ⚠️  函数名映射 (GROUP_CONCAT → arrayStringConcat)
- ⚠️  日期函数转换

**ClickHouse → MySQL**
- ✅ 基本SELECT查询
- ❌ GLOBAL JOIN语法简化
- ❌ ARRAY JOIN转换为子查询
- ❌ 数组函数功能受限
- ⚠️  分布式查询语义丢失

### ClickHouse ↔ PostgreSQL
**兼容性: 🟠 LOW**

**ClickHouse → PostgreSQL**
- ✅ 基本查询语法
- ✅ ARRAY JOIN → LATERAL JOIN + unnest()
- ❌ ClickHouse特有聚合函数受限
- ❌ GLOBAL JOIN语义丢失
- ⚠️  数组类型映射

**PostgreSQL → ClickHouse**
- ✅ 标准SQL查询
- ✅ 数组操作保留
- ❌ JSON操作受限
- ❌ 递归CTE转换复杂
- ⚠️  函数名映射

## 功能支持对比

### 查询子句支持

| 功能 | MySQL | ClickHouse | PostgreSQL | SQLite |
|------|-------|------------|------------|--------|
| SELECT | ✅ | ✅ | ✅ | ✅ |
| FROM | ✅ | ✅ | ✅ | ✅ |
| WHERE | ✅ | ✅ | ✅ | ✅ |
| JOIN | ✅ | ✅ (含GLOBAL) | ✅ (含LATERAL) | ✅ |
| GROUP BY | ✅ | ✅ | ✅ | ✅ |
| HAVING | ✅ | ✅ | ✅ | ✅ |
| ORDER BY | ✅ | ✅ | ✅ | ✅ |
| LIMIT/OFFSET | ✅ | ✅ | ✅ | ✅ |
| UNION | ✅ | ✅ | ✅ | ✅ |
| CTE | ✅ | ✅ | ✅ (含递归) | ✅ |
| Window Functions | ✅ | ✅ | ✅ | ⚠️  |

### 数据类型支持

| 类型 | MySQL | ClickHouse | PostgreSQL | SQLite |
|------|-------|------------|------------|--------|
| 整数类型 | ✅ | ✅ | ✅ | ✅ |
| 浮点类型 | ✅ | ✅ | ✅ | ✅ |
| 字符串类型 | ✅ | ✅ | ✅ | ✅ |
| 日期时间 | ✅ | ✅ | ✅ | ✅ |
| 布尔类型 | ✅ | ✅ | ✅ | ✅ |
| 数组类型 | ❌ | ✅ | ✅ | ❌ |
| JSON类型 | ✅ | ✅ | ✅ (含JSONB) | ✅ |
| 几何类型 | ✅ | ❌ | ✅ | ❌ |

### 特殊功能支持

| 功能 | MySQL | ClickHouse | PostgreSQL | SQLite |
|------|-------|------------|------------|--------|
| 分布式查询 | ❌ | ✅ | ❌ | ❌ |
| 列式存储优化 | ❌ | ✅ | ❌ | ❌ |
| 数组函数 | ❌ | ✅ | ✅ | ❌ |
| 全文搜索 | ✅ | ✅ | ✅ | ✅ |
| 正则表达式 | ✅ | ✅ | ✅ | ❌ |
| 存储过程 | ✅ | ❌ | ✅ | ❌ |
| 触发器 | ✅ | ❌ | ✅ | ✅ |

## 转换注意事项

### MySQL相关

**转出MySQL时需注意:**
- 反引号标识符转换为目标方言引用方式
- LIMIT offset,count语法转换为标准语法
- GROUP_CONCAT函数需要映射
- MySQL特有函数需要替换

**转入MySQL时需注意:**
- 确保使用反引号引用标识符
- FULL OUTER JOIN不支持，需要用UNION模拟
- 数组操作需要转换为字符串操作
- 限制字符集和排序规则设置

### ClickHouse相关

**转出ClickHouse时需注意:**
- GLOBAL JOIN移除分布式语义
- ARRAY JOIN需要转换为等效操作
- ClickHouse特有聚合函数需要映射
- FINAL修饰符在其他数据库中无效

**转入ClickHouse时需注意:**
- 移除UPDATE/DELETE/事务语句
- 优化查询以利用列式存储
- 考虑使用ClickHouse特有函数提升性能
- 分布式查询时可以使用GLOBAL JOIN

### PostgreSQL相关

**转出PostgreSQL时需注意:**
- 双引号标识符转换
- JSON/JSONB操作符转换
- 数组操作保持兼容性
- LATERAL JOIN语法处理

**转入PostgreSQL时需注意:**
- 区分大小写的标识符处理
- 利用强大的数组和JSON功能
- 递归CTE支持
- 窗口函数完整支持

## 性能考虑

### 转换性能指标

| 转换路径 | 平均耗时 | 复杂查询耗时 | 内存使用 |
|----------|----------|-------------|----------|
| MySQL → ClickHouse | 5ms | 50ms | 低 |
| ClickHouse → MySQL | 8ms | 80ms | 中 |
| MySQL → PostgreSQL | 3ms | 30ms | 低 |
| PostgreSQL → MySQL | 4ms | 40ms | 低 |
| Standard → Any | 2ms | 20ms | 极低 |

### 优化建议

1. **预编译转换规则**: 对常用查询模式预编译转换规则
2. **缓存转换结果**: 对相同查询缓存转换结果
3. **增量转换**: 大型查询分块处理
4. **并行处理**: 独立子查询并行转换

## 限制和已知问题

### 当前限制

1. **复杂嵌套查询**: 深度嵌套的子查询可能转换不准确
2. **方言特定优化**: 不能保证转换后查询的性能最优
3. **存储过程**: 存储过程和用户定义函数不支持转换
4. **动态SQL**: 运行时构建的SQL无法静态转换

### 已知问题

1. **ClickHouse数组函数**: 转换到其他数据库时功能受限
2. **MySQL全文搜索**: MATCH...AGAINST语法转换复杂
3. **PostgreSQL递归CTE**: 转换到不支持递归的数据库困难
4. **字符集和排序规则**: 跨数据库字符集处理不完整

## 使用建议

### 最佳实践

1. **选择合适的转换方向**: 尽量从功能少的数据库转向功能多的数据库
2. **验证转换结果**: 总是在目标数据库上验证转换后的SQL
3. **渐进式迁移**: 大型系统迁移时分阶段进行
4. **性能测试**: 转换后进行性能基准测试

### 避免的模式

1. **避免深度方言依赖**: 编写可移植的SQL
2. **避免复杂的嵌套**: 简化查询结构提高转换成功率
3. **避免动态标识符**: 使用静态表名和列名
4. **避免方言特定语法**: 除非确实需要特定功能

## 版本历史

- **v1.0.0** (2024-01-23): 初始版本，支持MySQL和ClickHouse基础转换
- **v1.1.0** (计划中): 增加PostgreSQL完整支持
- **v1.2.0** (计划中): 增加SQLite和更多方言支持
- **v2.0.0** (计划中): 支持存储过程和复杂对象转换

---

*最后更新: 2024-01-23*  
*文档版本: 1.0.0*