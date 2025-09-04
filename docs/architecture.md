# 通用查询API系统架构文档

## 介绍

本文档阐述了通用查询API的整体后端架构，包括系统设计、技术栈、组件组织和实施标准。其主要目标是为AI驱动的开发提供指导性的架构蓝图，确保整个项目生命周期中的一致性和对所选模式和技术的遵循。

**项目背景：**
通用查询API是一个革命性的企业级数据查询中间件系统，通过结构化JSON查询定义为异构数据源（ClickHouse、Apache Doris、MySQL）提供统一接口。该系统消除了SQL注入风险，同时支持高级SQL特性，如CTE、复杂JOIN和窗口函数。

### 起始模板或现有项目

无 - 这是一个使用FastAPI最佳实践和现代Python开发模式从头开发的绿地项目。

### 变更日志

| 日期 | 版本 | 描述 | 作者 |
|------|------|------|------|
| 2025-01-23 | 1.0 | 初始架构文档创建 | Winston (架构师) |

## 高层架构

### 技术总结

通用查询API遵循基于FastAPI构建的现代微服务架构，全栈采用async/await模式。系统实现分层架构，将关注点分离为表示层（API）、业务逻辑层（查询处理）、数据访问层（连接池）和集成层（SQL转换）。架构优先考虑水平扩展性、容错性和开发者体验，同时保持严格的安全边界和性能要求。

### 高层概览

**架构风格**：异步优先设计的微服务架构
**仓库结构**：统一开发体验的单体仓库
**服务架构**：内部模块化组织的单一微服务
**主要数据流**：JSON查询请求 → 验证 → SQL转换 → 数据库执行 → 响应格式化

**关键架构决策**：
1. **微服务优于单体**：独立部署和扩展能力
2. **全栈异步/等待**：I/O密集型操作的最大并发性
3. **SQLGlot集成**：统一SQL方言转换层
4. **连接池隔离**：每个数据源独立池以实现故障隔离
5. **JSON优先API设计**：结构化数据交换防止注入攻击

### 高层项目图

```mermaid
graph TB
    Client[客户端应用<br/>Laravel前端] --> LB[负载均衡器]
    LB --> API[FastAPI网关<br/>端口8000]
    
    API --> Auth[认证<br/>中间件]
    Auth --> Valid[请求<br/>验证]
    Valid --> QP[查询处理器<br/>核心引擎]
    
    QP --> SQLGlot[SQLGlot<br/>转换引擎]
    QP --> Cache[查询缓存<br/>内存/Redis]
    
    SQLGlot --> CPM[连接池<br/>管理器]
    
    CPM --> CH[ClickHouse<br/>连接池]
    CPM --> Doris[Apache Doris<br/>连接池]
    CPM --> MySQL[MySQL<br/>连接池]
    
    CH --> CHDB[(ClickHouse<br/>数据库)]
    Doris --> DorisDB[(Doris<br/>数据库)]
    MySQL --> MySQLDB[(MySQL<br/>数据库)]
    
    API --> Monitor[监控<br/>Prometheus指标]
    API --> Logs[结构化<br/>日志]
    
    Monitor --> Grafana[Grafana<br/>仪表板]
    Logs --> ELK[ELK栈<br/>日志分析]
```

### 架构和设计模式

- **仓库模式：** 为不同数据库类型抽象数据访问逻辑 - _原理：_ 实现跨异构数据源的一致接口并简化测试
- **工厂模式：** 基于数据源类型创建适当的数据库连接 - _原理：_ 支持具有统一配置管理的多种数据库类型
- **熔断器模式：** 防止数据库故障导致的级联失败 - _原理：_ 确保单个数据源不可用时的服务弹性
- **命令模式：** 封装不同SQL方言的查询执行逻辑 - _原理：_ 将查询构建与执行分离，便于扩展
- **依赖注入：** 管理服务依赖并提高可测试性 - _原理：_ FastAPI的内置DI系统促进清洁架构和测试
- **异步/等待模式：** 整个栈的非阻塞I/O操作 - _原理：_ 为数据库密集型工作负载最大化并发性

## 技术栈

### 云基础设施

- **提供商：** Docker容器（云无关部署）
- **关键服务：** 容器编排、负载均衡、服务发现
- **部署区域：** 初期单区域，计划多区域能力

### 技术栈表

| 类别 | 技术 | 版本 | 用途 | 原理 |
|------|------|------|------|------|
| **语言** | Python | 3.9+ | 主要开发语言 | 出色的异步支持，丰富的生态系统，团队专长 |
| **框架** | FastAPI | 0.104.1 | Web框架和API服务器 | 自动OpenAPI文档，异步优先，高性能 |
| **SQL转换** | SQLGlot | 19.0.1 | SQL方言转换 | 业界领先的SQL解析和转换 |
| **数据库驱动** | clickhouse-driver | 0.2.6 | ClickHouse连接 | 原生协议，异步支持 |
| **数据库驱动** | PyMySQL | 1.1.0 | Doris/MySQL连接 | Doris的MySQL协议兼容性 |
| **验证** | Pydantic | 2.5.2 | 数据验证和序列化 | 类型安全，自动验证，JSON模式 |
| **配置** | pydantic-settings | 2.1.0 | 环境配置 | 类型安全的配置管理 |
| **HTTP客户端** | httpx | 0.25.2 | 外部API调用 | 集成的异步HTTP客户端 |
| **测试** | pytest | 7.4.3 | 单元和集成测试 | 异步测试支持，夹具，插件 |
| **测试** | pytest-asyncio | 0.21.1 | 异步测试支持 | 启用异步测试执行 |
| **格式化** | black | 23.11.0 | 代码格式化 | 一致的代码风格 |
| **格式化** | isort | 5.12.0 | 导入排序 | 有组织的导入语句 |
| **检查** | flake8 | 6.1.0 | 代码质量检查 | PEP 8合规性和错误检测 |
| **部署** | Docker | 20.10+ | 容器化 | 一致的部署环境 |
| **编排** | Docker Compose | 2.0+ | 本地开发 | 多容器应用管理 |
| **监控** | prometheus-client | 0.19.0 | 指标收集 | 可观察性的标准指标格式 |
| **日志** | structlog | 23.2.0 | 结构化日志 | 带关联ID的JSON日志 |

## 数据模型

### QueryRequest（查询请求）

**用途：** 所有查询请求的主要输入模型，表示结构化JSON查询定义

**关键属性：**
- dataSource: string - 目标数据库标识符（必需）
- dryRun: boolean - 返回SQL而不执行（默认：false）
- params: dict - 参数替换值（可选）
- cacheControl: CacheControl - 缓存行为配置（可选）
- ctes: List[CTE] - 公共表表达式定义（可选）
- query: QueryDefinition - 主查询结构（必需）

**关系：**
- 包含一个QueryDefinition（主查询）
- 包含多个CTE定义
- 引用已配置的数据源

### QueryDefinition（查询定义）

**用途：** 通过JSON表示支持完整SQL功能的核心查询结构

**关键属性：**
- from_table: FromClause - 源表/CTE规范（必需）
- select: List[SelectField] - 要检索的字段（必需）
- joins: List[JoinClause] - 表连接定义（可选）
- wheres: ConditionGroup - 过滤条件树（可选）
- group_by: List[str] - 分组字段表达式（可选）
- having: ConditionGroup - 聚合后过滤器（可选）
- order_by: List[OrderField] - 排序规范（可选）
- limit: int - 结果行限制（可选）
- offset: int - 结果分页偏移（可选）

**关系：**
- 嵌套在QueryRequest内
- 被CTE定义引用
- 包含子句的多个子对象

### ConditionGroup（条件组）

**用途：** 分层条件结构，支持复杂WHERE/HAVING子句构建，可无限嵌套

**关键属性：**
- conjunction: str - 逻辑操作符（"and" | "or"）
- conditions: List[Condition] - 基本条件表达式
- groups: List[ConditionGroup] - 嵌套条件组
- comment: str - 可读性的可选描述

**关系：**
- 嵌套组的自引用
- 包含多个Condition对象
- 用于QueryDefinition的wheres/having

### DataSourceConfig（数据源配置）

**用途：** 数据库连接参数和池设置的配置模型

**关键属性：**
- name: str - 唯一数据源标识符
- type: str - 数据库类型（clickhouse|doris|mysql）
- host: str - 数据库服务器主机名
- port: int - 数据库服务器端口
- database: str - 默认数据库名
- username: str - 连接用户名
- password: str - 连接密码（加密）
- pool_config: PoolConfig - 连接池设置
- timeout_config: TimeoutConfig - 查询超时设置

**关系：**
- 被QueryRequest.dataSource引用
- 包含PoolConfig和TimeoutConfig对象

## 组件

### 查询处理器（核心引擎）

**职责：** 协调完整的查询处理管道，从请求验证到响应格式化

**关键接口：**
- POST /api/v1/query - 主要查询执行端点
- GET /api/v1/health - 服务健康检查端点
- GET /api/v1/metrics - Prometheus指标端点

**依赖关系：** 认证服务、验证服务、SQL转换服务、连接池管理器

**技术栈：** 带异步请求处理器的FastAPI路由器、Pydantic验证、结构化日志

### SQL转换服务

**职责：** 使用SQLGlot引擎将结构化JSON查询转换为数据库特定的SQL方言

**关键接口：**
- translate_query(query: QueryDefinition, dialect: str) -> str
- validate_syntax(sql: str) -> ValidationResult
- optimize_query(sql: str, dialect: str) -> str

**依赖关系：** SQLGlot库、方言配置、查询优化规则

**技术栈：** SQLGlot 19.0.1、自定义方言适配器、SQL优化规则引擎

### 连接池管理器

**职责：** 跨多个异构数据源管理数据库连接，具有独立池配置

**关键接口：**
- get_connection(datasource: str) -> AsyncConnection
- execute_query(datasource: str, sql: str, params: dict) -> QueryResult
- health_check(datasource: str) -> HealthStatus

**依赖关系：** 数据库驱动、连接池库、健康检查监控

**技术栈：** ClickHouse的clickhouse-driver、Doris/MySQL的PyMySQL、asyncio连接池

### 认证服务

**职责：** 验证API密钥并管理所有查询操作的访问控制

**关键接口：**
- validate_api_key(key: str) -> AuthResult
- get_user_permissions(key: str) -> PermissionSet
- log_access_attempt(key: str, endpoint: str) -> None

**依赖关系：** API密钥存储、速率限制服务、访问日志

**技术栈：** FastAPI依赖项、JWT令牌（未来）、Redis速率限制

### 响应格式化器

**职责：** 将查询结果标准化为带元数据的一致JSON响应格式

**关键接口：**
- format_success_response(data: Any, metadata: dict) -> JSONResponse
- format_error_response(error: Exception) -> JSONResponse
- format_dry_run_response(sql: str, metadata: dict) -> JSONResponse

**依赖关系：** 查询结果对象、错误处理服务、响应模式

**技术栈：** Pydantic响应模型、FastAPI JSONResponse、自定义序列化

### 组件图

```mermaid
graph TB
    subgraph "FastAPI应用"
        Router[API路由器] --> Auth[认证中间件]
        Auth --> Valid[请求验证器]
        Valid --> QP[查询处理器]
        
        QP --> Trans[SQL转换器]
        QP --> Cache[查询缓存]
        QP --> Format[响应格式化器]
        
        Trans --> CPM[连接池管理器]
        
        subgraph "数据源"
            CPM --> CH[ClickHouse池]
            CPM --> Doris[Doris池] 
            CPM --> MySQL[MySQL池]
        end
        
        subgraph "横切关注点"
            Logger[结构化日志器]
            Monitor[指标收集器]
            Health[健康检查器]
        end
        
        QP --> Logger
        QP --> Monitor
        CPM --> Health
    end
```

## 核心工作流程

```mermaid
sequenceDiagram
    participant Client as 客户端
    participant API as FastAPI网关
    participant Auth as 认证
    participant Validator as 请求验证器
    participant Processor as 查询处理器
    participant Translator as SQL转换器
    participant PoolMgr as 池管理器
    participant DB as 数据库
    participant Cache as 查询缓存

    Client->>API: POST /query (JSON)
    API->>Auth: 验证API密钥
    Auth-->>API: 认证结果
    
    alt 认证失败
        API-->>Client: 401 未授权
    else 认证成功
        API->>Validator: 验证请求模式
        Validator-->>API: 验证结果
        
        alt 验证失败
            API-->>Client: 400 请求错误
        else 验证成功
            API->>Processor: 处理查询
            
            alt 试运行模式
                Processor->>Translator: 转换为SQL
                Translator-->>Processor: 生成的SQL
                Processor-->>API: SQL响应
            else 执行模式
                Processor->>Cache: 检查缓存
                Cache-->>Processor: 缓存未命中/命中
                
                alt 缓存命中
                    Processor-->>API: 缓存结果
                else 缓存未命中
                    Processor->>Translator: 转换为SQL
                    Translator-->>Processor: 方言特定SQL
                    Processor->>PoolMgr: 执行查询
                    PoolMgr->>DB: SQL执行
                    DB-->>PoolMgr: 结果集
                    PoolMgr-->>Processor: 格式化结果
                    Processor->>Cache: 存储结果
                    Processor-->>API: 查询结果
                end
            end
            
            API-->>Client: JSON响应
        end
    end
```

## REST API规范

```yaml
openapi: 3.0.0
info:
  title: 通用查询API
  version: 1.0.0
  description: 企业级数据查询中间件，通过结构化JSON查询支持多种数据库类型
  contact:
    name: API支持
    email: support@universalqueryapi.com
  license:
    name: MIT
    url: https://opensource.org/licenses/MIT

servers:
  - url: http://localhost:8000/api/v1
    description: 本地开发服务器
  - url: https://api.universalquery.com/v1
    description: 生产服务器

security:
  - ApiKeyAuth: []

paths:
  /query:
    post:
      summary: 执行结构化查询
      description: 处理结构化JSON查询并返回结果或生成的SQL
      operationId: executeQuery
      tags:
        - 查询执行
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/QueryRequest'
            examples:
              simple_select:
                summary: 简单SELECT查询
                value:
                  dataSource: "clickhouse_prod"
                  query:
                    from:
                      table:
                        name: "users"
                      alias: "u"
                    select:
                      - expr: "u.id"
                      - expr: "u.name"
                      - expr: "u.email"
                    limit: 100
              complex_join:
                summary: 带CTE的复杂JOIN
                value:
                  dataSource: "doris_analytics"
                  params:
                    start_date: "2024-01-01"
                  ctes:
                    - alias: "user_stats"
                      query:
                        from:
                          table:
                            name: "user_events"
                          alias: "ue"
                        select:
                          - expr: "ue.user_id"
                          - expr: "COUNT(*)"
                            alias: "event_count"
                        wheres:
                          conjunction: "and"
                          conditions:
                            - field: "ue.event_date"
                              operator: "gte"
                              value: "@start_date"
                        group_by:
                          - "ue.user_id"
                  query:
                    from:
                      table:
                        name: "users"
                      alias: "u"
                    select:
                      - expr: "u.name"
                      - expr: "us.event_count"
                    joins:
                      - table:
                          name: "user_stats"
                        alias: "us"
                        type: "inner"
                        on: "u.id = us.user_id"
      responses:
        '200':
          description: 查询执行成功
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/QueryResponse'
              examples:
                success_data:
                  summary: 成功的数据响应
                  value:
                    data:
                      - id: 1
                        name: "张三"
                        email: "zhang@example.com"
                      - id: 2
                        name: "李四"
                        email: "li@example.com"
                    meta:
                      execution_time_ms: 45
                      row_count: 2
                      query_id: "qry_12345"
                      data_source: "clickhouse_prod"
                dry_run:
                  summary: 试运行响应
                  value:
                    sql: "SELECT u.id, u.name, u.email FROM users u LIMIT 100"
                    meta:
                      dialect: "clickhouse"
                      query_id: "qry_12346"
                      parameters_resolved: true
        '400':
          description: 无效请求
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ErrorResponse'
        '401':
          description: 需要认证
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ErrorResponse'
        '403':
          description: 访问被拒绝
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ErrorResponse'
        '500':
          description: 内部服务器错误
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ErrorResponse'

  /health:
    get:
      summary: 健康检查
      description: 检查服务和数据库连接健康状态
      operationId: healthCheck
      tags:
        - 系统
      security: []
      responses:
        '200':
          description: 服务健康
          content:
            application/json:
              schema:
                type: object
                properties:
                  status:
                    type: string
                    enum: [healthy, degraded, unhealthy]
                  timestamp:
                    type: string
                    format: date-time
                  checks:
                    type: object
                    properties:
                      database_connections:
                        type: object
                        additionalProperties:
                          type: object
                          properties:
                            status:
                              type: string
                              enum: [up, down]
                            response_time_ms:
                              type: integer
                            error:
                              type: string

  /metrics:
    get:
      summary: Prometheus指标
      description: 导出Prometheus兼容的指标
      operationId: getMetrics
      tags:
        - 系统
      security: []
      responses:
        '200':
          description: 指标数据
          content:
            text/plain:
              schema:
                type: string

components:
  securitySchemes:
    ApiKeyAuth:
      type: apiKey
      in: header
      name: X-API-Key

  schemas:
    QueryRequest:
      type: object
      required:
        - dataSource
        - query
      properties:
        dataSource:
          type: string
          description: 目标数据库标识符
          example: "clickhouse_prod"
        dryRun:
          type: boolean
          description: 返回生成的SQL而不执行
          default: false
        params:
          type: object
          description: 参数替换值
          additionalProperties: true
        cacheControl:
          $ref: '#/components/schemas/CacheControl'
        ctes:
          type: array
          items:
            $ref: '#/components/schemas/CTE'
        query:
          $ref: '#/components/schemas/QueryDefinition'

    QueryDefinition:
      type: object
      required:
        - from
        - select
      properties:
        from:
          $ref: '#/components/schemas/FromClause'
        select:
          type: array
          items:
            $ref: '#/components/schemas/SelectField'
        joins:
          type: array
          items:
            $ref: '#/components/schemas/JoinClause'
        wheres:
          $ref: '#/components/schemas/ConditionGroup'
        group_by:
          type: array
          items:
            type: string
        having:
          $ref: '#/components/schemas/ConditionGroup'
        order_by:
          type: array
          items:
            $ref: '#/components/schemas/OrderField'
        limit:
          type: integer
          minimum: 1
          maximum: 10000
          default: 1000
        offset:
          type: integer
          minimum: 0
          default: 0

    FromClause:
      type: object
      required:
        - table
        - alias
      properties:
        table:
          type: object
          required:
            - name
          properties:
            name:
              type: string
            database:
              type: string
        alias:
          type: string

    SelectField:
      type: object
      required:
        - expr
      properties:
        expr:
          type: string
          description: 字段表达式或函数
        alias:
          type: string
          description: 结果列别名

    JoinClause:
      type: object
      required:
        - table
        - alias
        - on
      properties:
        table:
          type: object
          required:
            - name
          properties:
            name:
              type: string
            database:
              type: string
        alias:
          type: string
        type:
          type: string
          enum: [inner, left, right, full]
          default: inner
        on:
          type: string
          description: 连接条件表达式

    ConditionGroup:
      type: object
      required:
        - conjunction
      properties:
        conjunction:
          type: string
          enum: [and, or]
        comment:
          type: string
        conditions:
          type: array
          items:
            $ref: '#/components/schemas/Condition'
        groups:
          type: array
          items:
            $ref: '#/components/schemas/ConditionGroup'

    Condition:
      type: object
      required:
        - field
        - operator
      properties:
        field:
          type: string
        operator:
          type: string
          enum: [eq, neq, gt, gte, lt, lte, in, notIn, like, isNull, isNotNull]
        value:
          description: 条件值（isNull/isNotNull不需要）

    OrderField:
      type: object
      required:
        - expr
      properties:
        expr:
          type: string
        desc:
          type: boolean
          default: false

    CTE:
      type: object
      required:
        - alias
        - query
      properties:
        alias:
          type: string
        query:
          $ref: '#/components/schemas/QueryDefinition'

    CacheControl:
      type: object
      properties:
        ttl:
          type: integer
          description: 缓存TTL（秒）
          default: 3600
        force_refresh:
          type: boolean
          description: 强制缓存刷新
          default: false

    QueryResponse:
      type: object
      properties:
        data:
          type: array
          items:
            type: object
            additionalProperties: true
        sql:
          type: string
          description: 生成的SQL（试运行模式）
        meta:
          type: object
          properties:
            execution_time_ms:
              type: integer
            row_count:
              type: integer
            query_id:
              type: string
            data_source:
              type: string
            dialect:
              type: string
            parameters_resolved:
              type: boolean

    ErrorResponse:
      type: object
      required:
        - error
      properties:
        error:
          type: object
          required:
            - message
            - type
          properties:
            message:
              type: string
            type:
              type: string
              enum: [validation_error, authentication_error, authorization_error, query_error, connection_error, internal_error]
            details:
              type: object
              additionalProperties: true
            query_id:
              type: string
```

## 数据库架构

通用查询API作为无状态中间件服务运行，不需要自己的持久数据库架构。服务连接到外部数据源（ClickHouse、Apache Doris、MySQL），但不永久存储任何应用状态或查询结果。

**配置存储：**
- 数据源配置存储在YAML文件中
- API密钥通过环境变量管理
- 查询缓存存储在内存中（第二阶段计划Redis）

**外部数据库架构要求：**
服务可以连接到支持平台上的任何现有数据库架构。不对目标数据库施加特定的架构要求。

## 源码树

```plaintext
query-server/
├── src/                        # 源代码
│   ├── __init__.py
│   ├── main.py                 # FastAPI应用程序入口点
│   ├── api/                    # API层
│   │   ├── __init__.py
│   │   ├── routes/             # API路由定义
│   │   │   ├── __init__.py
│   │   │   ├── query.py        # 查询执行端点
│   │   │   ├── health.py       # 健康检查端点
│   │   │   └── metrics.py      # 指标端点
│   │   ├── middleware/         # FastAPI中间件
│   │   │   ├── __init__.py
│   │   │   ├── auth.py         # 认证中间件
│   │   │   ├── cors.py         # CORS中间件
│   │   │   ├── logging.py      # 请求日志中间件
│   │   │   └── error_handler.py # 全局错误处理
│   │   └── dependencies.py     # FastAPI依赖项
│   ├── core/                   # 核心业务逻辑
│   │   ├── __init__.py
│   │   ├── query_processor.py  # 主查询处理引擎
│   │   ├── sql_translator.py   # SQLGlot集成
│   │   ├── connection_manager.py # 数据库连接管理
│   │   ├── cache_manager.py    # 查询结果缓存
│   │   ├── auth_manager.py     # API密钥认证
│   │   └── metrics_collector.py # 性能指标
│   ├── models/                 # Pydantic数据模型
│   │   ├── __init__.py
│   │   ├── request.py          # 请求模型（QueryRequest等）
│   │   ├── response.py         # 响应模型（QueryResponse等）
│   │   ├── config.py           # 配置模型
│   │   └── database.py         # 数据库连接模型
│   ├── services/               # 外部服务集成
│   │   ├── __init__.py
│   │   ├── clickhouse.py       # ClickHouse客户端服务
│   │   ├── doris.py           # Apache Doris客户端服务
│   │   ├── mysql.py           # MySQL客户端服务
│   │   └── health_check.py    # 健康监控服务
│   ├── utils/                  # 实用工具函数
│   │   ├── __init__.py
│   │   ├── logging.py         # 结构化日志设置
│   │   ├── config_loader.py   # 配置加载
│   │   ├── sql_utils.py       # SQL实用函数
│   │   └── validation.py      # 自定义验证助手
│   └── exceptions/             # 自定义异常类
│       ├── __init__.py
│       ├── query_exceptions.py # 查询处理错误
│       ├── database_exceptions.py # 数据库连接错误
│       └── auth_exceptions.py  # 认证错误
├── tests/                      # 测试套件
│   ├── __init__.py
│   ├── conftest.py            # Pytest配置和夹具
│   ├── unit/                  # 单元测试
│   │   ├── __init__.py
│   │   ├── test_query_processor.py
│   │   ├── test_sql_translator.py
│   │   ├── test_connection_manager.py
│   │   └── test_models.py
│   ├── integration/           # 集成测试
│   │   ├── __init__.py
│   │   ├── test_api_endpoints.py
│   │   ├── test_database_connections.py
│   │   └── test_end_to_end.py
│   └── fixtures/              # 测试数据夹具
│       ├── queries/           # 示例查询JSON文件
│       └── responses/         # 预期响应JSON文件
├── config/                    # 配置文件
│   ├── datasources.yaml      # 数据库连接配置
│   ├── logging.yaml          # 日志配置
│   └── app_config.yaml       # 应用程序设置
├── docs/                      # 文档
│   ├── api/                  # API文档
│   │   ├── openapi.yaml      # OpenAPI规范
│   │   └── examples/         # 请求/响应示例
│   ├── architecture.md       # 本文档
│   ├── prd.md               # 产品需求
│   ├── deployment.md        # 部署指南
│   └── troubleshooting.md   # 常见问题和解决方案
├── scripts/                  # 开发和部署脚本
│   ├── setup.py             # 环境设置
│   ├── run_tests.py         # 测试执行
│   ├── generate_docs.py     # API文档生成
│   └── deploy.sh            # 部署脚本
├── docker/                   # Docker配置
│   ├── Dockerfile           # 生产容器
│   ├── Dockerfile.dev       # 开发容器
│   └── docker-compose.yml   # 多服务组合
├── requirements/             # Python依赖项
│   ├── base.txt             # 核心依赖项
│   ├── dev.txt              # 开发依赖项
│   └── test.txt             # 测试依赖项
├── .env.example             # 环境变量模板
├── .gitignore              # Git忽略规则
├── .dockerignore           # Docker忽略规则
├── pyproject.toml          # Python项目配置
├── README.md               # 项目README
└── LICENSE                 # 许可证文件
```

## 基础设施和部署

### 基础设施即代码

- **工具：** Docker Compose 2.0+
- **位置：** `docker/docker-compose.yml`
- **方法：** 基于容器的部署，采用基础设施即代码原则

### 部署策略

- **策略：** 基于Docker容器的蓝绿部署
- **CI/CD平台：** GitHub Actions
- **管道配置：** `.github/workflows/deploy.yml`

### 环境

- **开发环境：** 带测试数据库的本地Docker Compose
- **预发环境：** 带生产类似数据的Docker Swarm或Kubernetes集群
- **生产环境：** 具有高可用性和自动扩展的Kubernetes集群

### 环境晋升流程

```
开发环境（本地） → 预发环境（Docker Swarm） → 生产环境（Kubernetes）
        ↓                      ↓                        ↓
   功能测试              集成测试                实时流量
   单元测试             端到端测试             生产监控
```

### 回滚策略

- **主要方法：** 蓝绿部署，瞬间流量切换
- **触发条件：** 健康检查失败、错误率飙升>1%、响应时间>10秒
- **恢复时间目标：** < 5分钟

## 错误处理策略

### 通用方法

- **错误模型：** 具有自定义错误类型和结构化错误响应的异常层次结构
- **异常层次：** BaseQueryException → QueryValidationError、DatabaseConnectionError、SQLTranslationError
- **错误传播：** 带适当异常处理和资源清理的异步上下文管理器

### 日志标准

- **库：** structlog 23.2.0
- **格式：** 带结构化字段的JSON（时间戳、级别、消息、上下文）
- **级别：** DEBUG、INFO、WARNING、ERROR、CRITICAL，带相应使用指南
- **必需上下文：**
  - 关联ID：每个请求生成UUID4格式
  - 服务上下文：service_name、version、environment
  - 用户上下文：API密钥哈希、请求IP、用户代理（无PII）

### 错误处理模式

#### 外部API错误

- **重试策略：** 带抖动的指数退避，最大3次重试
- **熔断器：** 5次失败触发30秒开放状态
- **超时配置：** 30秒查询超时，5秒连接超时
- **错误转换：** 数据库特定错误映射到通用错误类型

#### 业务逻辑错误

- **自定义异常：** QueryValidationError、UnsupportedQueryError、DataSourceNotFoundError
- **用户友好错误：** 友好消息，技术细节在单独字段中
- **错误代码：** 结构化错误代码（QE001、DB002、AUTH003）

#### 数据一致性

- **事务策略：** 连接级事务，带回滚能力
- **补偿逻辑：** 自动清理部分查询状态
- **幂等性：** 通过请求指纹实现查询执行幂等性

## 编码标准

### 核心标准

- **语言和运行时：** Python 3.9+，强制async/await模式
- **样式和检查：** black、isort、flake8，带pre-commit钩子
- **测试组织：** 带异步支持的pytest，测试镜像源码结构

### 命名约定

| 元素 | 约定 | 示例 |
|------|------|------|
| 类 | PascalCase | QueryProcessor、DatabaseConnection |
| 函数 | snake_case | execute_query、validate_request |
| 变量 | snake_case | query_result、connection_pool |
| 常量 | UPPER_SNAKE_CASE | DEFAULT_TIMEOUT、MAX_RETRIES |
| 文件 | snake_case | query_processor.py、health_check.py |

### 关键规则

- **强制异步/等待：** 所有I/O操作必须使用async/await，从不阻塞调用
- **仅结构化日志：** 使用带关联ID的structlog，从不打印语句
- **异常处理：** 始终使用带特定异常类型的try/except，带上下文日志
- **API响应格式：** 所有响应必须使用带元数据的标准化响应模型
- **连接管理：** 始终使用连接池，从不直接数据库连接
- **输入验证：** 所有外部输入在API边界用Pydantic模型验证
- **安全头：** 所有响应包含安全头（CORS、CSP等）

## 测试策略和标准

### 测试理念

- **方法：** 测试驱动开发，全面覆盖率要求
- **覆盖率目标：** 85%单元测试覆盖率，70%集成测试覆盖率
- **测试金字塔：** 70%单元，20%集成，10%端到端

### 测试类型和组织

#### 单元测试

- **框架：** pytest 7.4.3
- **文件约定：** tests/unit/中的test_*.py文件镜像源码结构
- **位置：** `tests/unit/` 目录
- **模拟库：** unittest.mock带异步支持
- **覆盖率要求：** 85%最小值

**AI代理要求：**
- 为所有公共方法和异步函数生成测试
- 覆盖边缘情况和错误条件，带特定断言
- 遵循AAA模式（安排、行动、断言），清晰的测试结构
- 模拟所有外部依赖，包括数据库连接

#### 集成测试

- **范围：** 使用测试容器的真实数据库连接的API端点
- **位置：** `tests/integration/` 目录
- **测试基础设施：**
  - **数据库：** 带PostgreSQL、ClickHouse、MySQL镜像的Testcontainers
  - **HTTP客户端：** httpx AsyncClient用于API测试
  - **测试数据：** 基于工厂的测试数据生成，带清理

#### 端到端测试

- **框架：** 带异步支持的pytest
- **范围：** 从API请求到数据库查询的完整用户工作流
- **环境：** 带生产类似数据的预发环境
- **测试数据：** 隔离的测试数据集，带自动清理

### 测试数据管理

- **策略：** 工厂模式，现实但合成的数据
- **夹具：** `tests/fixtures/`中复杂查询示例的JSON夹具
- **工厂：** 动态测试数据生成的Python工厂
- **清理：** 使用pytest夹具的自动测试数据清理

### 持续测试

- **CI集成：** GitHub Actions，跨Python版本的测试矩阵
- **性能测试：** 使用pytest-benchmark对关键路径进行负载测试
- **安全测试：** 使用safety和bandit进行依赖漏洞扫描

## 安全

### 输入验证

- **验证库：** Pydantic 2.5.2带自定义验证器
- **验证位置：** API边界，全面请求验证
- **必需规则：**
  - 所有外部输入必须针对严格模式验证
  - 任何处理前的API边界验证
  - 允许字段值和模式的白名单方法

### 认证和授权

- **认证方法：** 通过X-API-Key头的API密钥认证
- **会话管理：** 带API密钥验证的无状态认证
- **必需模式：**
  - API密钥必须在每个请求上验证
  - 每个API密钥的速率限制以防滥用
  - 所有认证请求的访问日志

### 秘密管理

- **开发：** 通过.env文件的环境变量（不提交）
- **生产：** Kubernetes秘密或Docker秘密
- **代码要求：**
  - 从不在源代码中硬编码秘密
  - 仅通过配置服务访问
  - 日志或错误消息中无秘密

### API安全

- **速率限制：** 每个API密钥每分钟100个请求
- **CORS策略：** 带明确允许列表的受限源
- **安全头：** HSTS、CSP、X-Content-Type-Options、X-Frame-Options
- **HTTPS强制：** 生产中HTTP重定向到HTTPS

### 数据保护

- **静态加密：** 敏感连接字符串的数据库级加密
- **传输加密：** 所有外部通信的TLS 1.3
- **PII处理：** 无PII日志，错误消息中的数据匿名化
- **日志限制：** 从不记录密码、API密钥或查询结果数据

### 依赖安全

- **扫描工具：** safety用于已知漏洞，bandit用于代码分析
- **更新策略：** 月度依赖更新，立即安全补丁
- **审批流程：** 补丁的自动依赖更新，主要版本的手动审查

### 安全测试

- **SAST工具：** bandit集成在CI/CD管道中
- **DAST工具：** OWASP ZAP用于API端点安全测试
- **渗透测试：** 生产API的季度安全评估

## 下一步

本架构文档为通用查询API开发提供了完整的技术基础。下一阶段应重点使用定义的模式和标准进行实施。

**立即行动：**
1. 使用定义的源码树结构设置开发环境
2. 遵循指定的技术栈实施核心组件
3. 从PRD的史诗1（项目基础与核心查询引擎）开始
4. 建立带定义测试和安全要求的CI/CD管道

**开发团队交接：**
架构专为AI驱动的开发而设计，具有清晰的组件边界、全面的错误处理和详细的编码标准。PRD中的每个史诗都可以按照这些架构指导原则独立实施。

---

*本架构文档使用BMAD™架构框架生成，作为通用查询API v2.0开发的最终技术参考。*