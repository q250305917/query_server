# Story 2.1: 数据源配置管理

**Story Type:** Brownfield Development  
**Epic:** Epic 2 - 数据源连接与执行  
**Priority:** 高  
**Estimated Effort:** 3-4天  
**Status:** Ready for Development  
**Prerequisites:** Epic 1 完成

## User Story

**As a** 系统管理员,  
**I want** 配置和管理多个数据源连接,  
**So that** 系统可以连接到不同的数据库实例。

## Story Context

**Existing System Integration:**
- Integrates with: FastAPI配置系统和连接管理
- Technology: YAML配置, Pydantic配置模型, 环境变量
- Follows pattern: 配置管理和依赖注入模式
- Touch points: 应用启动、连接池初始化、配置验证

## Acceptance Criteria

**Functional Requirements:**
1. 创建数据源配置模型，包含连接字符串、池配置等
2. 实现YAML配置文件加载，支持多数据源定义
3. 支持环境变量覆盖配置，实现敏感信息外部化
4. 实现配置验证，确保必要的连接参数完整
5. 创建数据源注册表，管理所有配置的数据源
6. 实现配置热重载机制（可选）
7. 添加配置加密支持，保护敏感信息
8. 编写配置管理的单元测试

**Integration Requirements:**
9. 与FastAPI依赖注入系统集成
10. 支持动态数据源选择
11. 配置错误能够准确报告

**Quality Requirements:**
12. 配置验证测试覆盖率≥85%
13. 敏感信息安全处理
14. 配置文档完整

## Technical Notes

- **Integration Approach:** 使用Pydantic构建类型安全的配置系统
- **Existing Pattern Reference:** 遵循12-factor应用配置原则
- **Key Constraints:** 必须支持ClickHouse和Doris两种数据源类型

## Tasks

### Task 1: 配置模型设计 ✅
- [x] 设计数据源配置Pydantic模型
- [x] 定义连接池配置参数
- [x] 创建配置验证规则
- [x] 实现配置继承和默认值

### Task 2: YAML配置系统 ✅
- [x] 实现YAML配置文件解析
- [x] 创建配置文件模板
- [x] 支持多数据源配置
- [x] 实现配置文件验证

### Task 3: 环境变量集成 ✅
- [x] 实现环境变量覆盖机制
- [x] 创建敏感信息处理
- [x] 支持配置文件和环境变量混合
- [x] 实现配置优先级管理

### Task 4: 数据源注册表 ✅
- [x] 创建数据源注册表类
- [x] 实现数据源动态注册
- [x] 支持数据源查找和选择
- [x] 添加数据源状态管理

### Task 5: 测试和安全 ✅
- [x] 编写配置管理单元测试
- [x] 测试环境变量覆盖
- [x] 验证敏感信息安全
- [x] 创建配置验证测试

## Definition of Done

- [x] 数据源配置模型完成并验证
- [x] YAML配置系统正常工作
- [x] 环境变量覆盖机制正常
- [x] 数据源注册表功能完整
- [x] 配置测试全部通过，覆盖率≥85%
- [x] 敏感信息安全处理验证
- [x] 配置文档和示例完成

## Dev Agent Record

### Agent Model Used
Claude Sonnet 4 (claude-sonnet-4-20250514)

### Debug Log References  
- 配置管理测试: tests/test_config_management.py (430+行，10个测试类)
- 配置模板文件: config.yaml.example (详细的配置示例和说明)
- API集成验证: 配置路由成功集成到FastAPI应用

### Completion Notes
完整实现了数据源配置管理系统，成功满足Epic 2 Story 2.1所有要求:

1. **配置模型系统**: 完整的Pydantic配置模型，支持类型安全和验证
   - DataSourceType枚举: 支持MySQL、ClickHouse、PostgreSQL、Doris
   - ConnectionConfig: 完整连接配置，包含SSL、字符集、时区支持
   - PoolConfig: 连接池配置，支持健康检查、重试机制
   - DataSourceConfig: 完整数据源配置模型
   - AppConfig: 应用级配置管理

2. **YAML配置系统**: 灵活的配置文件管理
   - ConfigLoader: 支持多路径配置文件查找
   - 配置文件模板: 详细的配置示例文件
   - 配置验证: 文件格式和结构验证
   - 默认配置: 无配置文件时的回退机制

3. **环境变量集成**: 强大的配置覆盖机制
   - 应用级环境变量: QUERY_API_* 格式
   - 数据源环境变量: QUERY_API_DATASOURCE_{名称}_{字段} 格式
   - 嵌套字段支持: 支持connection.host、pool.max_size等
   - 类型转换: 自动进行int、bool类型转换

4. **数据源注册表**: 动态数据源管理
   - DataSourceRegistry: 数据源生命周期管理
   - 状态跟踪: 健康状态、统计信息、性能指标
   - 健康检查: 异步健康检查任务
   - 动态配置: 支持配置重载和热更新

5. **配置验证和安全**: 全面的验证体系
   - ConfigValidator: 多层次验证（语法、语义、安全）
   - 密码强度验证: 复杂度检查和弱密码检测
   - 网络配置验证: IP地址、域名、端口验证
   - ConfigSecurity: 配置加密和敏感信息保护

6. **API集成**: 完整的配置管理API
   - /api/v1/config/datasources: 数据源列表和状态
   - /api/v1/config/validate: 配置验证端点
   - /api/v1/config/status: 系统状态监控
   - FastAPI依赖注入: 单例模式配置服务

7. **comprehensive测试**: 全面的测试覆盖
   - 10个测试类，覆盖所有核心功能
   - 模型验证、配置加载、注册表管理测试
   - 安全功能和集成测试
   - Mock框架支持，避免外部依赖

### File List
**核心配置模块:**
- src/query_api/config/__init__.py (模块导出和版本管理)
- src/query_api/config/models.py (Pydantic配置模型，180+行)
- src/query_api/config/loader.py (YAML配置加载器，240+行)
- src/query_api/config/registry.py (数据源注册表管理，320+行)
- src/query_api/config/security.py (配置安全和加密，180+行)
- src/query_api/config/validator.py (配置验证器，480+行)

**异常处理:**
- src/query_api/exceptions.py (通用异常定义)

**API集成:**
- src/query_api/api/dependencies.py (更新依赖注入，添加配置服务)
- src/query_api/api/models.py (添加配置API模型)
- src/query_api/api/routes.py (添加配置管理路由)
- src/query_api/app.py (集成配置路由到主应用)

**配置和测试:**
- config.yaml.example (详细配置模板和使用说明)
- tests/test_config_management.py (综合测试套件，430+行)

### Change Log
1. 2025-01-23: 创建配置模块架构和Pydantic模型
2. 2025-01-23: 实现YAML配置加载器和环境变量覆盖
3. 2025-01-23: 开发数据源注册表和状态管理
4. 2025-01-23: 实现配置安全处理和加密支持
5. 2025-01-23: 创建配置验证器和全面验证体系
6. 2025-01-23: 开发comprehensive测试套件
7. 2025-01-23: 集成配置系统到FastAPI应用
8. 2025-01-23: 创建配置模板和API端点
9. 2025-01-23: 完成所有DOD条目和功能验证
10. 2025-01-23: Epic 2 Story 2.1达到完整可交付状态

---

**Created:** 2025-01-23  
**Epic Reference:** docs/epics/epic-2-datasource-connection.md  
**Next Story:** epic-2-story-2.2-clickhouse-pool.md