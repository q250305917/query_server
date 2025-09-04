# Universal Query API Product Requirements Document (PRD)

## Goals and Background Context

### Goals

- 提供统一的多数据源查询接口，消除SQL方言差异，实现"一次编写，处处查询"
- 通过结构化JSON查询定义，从根本上杜绝SQL注入安全风险
- 将新数据源接入时间从2-3周缩短至1-2天，提升85%的开发效率
- 支持高级SQL特性（CTE、复杂JOIN、窗口函数），满足企业级数据分析需求
- 优化查询性能，复杂查询响应时间改善30-50%
- 减少70%的数据源适配代码重复，降低维护成本
- 为Laravel开发团队提供简洁、可预测的RESTful API接口
- 支持水平扩展，满足100+ QPS的高并发查询需求

### Background Context

当前Laravel应用在处理多样化数据源（ClickHouse、Apache Doris、MongoDB等）时面临严重的技术债务。每个新数据源都需要从零开始编写查询构建代码，导致开发周期长、维护成本高、代码重复率达70%。Laravel ORM的设计无法充分利用现代分析数据库的性能优化特性，导致复杂查询响应缓慢。

通用查询API v2.0通过引入统一的JSON结构化查询定义，配合SQLGlot强大的SQL方言转译能力，为前端应用提供了一个安全、高效、易用的数据查询中间件。该系统不仅解决了SQL注入风险，还通过智能的连接池管理和查询优化，显著提升了查询性能，真正实现了多数据源的透明访问。

### Change Log

| Date | Version | Description | Author |
|------|---------|-------------|--------|
| 2025-01-23 | 1.0 | Initial PRD creation based on Project Brief v2.0 | John (PM) |

## Requirements

### Functional Requirements

1. **FR1**: 系统必须提供一个统一的`/query` RESTful API端点，接受JSON格式的结构化查询请求
2. **FR2**: 支持完整的SQL查询构建能力，包括SELECT、JOIN（INNER、LEFT、RIGHT、FULL）、WHERE、GROUP BY、HAVING、ORDER BY、LIMIT、OFFSET
3. **FR3**: 支持CTE（公共表表达式）定义和引用，CTE之间可以相互引用，支持递归CTE
4. **FR4**: 支持参数化查询，通过`params`对象传递变量值，防止SQL注入攻击
5. **FR5**: 支持复杂的嵌套过滤条件，通过树状结构的`wheres`对象支持任意深度的AND/OR逻辑组合
6. **FR6**: 提供`dryRun`模式，返回生成的SQL语句而不执行，用于调试和验证
7. **FR7**: 支持聚合函数（SUM、COUNT、AVG、MIN、MAX）和窗口函数（ROW_NUMBER、RANK、LAG、LEAD等）
8. **FR8**: 自动处理ClickHouse的特殊语法，如将普通JOIN转换为GLOBAL JOIN
9. **FR9**: 支持Apache Doris的MySQL协议兼容查询
10. **FR10**: 提供可配置的查询结果缓存策略，包括TTL设置和强制刷新选项
11. **FR11**: 支持跨库查询，通过`database`字段指定表所在的数据库/Schema
12. **FR12**: 返回统一格式的JSON响应，包含查询结果、执行时间、影响行数等元数据
13. **FR13**: 提供详细的错误信息，包括错误类型、错误位置、建议的修复方案
14. **FR14**: 支持批量参数替换，一个查询模板可以使用多组参数执行
15. **FR15**: 自动生成OpenAPI/Swagger文档，提供交互式API测试界面

### Non-Functional Requirements

1. **NFR1**: API响应时间P95必须小于5秒，P50小于2秒
2. **NFR2**: 系统必须支持至少100 QPS的并发查询请求
3. **NFR3**: 服务可用性必须达到99.5% SLA（每月停机时间不超过3.6小时）
4. **NFR4**: 内存占用必须控制在512MB以内，CPU使用率平均不超过2 cores
5. **NFR5**: 每个数据源必须维护独立的连接池，池大小可配置（默认10-50连接）
6. **NFR6**: 实现查询超时控制，默认30秒，可通过配置调整（1-300秒）
7. **NFR7**: 实现熔断机制，当数据源连续失败5次后自动熔断，30秒后尝试恢复
8. **NFR8**: 所有API调用必须通过API密钥认证，密钥通过Header传递
9. **NFR9**: 敏感信息（数据库密码、API密钥）必须加密存储，使用环境变量注入
10. **NFR10**: 系统必须兼容Python 3.9+，支持Docker容器化部署
11. **NFR11**: 提供健康检查端点`/health`，返回各数据源连接状态
12. **NFR12**: 实现结构化日志记录，包含请求ID、执行时间、查询指纹等
13. **NFR13**: 支持优雅关闭，确保进行中的查询能够完成
14. **NFR14**: 提供Prometheus格式的性能指标导出端点`/metrics`
15. **NFR15**: 开发者必须能在30分钟内学会使用所有核心API功能

## Technical Assumptions

### Repository Structure: Monorepo

项目采用Monorepo结构，所有代码在单一仓库中管理，便于版本控制和依赖管理。结构如下：
```
query-server/
├── src/           # 源代码
├── tests/         # 测试代码
├── docs/          # 文档
├── config/        # 配置文件
└── docker/        # Docker相关文件
```

### Service Architecture

**微服务架构**：作为独立的无状态微服务部署，通过RESTful API与其他服务通信。核心组件包括：
- FastAPI Web服务器（异步处理）
- SQLGlot转译引擎（SQL方言转换）
- 连接池管理器（per-datasource）
- 查询执行器（async/await模式）
- 响应格式化器（统一JSON输出）

### Testing Requirements

**完整测试金字塔**：
- 单元测试：覆盖率≥80%，测试所有核心函数和SQL转译逻辑
- 集成测试：测试与真实数据库的交互，验证查询执行正确性
- API测试：端到端测试所有API端点，包括错误场景
- 性能测试：验证QPS、响应时间等性能指标
- 安全测试：SQL注入测试、认证授权测试

### Additional Technical Assumptions and Requests

- **Python框架**：FastAPI 0.104+，利用其异步特性和自动文档生成
- **SQL转译**：SQLGlot 19.0+，支持ClickHouse和Doris方言
- **数据库驱动**：
  - clickhouse-driver 0.2.6+ （原生协议，高性能）
  - PyMySQL 1.1.0+ （Doris兼容MySQL协议）
- **部署方式**：Docker容器 + Docker Compose，支持K8s部署
- **配置管理**：环境变量 + YAML配置文件，支持热重载
- **依赖注入**：使用FastAPI的Depends机制管理依赖
- **异步处理**：全链路异步，使用asyncio和aiodatasource
- **API版本控制**：URL路径版本控制（/api/v1/query）
- **监控集成**：支持Prometheus + Grafana监控栈
- **日志系统**：结构化JSON日志，支持ELK栈集成

## Epic List

基于MVP范围和技术需求，项目划分为以下4个史诗，按照敏捷开发最佳实践进行顺序实施：

1. **Epic 1: 项目基础与核心查询引擎** - 建立项目基础设施、实现核心查询API和SQLGlot集成
2. **Epic 2: 数据源连接与执行** - 实现ClickHouse和Doris数据源连接、查询执行和连接池管理
3. **Epic 3: 高级查询特性** - 实现CTE支持、复杂JOIN、窗口函数等高级SQL特性
4. **Epic 4: 生产就绪特性** - 添加认证、监控、性能优化、文档等生产环境必需功能

## Epic 1: 项目基础与核心查询引擎

**目标**：建立FastAPI项目基础架构，实现核心的查询请求解析和SQL生成功能。这个史诗将交付一个可以接收JSON查询请求并生成对应SQL语句的基础服务，同时建立项目的基本开发和测试流程。

### Story 1.1: 项目初始化与基础设施

As a 开发者,
I want 设置项目基础结构和开发环境,
so that 我们有一个标准化的Python项目框架来开始开发。

#### Acceptance Criteria
1. 创建Python项目结构，包含src、tests、docs、config目录
2. 配置pyproject.toml或setup.py，定义项目依赖和元数据
3. 实现基础的FastAPI应用，包含health check端点返回{"status": "healthy"}
4. 配置pytest测试框架，创建第一个测试验证health端点
5. 设置pre-commit hooks，包括black、isort、flake8代码质量检查
6. 创建.env.example文件，定义所需的环境变量模板
7. 配置日志系统，使用结构化JSON格式输出
8. 创建Dockerfile和docker-compose.yml，支持容器化运行

### Story 1.2: 查询请求模型定义

As a API使用者,
I want 有明确定义的请求和响应模型,
so that 我知道如何构造查询请求和解析响应。

#### Acceptance Criteria
1. 使用Pydantic定义完整的查询请求模型，包含所有顶层字段
2. 实现嵌套的查询对象模型（query、from、select、joins、wheres等）
3. 定义条件操作符枚举（eq、neq、gt、gte、lt、lte、in、notIn、like、isNull、isNotNull）
4. 创建统一的API响应模型，包含data、meta、error字段
5. 实现请求验证，对必填字段和数据类型进行校验
6. 编写模型的单元测试，覆盖各种有效和无效输入场景
7. 为每个模型添加JSON Schema生成支持
8. 创建示例请求和响应的JSON文件用于文档

### Story 1.3: 基础查询构建器实现

As a 开发者,
I want 实现基础的SQL查询构建逻辑,
so that 可以将JSON查询对象转换为SQL语句。

#### Acceptance Criteria
1. 实现SELECT子句生成，支持字段别名和表达式
2. 实现FROM子句生成，支持表别名和数据库指定
3. 实现基础WHERE子句生成，支持所有定义的操作符
4. 实现ORDER BY子句生成，支持多字段和升降序
5. 实现LIMIT和OFFSET子句生成
6. 创建SQL构建器的抽象基类，便于后续扩展不同数据源
7. 编写全面的单元测试，验证各种查询组合的SQL生成
8. 实现SQL参数化，防止SQL注入

### Story 1.4: SQLGlot集成基础

As a 开发者,
I want 集成SQLGlot库进行SQL方言转换,
so that 同一个查询可以在不同数据库上执行。

#### Acceptance Criteria
1. 集成SQLGlot库，配置支持MySQL、ClickHouse方言
2. 实现通用SQL到目标方言的转换接口
3. 创建方言转换的适配器模式，便于扩展新数据源
4. 处理SQLGlot转换异常，提供有意义的错误信息
5. 实现方言特定的语法处理（如ClickHouse的GLOBAL JOIN）
6. 编写转换测试，验证常见SQL模式的正确转换
7. 创建方言兼容性矩阵文档
8. 实现转换性能基准测试

### Story 1.5: 核心Query API端点

As a API使用者,
I want 通过/query端点提交查询请求,
so that 我可以获取SQL语句或查询结果。

#### Acceptance Criteria
1. 实现POST /api/v1/query端点，接受JSON查询请求
2. 支持dryRun模式，返回生成的SQL而不执行
3. 实现请求验证和错误处理中间件
4. 添加请求ID生成和追踪
5. 实现响应格式化，包含执行元数据
6. 添加请求日志记录，包含请求体和响应时间
7. 创建API集成测试，测试各种查询场景
8. 配置CORS支持，允许前端跨域调用

## Epic 2: 数据源连接与执行

**目标**：实现与ClickHouse和Apache Doris的连接管理和查询执行功能。这个史诗将使系统能够真正执行查询并返回结果，包括连接池管理、查询执行、结果处理等核心功能。

### Story 2.1: 数据源配置管理

As a 系统管理员,
I want 配置和管理多个数据源连接,
so that 系统可以连接到不同的数据库实例。

#### Acceptance Criteria
1. 创建数据源配置模型，包含连接字符串、池配置等
2. 实现YAML配置文件加载，支持多数据源定义
3. 支持环境变量覆盖配置，实现敏感信息外部化
4. 实现配置验证，确保必要的连接参数完整
5. 创建数据源注册表，管理所有配置的数据源
6. 实现配置热重载机制（可选）
7. 添加配置加密支持，保护敏感信息
8. 编写配置管理的单元测试

### Story 2.2: ClickHouse连接池实现

As a 系统,
I want 管理ClickHouse数据库连接池,
so that 可以高效地处理并发查询请求。

#### Acceptance Criteria
1. 集成clickhouse-driver，实现异步连接支持
2. 实现连接池管理，支持最小/最大连接数配置
3. 实现连接健康检查和自动重连机制
4. 添加连接获取超时控制
5. 实现连接池监控，跟踪活跃/空闲连接数
6. 处理ClickHouse特定的错误和异常
7. 实现优雅关闭，等待活跃查询完成
8. 创建连接池的压力测试

### Story 2.3: Doris连接池实现

As a 系统,
I want 管理Apache Doris数据库连接池,
so that 可以执行Doris数据源的查询。

#### Acceptance Criteria
1. 集成PyMySQL，利用Doris的MySQL协议兼容性
2. 实现异步MySQL连接池（使用aiomysql）
3. 配置Doris特定的连接参数和选项
4. 实现连接池管理，复用Story 2.2的池管理逻辑
5. 处理Doris特定的SQL语法和函数
6. 实现连接池的健康检查
7. 添加Doris查询的集成测试
8. 验证与Doris的兼容性和性能

### Story 2.4: 查询执行引擎

As a 系统,
I want 执行SQL查询并处理结果,
so that 可以返回查询数据给用户。

#### Acceptance Criteria
1. 实现查询执行器接口，支持不同数据源
2. 实现异步查询执行，避免阻塞
3. 添加查询超时控制，可配置超时时间
4. 实现查询取消机制
5. 处理大结果集，支持流式读取
6. 实现结果集格式化，转换为统一JSON格式
7. 添加查询执行的性能指标收集
8. 实现查询重试机制（可配置）

### Story 2.5: 错误处理与熔断机制

As a 系统,
I want 优雅地处理错误并实现熔断保护,
so that 系统在部分故障时仍能提供服务。

#### Acceptance Criteria
1. 实现统一的异常处理体系
2. 创建自定义异常类，区分不同错误类型
3. 实现熔断器模式，监控失败率
4. 配置熔断阈值和恢复时间
5. 实现降级策略，返回缓存或默认值
6. 添加详细的错误日志和追踪
7. 创建错误恢复的集成测试
8. 实现错误统计和告警接口

## Epic 3: 高级查询特性

**目标**：实现复杂的SQL查询特性，包括JOIN、GROUP BY、HAVING、CTE等高级功能。这个史诗将使系统能够处理企业级的复杂分析查询，满足数据分析师的高级需求。

### Story 3.1: 复杂JOIN实现

As a 数据分析师,
I want 使用各种类型的JOIN连接多个表,
so that 我可以进行复杂的关联分析。

#### Acceptance Criteria
1. 实现INNER JOIN的查询构建和执行
2. 实现LEFT/RIGHT/FULL OUTER JOIN支持
3. 支持多表JOIN（3个或更多表）
4. 实现JOIN条件的复杂表达式支持
5. 处理ClickHouse的GLOBAL JOIN转换
6. 优化JOIN顺序（可选）
7. 添加JOIN查询的性能测试
8. 创建JOIN使用示例和最佳实践文档

### Story 3.2: 聚合与分组功能

As a 数据分析师,
I want 使用GROUP BY和聚合函数,
so that 我可以进行数据汇总分析。

#### Acceptance Criteria
1. 实现GROUP BY子句生成，支持多字段分组
2. 支持所有标准聚合函数（SUM、COUNT、AVG、MIN、MAX）
3. 实现HAVING子句，支持聚合后过滤
4. 支持聚合函数嵌套和表达式
5. 实现DISTINCT聚合支持
6. 处理NULL值在聚合中的行为
7. 添加聚合查询的单元测试
8. 优化大数据量聚合的性能

### Story 3.3: 嵌套WHERE条件

As a 开发者,
I want 构建复杂的嵌套过滤条件,
so that 可以表达任意复杂的查询逻辑。

#### Acceptance Criteria
1. 实现嵌套条件组的递归解析
2. 支持任意深度的AND/OR组合
3. 实现条件组的注释功能
4. 优化生成的WHERE子句，去除冗余括号
5. 支持子查询作为条件值
6. 实现条件组的验证逻辑
7. 添加复杂条件的测试用例
8. 创建条件构建的辅助工具类

### Story 3.4: CTE（公共表表达式）支持

As a 数据分析师,
I want 使用CTE简化复杂查询,
so that 我的查询更易读和维护。

#### Acceptance Criteria
1. 实现CTE定义的解析和验证
2. 支持多个CTE的定义和相互引用
3. 实现递归CTE支持（如果数据源支持）
4. 处理CTE的作用域和命名冲突
5. 优化CTE的执行计划
6. 验证不同数据源的CTE兼容性
7. 添加CTE的综合测试
8. 创建CTE使用指南和示例

### Story 3.5: 窗口函数实现

As a 数据分析师,
I want 使用窗口函数进行高级分析,
so that 可以计算排名、移动平均等复杂指标。

#### Acceptance Criteria
1. 实现基础窗口函数支持（ROW_NUMBER、RANK、DENSE_RANK）
2. 支持分析窗口函数（LAG、LEAD、FIRST_VALUE、LAST_VALUE）
3. 实现PARTITION BY和ORDER BY在窗口中的使用
4. 支持窗口框架定义（ROWS、RANGE）
5. 处理不同数据源的窗口函数差异
6. 优化窗口函数的性能
7. 添加窗口函数的测试套件
8. 创建窗口函数的最佳实践文档

## Epic 4: 生产就绪特性

**目标**：添加生产环境所需的所有支持特性，包括安全认证、性能监控、文档生成等。这个史诗将使系统达到生产就绪状态，可以安全、可靠地部署到生产环境。

### Story 4.1: API认证与授权

As a 系统管理员,
I want 实现API密钥认证机制,
so that 只有授权用户可以访问查询接口。

#### Acceptance Criteria
1. 实现API密钥生成和管理接口
2. 添加请求认证中间件，验证API密钥
3. 支持密钥通过Header（X-API-Key）传递
4. 实现密钥的过期和轮换机制
5. 添加访问日志，记录所有API调用
6. 实现速率限制，防止滥用
7. 创建认证的集成测试
8. 编写API密钥使用文档

### Story 4.2: 性能监控与指标

As a 运维工程师,
I want 监控系统性能指标,
so that 可以了解系统运行状态和性能瓶颈。

#### Acceptance Criteria
1. 集成Prometheus客户端库
2. 实现/metrics端点，导出Prometheus格式指标
3. 添加核心业务指标（QPS、延迟、错误率）
4. 监控连接池状态（活跃/空闲连接）
5. 跟踪查询执行时间分布
6. 实现自定义指标注册
7. 创建Grafana仪表板配置
8. 添加性能基准测试脚本

### Story 4.3: 查询缓存实现

As a 系统,
I want 缓存查询结果,
so that 可以提高重复查询的响应速度。

#### Acceptance Criteria
1. 实现内存缓存，支持LRU淘汰策略
2. 添加缓存键生成逻辑，基于查询指纹
3. 支持TTL配置，自动过期清理
4. 实现force_refresh选项，强制刷新缓存
5. 添加缓存命中率监控
6. 支持缓存预热机制（可选）
7. 实现缓存的单元测试
8. 评估Redis集成可行性（为Phase 2准备）

### Story 4.4: OpenAPI文档生成

As a API使用者,
I want 有完整的API文档和测试界面,
so that 我可以快速学习和测试API。

#### Acceptance Criteria
1. 配置FastAPI的OpenAPI文档生成
2. 添加所有端点的详细描述和示例
3. 配置Swagger UI，提供交互式测试
4. 添加ReDoc作为备选文档界面
5. 创建请求/响应示例集合
6. 生成多语言的客户端SDK模板
7. 添加API变更日志
8. 创建快速入门指南

### Story 4.5: Docker化与部署准备

As a 运维工程师,
I want 使用Docker容器部署服务,
so that 可以简化部署和保证环境一致性。

#### Acceptance Criteria
1. 优化Dockerfile，使用多阶段构建
2. 创建docker-compose配置，包含所有依赖服务
3. 添加健康检查配置
4. 实现优雅关闭处理
5. 创建Kubernetes部署配置（Deployment、Service、ConfigMap）
6. 添加Helm Chart（可选）
7. 编写部署文档和运维手册
8. 创建CI/CD流水线配置（GitHub Actions）

### Story 4.6: 集成测试与文档完善

As a 开发团队,
I want 有完整的测试覆盖和文档,
so that 系统质量有保障且易于维护。

#### Acceptance Criteria
1. 实现端到端集成测试套件
2. 添加性能测试，验证KPI达标
3. 创建安全测试，包括SQL注入测试
4. 编写开发者指南和API最佳实践
5. 创建故障排查指南
6. 添加架构决策记录（ADR）
7. 完成所有代码注释和docstring
8. 达到80%以上的测试覆盖率

## Next Steps

### UX Expert Prompt

本PRD不包含UI组件，因为Universal Query API是纯后端服务。如需创建管理界面或查询构建器UI，请在Phase 2中与UX Expert合作设计。

### Architect Prompt

请基于此PRD创建详细的技术架构文档，重点关注：
1. 微服务架构设计和API网关集成
2. SQLGlot集成的详细实现方案
3. 连接池管理和并发控制策略
4. 性能优化和缓存架构
5. 安全架构和认证流程
6. 部署架构和容器编排
7. 监控和日志架构
8. 数据流和序列图

### Development Team Handoff

此PRD为Universal Query API v2.0的MVP实现提供了完整的需求定义。开发团队应该：
1. 与架构师review技术架构文档
2. 按Epic顺序进行开发，每个Epic为一个迭代
3. 每个Story开始前进行技术设计评审
4. 保持与产品经理的持续沟通
5. 及时更新文档和测试用例

---

*本PRD由BMAD™产品管理框架生成，基于Universal Query API项目简报v2.0*