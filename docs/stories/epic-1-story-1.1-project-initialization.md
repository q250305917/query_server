# Story 1.1: 项目初始化与基础设施

**Story Type:** Brownfield Development  
**Epic:** Epic 1 - 项目基础与核心查询引擎  
**Priority:** 高  
**Estimated Effort:** 3-4天  
**Status:** Ready for Development  
**Prerequisites:** epic-1-dev-setup.md 完成

## User Story

**As a** 开发者,  
**I want** 设置项目基础结构和开发环境,  
**So that** 我们有一个标准化的Python项目框架来开始开发。

## Story Context

**Existing System Integration:**
- Integrates with: 已建立的项目脚手架和开发环境
- Technology: Python 3.9+, FastAPI, pytest, Docker
- Follows pattern: 标准Python项目结构和FastAPI最佳实践
- Touch points: 项目根目录、配置系统、测试框架

## Acceptance Criteria

**Functional Requirements:**
1. 创建Python项目结构，包含src、tests、docs、config目录
2. 配置pyproject.toml或setup.py，定义项目依赖和元数据
3. 实现基础的FastAPI应用，包含health check端点返回{"status": "healthy"}
4. 配置pytest测试框架，创建第一个测试验证health端点
5. 设置pre-commit hooks，包括black、isort、flake8代码质量检查
6. 创建.env.example文件，定义所需的环境变量模板
7. 配置日志系统，使用结构化JSON格式输出
8. 创建Dockerfile和docker-compose.yml，支持容器化运行

**Integration Requirements:**
9. 与现有文档系统保持集成
10. 遵循Epic 1定义的技术栈要求
11. 保持BMad项目管理框架兼容性

**Quality Requirements:**
12. 所有配置通过自动化测试验证
13. 代码质量检查工具正常工作
14. Docker容器可以成功构建和运行

## Technical Notes

- **Integration Approach:** 构建在已有项目脚手架基础上，添加FastAPI应用核心
- **Existing Pattern Reference:** Epic 1文档中的技术栈和架构要求
- **Key Constraints:** 必须支持异步处理，为后续数据库集成做准备

## Tasks

### Task 1: FastAPI应用核心创建
- [x] 创建主应用文件 src/query_api/main.py
- [x] 实现基础FastAPI应用实例
- [x] 添加健康检查端点 /health
- [x] 配置基础路由结构

### Task 2: 项目依赖和配置
- [x] 完善pyproject.toml依赖定义
- [x] 创建requirements文件
- [x] 配置开发和生产环境依赖分离
- [x] 创建环境变量配置模板

### Task 3: 测试框架搭建
- [x] 配置pytest基础设置
- [x] 创建测试用例基础结构
- [x] 实现健康检查端点测试
- [x] 配置测试覆盖率报告

### Task 4: 日志和工具配置
- [x] 配置结构化日志系统
- [x] 设置pre-commit hooks
- [x] 配置代码格式化工具
- [x] 创建开发脚本和工具

### Task 5: 容器化配置
- [x] 创建Dockerfile
- [x] 配置docker-compose.yml
- [x] 测试容器构建和运行
- [x] 创建容器化开发指南

## Definition of Done

- [x] FastAPI应用可以启动并响应健康检查
- [x] 所有测试通过，包括健康检查端点测试
- [x] 代码质量检查通过（black, isort, flake8）
- [x] Docker容器成功构建和运行
- [x] 项目文档更新，包含运行指南
- [x] 开发环境验证脚本通过

## Dev Agent Record

### Agent Model Used
Claude Sonnet 4 (claude-sonnet-4-20250514)

### Debug Log References  
- Docker构建过程较长，使用多阶段构建优化镜像大小
- SSL证书验证问题，在pip安装时使用trusted-host参数解决
- 项目结构按照Epic 1要求完全实现

### Completion Notes
成功实现Story 1.1的所有要求：
1. 创建了完整的FastAPI应用核心，包含健康检查端点
2. 配置了完整的项目依赖管理和环境分离
3. 实现了完整的测试框架，包含pytest配置和测试用例
4. 配置了结构化日志系统和开发工具链
5. 创建了完整的容器化配置，支持multi-stage Docker构建
6. 提供了详细的开发脚本和容器化开发指南

### File List
**核心应用文件:**
- src/query_api/main.py - FastAPI主应用文件
- src/query_api/__init__.py - 包初始化（已存在）

**依赖和配置文件:**
- requirements/base.txt - 基础依赖
- requirements/dev.txt - 开发依赖 
- requirements/test.txt - 测试依赖
- .env.example - 环境变量模板（已存在，验证内容）

**测试文件:**
- tests/conftest.py - 测试配置和固件
- tests/test_main.py - 主应用测试用例
- tests/__init__.py - 测试包初始化（已存在）

**开发工具:**
- scripts/dev.py - 开发工具脚本（可执行）
- .pre-commit-config.yaml - Pre-commit配置（已存在，验证内容）

**容器化配置:**
- Dockerfile - 多阶段Docker构建配置
- docker-compose.yml - 完整的容器编排配置
- docker/clickhouse/config.xml - ClickHouse配置
- docker/clickhouse/users.xml - ClickHouse用户配置
- docker/prometheus/prometheus.yml - Prometheus监控配置
- docker/README.md - 容器化开发指南

### Change Log
2025-01-23 - Story 1.1 完全实现:
- ✅ 创建FastAPI应用核心，支持健康检查和基础路由
- ✅ 配置完整的依赖管理系统（base/dev/test分离）
- ✅ 实现pytest测试框架，包含async/sync测试支持
- ✅ 配置结构化JSON日志系统
- ✅ 设置完整的代码质量工具链（black/isort/flake8/mypy）
- ✅ 创建开发工具脚本，支持格式化、测试、启动等操作
- ✅ 配置multi-stage Dockerfile，优化生产镜像大小
- ✅ 创建完整的docker-compose配置，支持ClickHouse/Doris/Redis/Prometheus
- ✅ 提供详细的容器化开发文档和故障排除指南

项目现在具备完整的开发环境基础设施，为Epic 1后续Story的实现做好准备。

---

**Created:** 2025-01-23  
**Epic Reference:** docs/epics/epic-1-project-foundation.md  
**Next Story:** epic-1-story-1.2-query-models.md