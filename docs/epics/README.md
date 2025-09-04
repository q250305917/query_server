# Universal Query API - 开发史诗分片

本目录包含Universal Query API v2.0项目的完整开发史诗分片，从[PRD文档](../prd.md)中拆分而来，便于不同开发团队并行工作。

## 🎯 项目概览

**项目代号**：Universal Query API Service v2.0  
**项目类型**：企业级数据查询中间件  
**技术栈**：Python + FastAPI + SQLGlot + ClickHouse/Doris  

### 核心价值
- 统一多数据源查询接口，消除SQL方言差异
- 结构化JSON查询定义，杜绝SQL注入风险  
- 新数据源接入时间从3周缩短至2天（85%提升）
- 支持高级SQL特性，满足企业级数据分析需求

## 📋 史诗列表

### [Epic 1: 项目基础与核心查询引擎](./epic-1-project-foundation.md)
**目标**：建立FastAPI项目基础架构，实现核心查询请求解析和SQL生成功能

- **工作量**：15-20天
- **截止日期**：2025年2月15日
- **依赖**：无
- **状态**：🟡 待开始

#### 核心交付物
- FastAPI应用框架和健康检查端点
- Pydantic数据模型定义（请求/响应）
- 基础SQL查询构建器
- SQLGlot集成和方言转换
- 核心Query API端点（支持dryRun模式）

#### 团队要求
- 1-2名Python后端工程师
- 熟悉FastAPI、Pydantic、pytest

---

### [Epic 2: 数据源连接与执行](./epic-2-datasource-connection.md)
**目标**：实现与ClickHouse和Apache Doris的连接管理和查询执行功能

- **工作量**：19-24天
- **截止日期**：2025年3月10日
- **依赖**：Epic 1完成
- **状态**：🔴 等待Epic 1

#### 核心交付物
- 多数据源配置管理系统
- ClickHouse和Doris连接池实现
- 异步查询执行引擎
- 错误处理和熔断机制
- 结果集处理和格式化

#### 团队要求
- 1-2名有数据库连接池经验的工程师
- 熟悉异步编程（asyncio）
- 了解ClickHouse和Doris数据库

---

### [Epic 3: 高级查询特性](./epic-3-advanced-features.md)
**目标**：实现复杂SQL查询特性，包括JOIN、GROUP BY、HAVING、CTE等高级功能

- **工作量**：20-25天
- **截止日期**：2025年4月5日
- **依赖**：Epic 1和Epic 2完成
- **状态**：🔴 等待前置史诗

#### 核心交付物
- 复杂JOIN操作（INNER、LEFT、RIGHT、FULL）
- 聚合函数和GROUP BY分组功能
- CTE（公共表表达式）支持
- 窗口函数实现
- 复杂嵌套WHERE条件构建

#### 团队要求
- 1-2名精通SQL的高级工程师
- 深度理解高级SQL特性
- 有查询优化经验

---

### [Epic 4: 生产就绪特性](./epic-4-production-ready.md)
**目标**：添加生产环境所需的所有支持特性，使系统达到生产就绪状态

- **工作量**：23-29天
- **截止日期**：2025年5月10日
- **依赖**：Epic 1、2、3完成
- **状态**：🔴 等待前置史诗

#### 核心交付物
- API认证与授权机制
- 性能监控与指标收集（Prometheus）
- 查询结果缓存系统
- 完整OpenAPI文档生成
- Docker容器化和K8s部署配置
- 端到端测试和文档完善

#### 团队要求
- 1名DevOps工程师
- 1名有生产系统经验的后端工程师
- 熟悉Docker、Kubernetes、Prometheus

## 📊 项目时间线

```
2025年1月23日 - 项目启动
├── 2025年2月15日 - Epic 1完成
├── 2025年3月10日 - Epic 2完成
├── 2025年4月5日  - Epic 3完成
└── 2025年5月10日  - Epic 4完成 (MVP发布)
```

## 🎯 成功指标

### 业务目标
- ✅ 数据源接入时间：从3周 → 2天（85%提升）
- ✅ 查询性能：复杂查询响应时间改善30-50%
- ✅ 代码复用：减少70%的重复代码
- ✅ 开发效率：30分钟内掌握全部API

### 技术KPI
- ✅ **API响应时间**：P95 < 5秒，P50 < 2秒
- ✅ **查询吞吐量**：≥ 100 QPS
- ✅ **服务可用性**：99.5% SLA
- ✅ **内存占用**：< 512MB
- ✅ **测试覆盖率**：≥ 80%

## 🛠️ 技术架构概览

### 核心技术栈
- **应用框架**：FastAPI 0.104+ (异步Web框架)
- **SQL转译**：SQLGlot 19.0+ (方言转换)
- **数据库驱动**：
  - clickhouse-driver 0.2.6+ (ClickHouse原生协议)
  - PyMySQL 1.1.0+ (Doris MySQL协议兼容)
- **容器化**：Docker + Docker Compose + Kubernetes
- **监控**：Prometheus + Grafana

### 系统架构
```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Laravel App   │    │  Query API       │    │   Data Sources  │
│   (Frontend)    ├───►│  (FastAPI)       ├───►│                 │
│                 │    │                  │    │  ┌─────────────┐│
└─────────────────┘    │  ┌─────────────┐ │    │  │ ClickHouse  ││
                       │  │SQLGlot      │ │    │  └─────────────┘│
                       │  │Translator   │ │    │  ┌─────────────┐│
                       │  └─────────────┘ │    │  │Apache Doris ││
                       │  ┌─────────────┐ │    │  └─────────────┘│
                       │  │Connection   │ │    │                 │
                       │  │Pool Manager │ │    └─────────────────┘
                       │  └─────────────┘ │
                       └──────────────────┘
```

## 📚 文档索引

### 产品文档
- [项目简报](../brief.md) - 项目背景和目标
- [PRD文档](../prd.md) - 完整产品需求文档
- [系统架构](../architecture.md) - 详细技术架构设计

### 开发文档
- [Epic 1: 项目基础](./epic-1-project-foundation.md)
- [Epic 2: 数据源连接](./epic-2-datasource-connection.md)
- [Epic 3: 高级特性](./epic-3-advanced-features.md)
- [Epic 4: 生产就绪](./epic-4-production-ready.md)

### API文档
- OpenAPI文档：`/docs` (Swagger UI)
- ReDoc文档：`/redoc`
- API规范：将在Epic 4中完善

## 🚀 快速开始

### 开发环境要求
- Python 3.9+
- Docker & Docker Compose
- ClickHouse测试实例
- Apache Doris测试实例

### 开发流程
1. **Epic 1**：搭建基础框架，实现核心查询API
2. **Epic 2**：集成数据源，实现查询执行
3. **Epic 3**：添加高级SQL特性支持
4. **Epic 4**：完善生产环境特性

### 质量标准
- 代码覆盖率：≥ 80%
- 代码风格：Black + isort + flake8
- 提交规范：Conventional Commits
- 文档：完整的docstring和API文档

## 🤝 团队协作

### 分工建议
- **Epic 1 & 4**：资深Python工程师 (架构搭建和生产特性)
- **Epic 2**：有数据库经验的工程师 (连接池和查询执行)
- **Epic 3**：SQL专家工程师 (高级特性实现)
- **DevOps**：配合Epic 4进行部署和监控配置

### 沟通机制
- 每周史诗进度同步
- 跨史诗依赖协调
- 技术难点集中讨论
- 代码评审和知识共享

## ❗ 重要提醒

### 关键假设
- SQLGlot能覆盖95%+的查询转译需求
- 目标数据源支持所需的高级SQL功能
- 团队对Python异步编程有基础了解
- 网络延迟 < 10ms（同区域部署）

### 风险控制
- 每个史诗都有完整的单元测试和集成测试
- 关键功能都有回滚和降级方案
- 定期进行技术风险评估和缓解
- 保持与业务团队的密切沟通

---

**项目负责人**：待分配  
**创建时间**：2025年1月23日  
**最后更新**：2025年1月23日  

> 💡 **使用建议**：建议各史诗团队先详细阅读对应的史诗文档，理解验收标准和技术要求，然后制定详细的开发计划和时间安排。