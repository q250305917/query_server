# Universal Query API 项目结构说明

## 项目概览

Universal Query API v2.0 是一个企业级数据查询中间件系统，采用现代Python技术栈构建，提供统一的多数据源查询接口。

## 目录结构

```
universal-query-api/
├── .bmad-core/                 # BMad框架核心文件
│   ├── agents/                 # AI代理配置
│   ├── tasks/                  # 任务模板
│   └── core-config.yaml       # 项目配置
├── src/                        # 源代码目录
│   └── query_api/             # 主应用包
│       ├── __init__.py        # 包初始化
│       ├── main.py            # FastAPI应用入口（待创建）
│       ├── models/            # 数据模型（待创建）
│       ├── api/               # API路由（待创建）
│       ├── core/              # 核心逻辑（待创建）
│       ├── database/          # 数据库连接（待创建）
│       └── utils/             # 工具函数（待创建）
├── tests/                     # 测试代码目录
│   ├── __init__.py           # 测试包初始化
│   ├── unit/                 # 单元测试（待创建）
│   ├── integration/          # 集成测试（待创建）
│   └── conftest.py           # pytest配置（待创建）
├── config/                   # 配置文件目录
│   ├── __init__.py          # 配置包初始化
│   ├── settings.py          # 应用设置（待创建）
│   └── datasources.yaml    # 数据源配置模板（待创建）
├── docs/                    # 项目文档
│   ├── epics/              # 史诗文档
│   │   ├── README.md       # 史诗索引
│   │   ├── epic-1-project-foundation.md
│   │   ├── epic-2-datasource-connection.md
│   │   ├── epic-3-advanced-features.md
│   │   ├── epic-4-production-ready.md
│   │   └── epic-1-development-setup-guide.md
│   ├── stories/            # 开发故事
│   │   ├── README.md       # 故事索引
│   │   └── epic-*-story-*.md
│   ├── architecture.md     # 系统架构文档
│   ├── brief.md           # 项目简报
│   ├── prd.md             # 产品需求文档
│   └── project-structure.md # 本文档
├── docker/                 # Docker配置（待创建）
│   ├── Dockerfile         # 容器构建文件
│   └── docker-compose.yml # 容器编排配置
├── scripts/               # 脚本工具（待创建）
│   ├── dev.sh            # 开发脚本
│   └── test.sh           # 测试脚本
├── .env.example           # 环境变量模板
├── .gitignore             # Git忽略规则
├── .pre-commit-config.yaml # 代码质量检查
├── pyproject.toml         # 项目配置和依赖
├── pytest.ini            # pytest配置
└── README.md              # 项目说明（待创建）
```

## 核心目录说明

### `/src/query_api/` - 主应用代码

这是项目的核心代码目录，按照功能模块组织：

- **`main.py`**: FastAPI应用的入口点，配置路由、中间件等
- **`models/`**: Pydantic数据模型，定义API请求/响应结构
- **`api/`**: API路由处理器，按功能分组（如query、health等）
- **`core/`**: 核心业务逻辑
  - `query_builder.py`: SQL查询构建器
  - `sql_translator.py`: SQLGlot方言转换器
  - `executor.py`: 查询执行引擎
- **`database/`**: 数据库连接和管理
  - `connection_pool.py`: 连接池管理
  - `clickhouse.py`: ClickHouse连接器
  - `doris.py`: Apache Doris连接器
- **`utils/`**: 通用工具函数
  - `config.py`: 配置加载器
  - `logging.py`: 日志配置
  - `exceptions.py`: 自定义异常

### `/tests/` - 测试代码

测试代码按照测试类型组织：

- **`unit/`**: 单元测试，测试独立的函数和类
- **`integration/`**: 集成测试，测试组件间的交互
- **`conftest.py`**: pytest夹具和配置

### `/config/` - 配置文件

应用配置相关文件：

- **`settings.py`**: 应用设置类，使用Pydantic BaseSettings
- **`datasources.yaml`**: 数据源配置模板

### `/docs/` - 项目文档

完整的项目文档系统：

- **`epics/`**: 按史诗组织的开发计划
- **`stories/`**: 详细的开发故事
- 架构设计、需求文档等

## 开发阶段文件创建计划

### Epic 1: 项目基础与核心查询引擎
- `src/query_api/main.py`
- `src/query_api/models/query.py`
- `src/query_api/models/response.py`
- `src/query_api/core/query_builder.py`
- `src/query_api/core/sql_translator.py`
- `src/query_api/api/query.py`

### Epic 2: 数据源连接与执行
- `config/settings.py`
- `src/query_api/database/connection_pool.py`
- `src/query_api/database/clickhouse.py`
- `src/query_api/database/doris.py`
- `src/query_api/core/executor.py`
- `config/datasources.yaml`

### Epic 3: 高级查询特性
- 扩展`core/query_builder.py`支持JOIN、聚合等
- 添加CTE和窗口函数支持
- 增强SQL转换器功能

### Epic 4: 生产就绪特性
- `src/query_api/middleware/auth.py`
- `src/query_api/utils/monitoring.py`
- `src/query_api/utils/caching.py`
- `docker/Dockerfile`
- `docker/docker-compose.yml`

## 命名约定

### 文件命名
- 使用小写字母和下划线：`query_builder.py`
- 测试文件以`test_`开头：`test_query_builder.py`

### 类命名
- 使用PascalCase：`QueryBuilder`, `SQLTranslator`

### 函数命名
- 使用snake_case：`build_select_clause`, `execute_query`

### 常量命名
- 使用大写字母和下划线：`DEFAULT_TIMEOUT`, `MAX_POOL_SIZE`

## 导入规范

### 导入顺序
1. 标准库导入
2. 第三方库导入
3. 本地应用导入

### 示例
```python
# 标准库
import asyncio
from typing import List, Optional

# 第三方库
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# 本地导入
from query_api.models.query import QueryRequest
from query_api.core.query_builder import QueryBuilder
```

## 配置管理

### 环境变量
使用`.env`文件和Pydantic BaseSettings管理配置：

```python
from pydantic import BaseSettings

class Settings(BaseSettings):
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    debug: bool = False
    
    class Config:
        env_file = ".env"
```

### 数据源配置
使用YAML文件配置数据源，支持环境变量覆盖。

## 测试策略

### 测试类型
1. **单元测试**: 测试单个函数/类的功能
2. **集成测试**: 测试组件间的交互
3. **API测试**: 测试HTTP接口
4. **性能测试**: 验证查询性能

### 测试覆盖率
目标覆盖率：≥80%

## 部署结构

### 开发环境
```
development/
├── docker-compose.dev.yml
├── .env.dev
└── data/  # 本地数据文件
```

### 生产环境
```
production/
├── docker-compose.prod.yml
├── .env.prod
├── nginx/          # 反向代理配置
└── monitoring/     # 监控配置
```

## 版本控制

### 分支策略
- `main`: 主分支，稳定版本
- `develop`: 开发分支
- `feature/*`: 功能分支
- `hotfix/*`: 紧急修复分支

### 提交规范
使用Conventional Commits：
- `feat:` 新功能
- `fix:` 错误修复
- `docs:` 文档更新
- `test:` 测试相关
- `refactor:` 代码重构

---

**文档版本**: v1.0  
**最后更新**: 2025-01-23  
**维护者**: Universal Query API Team