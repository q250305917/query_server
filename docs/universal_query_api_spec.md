# 技术规范文档：通用查询API (Universal Query API)

**版本**: 2.0
**状态**: 设计稿
**负责人**: Gemini

## 1. 概述

本文档定义了通用查询API（版本2.0）的数据请求结构。该API旨在提供一个统一、灵活且强大的接口，用于对后端异构数据源（如ClickHouse, Doris, MySQL等）执行复杂的、结构化的数据查询。其核心设计目标是：

- **表达能力**: 支持包括CTE、复杂连接、深度嵌套过滤、聚合后筛选（HAVING）等在内的绝大多数SQL分析查询场景。
- **安全性**: 通过结构化的查询定义，而非直接拼接字符串，从根本上杜绝SQL注入风险。
- **易用性**: 尽管功能强大，但结构层次清晰，易于被前端或服务层程序化地构建和理解。

## 2. 顶层请求结构

一个查询请求是一个JSON对象，包含以下顶层字段：

| 字段 | 类型 | 必须 | 描述 |
| :--- | :--- | :--- | :--- |
| `dataSource` | String | 是 | 要查询的数据源名称，与后端配置相对应。|
| `dryRun` | Boolean | 否 | **默认为`false`**。若为`true`，API将只返回生成的SQL而不执行它，用于调试。|
| `params` | Object | 否 | 一个键值对对象，用于为查询中的变量（以`@`开头）提供具体值。|
| `cacheControl`| Object | 否 | 缓存控制策略。详见章节 3.1。|
| `ctes` | Array | 否 | 公共表表达式（CTE）定义数组。详见章节 3.2。|
| `query` | Object | 是 | 主查询定义对象。详见章节 3.3。|

## 3. 核心对象详解

(保持第3章核心对象详解内容不变...)

### 3.1. `cacheControl` 对象

| 字段 | 类型 | 必须 | 描述 |
| :--- | :--- | :--- | :--- |
| `ttl` | Integer | 否 | **默认为`3600`**。查询结果的缓存时间（秒）。|
| `force_refresh`| Boolean | 否 | **默认为`false`**。若为`true`，则强制刷新缓存，不使用已有的缓存结果。|

### 3.2. `ctes` (公共表表达式) 数组

`ctes` 是一个对象数组，用于定义查询中使用的CTE。数组顺序很重要，后续的CTE可以引用前面的CTE。

| 字段 | 类型 | 必须 | 描述 |
| :--- | :--- | :--- | :--- |
| `alias` | String | 是 | CTE的别名，用于在其他CTE或主查询中引用。|
| `query` | Object | 是 | 一个标准的`query`对象，定义了此CTE的查询逻辑。|

### 3.3. `query` (主查询) 对象

这是查询的核心，定义了主查询或CTE的结构。

| 字段 | 类型 | 必须 | 描述 |
| :--- | :--- | :--- | :--- |
| `from` | Object | 是 | 数据源表或CTE。详见章节 3.4。|
| `select` | Array | 是 | 要查询并返回的字段列表。详见章节 3.5。|
| `joins` | Array | 否 | 要连接的表或CTE的列表。详见章节 3.6。|
| `wheres` | Object | 否 | 查询的过滤条件组。详见章节 3.7。|
| `group_by` | Array | 否 | 分组依据的字段表达式字符串数组。|
| `having` | Object | 否 | 对聚合结果进行筛选的条件组，结构与`wheres`相同。|
| `order_by` | Array | 否 | 排序依据的字段列表。详见章节 3.8。|
| `limit` | Integer | 否 | **默认为`1000`**。返回的最大记录数。|
| `offset` | Integer | 否 | **默认为`0`**。返回记录的偏移量，用于分页。|

### 3.4. `from` 对象

| 字段 | 类型 | 必须 | 描述 |
| :--- | :--- | :--- | :--- |
| `table` | Object | 是 | 表定义对象。|
| `alias` | String | 是 | 表的别名。|

其中 `table` 对象结构如下：

| 字段 | 类型 | 必须 | 描述 |
| :--- | :--- | :--- | :--- |
| `name` | String | 是 | 表名或CTE别名。|
| `database` | String | 否 | 表所在的数据库/Schema。用于支持同源跨库查询。|

### 3.5. `select` 数组

数组中的每一项都是一个定义查询字段的对象。

| 字段 | 类型 | 必须 | 描述 |
| :--- | :--- | :--- | :--- |
| `expr` | String | 是 | 字段的表达式，可以是简单的列名（如`c.name`），也可以是复杂的函数（如`SUM(o.amount)`）。|
| `alias` | String | 否 | 结果字段的别名。若不提供，则使用`expr`作为别名。|

### 3.6. `joins` 数组

数组中的每一项都是一个定义连接的对象。

| 字段 | 类型 | 必须 | 描述 |
| :--- | :--- | :--- | :--- |
| `table` | Object | 是 | 要连接的表定义对象，结构同`from.table`。|
| `alias` | String | 是 | 连接表的别名。|
| `type` | String | 否 | **默认为`inner`**。连接类型，如`inner`, `left`, `right`, `full`。|
| `on` | String | 是 | 连接条件的字符串表达式，如`o.customer_id = c.id`。|

### 3.7. `wheres` / `having` (条件组) 对象

这是用于构建复杂过滤条件的核心树状结构。

| 字段 | 类型 | 必须 | 描述 |
| :--- | :--- | :--- | :--- |
| `conjunction` | String | 是 | 逻辑连接符，`and` 或 `or`。|
| `comment` | String | 否 | 对该条件组的可选注释，用于提高可读性。|
| `conditions` | Array | 否 | 一个基础条件对象的数组。|
| `groups` | Array | 否 | 一个条件组对象的数组，用于实现逻辑嵌套。|

**基础条件 (`conditions`数组中的元素) 对象:**

| 字段 | 类型 | 必须 | 描述 |
| :--- | :--- | :--- | :--- |
| `field` | String | 是 | 字段或表达式。|
| `operator` | String | 是 | 运算符，见下表。|
| `value` | Any | 否 | 筛选值。对于`isNotNull`等无值运算符，此字段可省略。|

**支持的 `operator`:**

| 运算符 | 描述 | `value` 类型 |
| :--- | :--- | :--- |
| `eq` | 等于 | Any |
| `neq` | 不等于 | Any |
| `gt` | 大于 | Number/String |
| `gte` | 大于等于 | Number/String |
| `lt` | 小于 | Number/String |
| `lte` | 小于等于 | Number/String |
| `in` | 包含 | Array |
| `notIn` | 不包含 | Array |
| `like` | 模糊匹配 | String |
| `isNull` | 为空 | (无) |
| `isNotNull` | 不为空 | (无) |

### 3.8. `order_by` 数组

数组中的每一项都是一个定义排序规则的对象。

| 字段 | 类型 | 必须 | 描述 |
| :--- | :--- | :--- | :--- |
| `expr` | String | 是 | 排序依据的字段或表达式。|
| `desc` | Boolean | 否 | **默认为`false`** (升序ASC)。若为`true`，则为降序DESC。|

## 4. 复杂`wheres`示例

(保持第4章`wheres`示例不变...)

## 5. 查询示例

### 5.1 复杂条件查询示例 (无CTE)

**分析目标**: 找出在`profiles_db`数据库中，所有活跃的 (`active`) 客户里，那些或者身为高级会员 (`is_premium`) 且有过大额订单 (>1000)，或者是`USA`地区且在`@start_date`之后下过单的客户ID和名称。

**生成的SQL预览**:

```sql
SELECT DISTINCT
  c.customer_id,
  c.customer_name
FROM profiles_db.customers AS c
INNER JOIN sales_db.orders AS o
  ON c.customer_id = o.customer_id
WHERE
  c.status = 'active'
  AND (
    (c.is_premium = true AND o.total_amount > 1000)
    OR (c.region = 'USA' AND o.order_date >= '2024-01-01')
  );
```

**对应的API请求JSON**:

```json
{
  "dataSource": "clickhouse_prod",
  "params": {
    "start_date": "2024-01-01"
  },
  "query": {
    "from": {
      "table": { "database": "profiles_db", "name": "customers" },
      "alias": "c"
    },
    "select": [
      { "expr": "DISTINCT c.customer_id" },
      { "expr": "c.customer_name" }
    ],
    "joins": [
      {
        "table": { "database": "sales_db", "name": "orders" },
        "alias": "o",
        "type": "inner",
        "on": "c.customer_id = o.customer_id"
      }
    ],
    "wheres": {
      "conjunction": "and",
      "conditions": [
        { "field": "c.status", "operator": "eq", "value": "'active'" }
      ],
      "groups": [
        {
          "conjunction": "or",
          "comment": "高级会员的大额订单 或 USA地区的新近订单",
          "groups": [
            {
              "conjunction": "and",
              "conditions": [
                { "field": "c.is_premium", "operator": "eq", "value": true },
                { "field": "o.total_amount", "operator": "gt", "value": 1000 }
              ]
            },
            {
              "conjunction": "and",
              "conditions": [
                { "field": "c.region", "operator": "eq", "value": "'USA'" },
                { "field": "o.order_date", "operator": "gte", "value": "@start_date" }
              ]
            }
          ]
        }
      ]
    }
  }
}
```

### 5.2 聚合后筛选示例 (HAVING)

**分析目标**: 找出在`sales_db`中，哪些客户 (`customer_id`) 的总订单数超过3单，且总消费金额大于5000。

**对应的API请求JSON**:

```json
{
  "dataSource": "clickhouse_prod",
  "query": {
    "from": {
      "table": { "database": "sales_db", "name": "orders" },
      "alias": "o"
    },
    "select": [
      { "expr": "o.customer_id" },
      { "expr": "COUNT(o.order_id)", "alias": "total_orders" },
      { "expr": "SUM(o.total_amount)", "alias": "total_spent" }
    ],
    "group_by": [ "o.customer_id" ],
    "having": {
      "conjunction": "and",
      "conditions": [
        { "field": "COUNT(o.order_id)", "operator": "gte", "value": 3 },
        { "field": "SUM(o.total_amount)", "operator": "gt", "value": 5000 }
      ]
    },
    "order_by": [
      { "expr": "total_spent", "desc": true }
    ]
  }
}
```

### 5.3 终极分析查询示例 (使用CTE)

**分析目标**: 计算指定客户 (`@customer_id`) 每个月的销售额，并与上月、去年同月进行比较。同时，计算该客户当月销售额占所有客户当月总销售额的比例，以及该客户到当月为止的累计销售额。

**对应的API请求JSON**:

```json
{
  "dataSource": "clickhouse_prod",
  "dryRun": true,
  "params": {
    "customer_id": "some-customer-uuid"
  },
  "ctes": [
    {
      "alias": "customer_monthly_sales",
      "query": {
        "from": {
          "table": { "database": "sales_db", "name": "orders" },
          "alias": "o"
        },
        "select": [
          { "expr": "toStartOfMonth(o.order_date)", "alias": "sale_month" },
          { "expr": "c.customer_id" },
          { "expr": "c.customer_name" },
          { "expr": "SUM(o.total_amount)", "alias": "monthly_spent" }
        ],
        "joins": [
          {
            "table": { "database": "profiles_db", "name": "customers" },
            "alias": "c",
            "type": "inner",
            "on": "o.customer_id = c.customer_id"
          }
        ],
        "group_by": ["sale_month", "c.customer_id", "c.customer_name"]
      }
    },
    {
      "alias": "metrics",
      "query": {
        "from": {
          "table": { "name": "customer_monthly_sales" }
        },
        "select": [
          { "expr": "sale_month" },
          { "expr": "customer_id" },
          { "expr": "customer_name" },
          { "expr": "monthly_spent" },
          { "expr": "if(lag(monthly_spent, 1) OVER (PARTITION BY customer_id ORDER BY sale_month) > 0, (monthly_spent - lag(monthly_spent, 1) OVER (PARTITION BY customer_id ORDER BY sale_month)) / lag(monthly_spent, 1) OVER (PARTITION BY customer_id ORDER BY sale_month), NULL)", "alias": "mom_growth" },
          { "expr": "lag(monthly_spent, 12) OVER (PARTITION BY customer_id ORDER BY sale_month)", "alias": "yoy_sales" },
          { "expr": "monthly_spent / SUM(monthly_spent) OVER (PARTITION BY sale_month)", "alias": "percentage_of_total" },
          { "expr": "SUM(monthly_spent) OVER (PARTITION BY customer_id ORDER BY sale_month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)", "alias": "cumulative_spent" }
        ]
      }
    }
  ],
  "query": {
    "from": {
      "table": { "name": "metrics" }
    },
    "select": [
      { "expr": "sale_month" },
      { "expr": "customer_name" },
      { "expr": "monthly_spent" },
      { "expr": "mom_growth" },
      { "expr": "yoy_sales" },
      { "expr": "percentage_of_total" },
      { "expr": "cumulative_spent" }
    ],
    "wheres": {
      "conjunction": "and",
      "conditions": [
        { "field": "customer_id", "operator": "eq", "value": "@customer_id" }
      ]
    },
    "order_by": [
      { "expr": "sale_month", "desc": true }
    ],
    "limit": 24
  }
}
```
