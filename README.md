# Universal Query API v2.0

[![Python](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Code Style](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

> 🚀 **企业级数据查询中间件系统** - 通过结构化JSON查询定义实现安全、灵活、强大的多数据源查询能力

## ✨ 核心特性

- 🔄 **统一查询接口** - 一次编写，处处查询，消除SQL方言差异
- 🛡️ **安全优先** - 结构化JSON查询，从根本上杜绝SQL注入风险
- ⚡ **高性能** - 异步处理、连接池管理、智能缓存
- 🔧 **易于扩展** - 新数据源接入时间从3周缩短至2天
- 📊 **企业级** - 支持CTE、复杂JOIN、窗口函数等高级SQL特性

## 🎯 支持的数据源

- ✅ **ClickHouse** - 高性能列式数据库
- ✅ **Apache Doris** - 现代化MPP数据库
- 🔄 **更多数据源** - MySQL、PostgreSQL等（规划中）

## 🚀 快速开始

### 环境要求

- Python 3.9+
- Docker & Docker Compose
- 4GB+ 可用内存

### 安装和运行

```bash
# 克隆项目
git clone <repository-url>
cd universal-query-api

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或者 venv\Scripts\activate  # Windows

# 安装依赖
pip install -e ".[dev]"

# 配置环境变量
cp .env.example .env
# 编辑 .env 文件配置你的数据库连接

# 安装pre-commit hooks
pre-commit install

# 运行开发服务器（开发完成后可用）
# uvicorn query_api.main:app --reload
```

## 📋 开发状态

### 当前状态：开发环境搭建完成 ✅

项目目前处于Epic 1开发阶段，已完成：
- ✅ 项目基础结构搭建
- ✅ 开发工具链配置
- ✅ 文档体系建立
- ✅ 开发环境验证

### 开发路线图

| 史诗 | 状态 | 预计完成 | 描述 |
|------|------|----------|------|
| 🏗️ **Epic 1** | 🚧 进行中 | 2025-02-15 | 项目基础与核心查询引擎 |
| 🔗 **Epic 2** | ⏳ 等待中 | 2025-03-10 | 数据源连接与执行 |
| 🔧 **Epic 3** | ⏳ 等待中 | 2025-04-05 | 高级查询特性 |
| 🚀 **Epic 4** | ⏳ 等待中 | 2025-05-10 | 生产就绪特性 |

## 💻 开发指南

### 开发环境搭建

详细的开发环境搭建指南请参考：[Epic 1开发环境搭建指南](docs/epics/epic-1-development-setup-guide.md)

### 项目结构

```
universal-query-api/
├── src/query_api/     # 主应用代码
├── tests/             # 测试代码
├── config/           # 配置文件
├── docs/             # 项目文档
├── pyproject.toml    # 项目配置
└── README.md         # 项目说明
```

详细的项目结构说明请参考：[项目结构文档](docs/project-structure.md)

### 代码规范

```bash
# 代码格式化
black src tests

# 导入排序
isort src tests

# 代码检查
flake8 src tests

# 类型检查
mypy src
```

### 运行测试

```bash
# 运行所有测试
pytest

# 带覆盖率报告
pytest --cov=src/query_api --cov-report=html
```

## 📖 文档

### 核心文档
- 📋 [项目简报](docs/brief.md) - 项目背景和目标
- 📄 [产品需求文档](docs/prd.md) - 完整的产品规格
- 🏗️ [系统架构](docs/architecture.md) - 技术架构设计

### 开发文档
- 📚 [史诗规划](docs/epics/README.md) - 开发史诗和里程碑
- 📝 [开发故事](docs/stories/README.md) - 详细的开发任务
- 🔧 [项目结构](docs/project-structure.md) - 代码组织说明

## 🤝 贡献指南

### 开发流程

1. **创建功能分支**
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **开发和测试**
   - 遵循代码规范
   - 编写测试
   - 更新文档

3. **提交代码**
   ```bash
   # 运行所有检查
   pre-commit run --all-files
   pytest
   
   # 提交代码
   git commit -m "feat: your feature description"
   ```

4. **创建Pull Request**

### 提交规范

使用 [Conventional Commits](https://www.conventionalcommits.org/) 规范：

- `feat:` 新功能
- `fix:` 错误修复
- `docs:` 文档更新
- `test:` 测试相关
- `refactor:` 代码重构

## 🔧 API 使用示例

### 基础查询（开发完成后可用）

```bash
curl -X POST "http://localhost:8000/api/v1/query" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-api-key" \
  -d '{
    "query": {
      "select": ["name", "count"],
      "from": "users",
      "where": {
        "age": {"gt": 18}
      },
      "orderBy": [{"field": "name", "direction": "asc"}]
    },
    "datasource": "clickhouse_main",
    "dryRun": false
  }'
```

### dryRun模式查询

```bash
curl -X POST "http://localhost:8000/api/v1/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": {...},
    "dryRun": true
  }'
```

## 📊 性能指标

### 目标性能

- **API响应时间**: P95 < 5秒
- **查询吞吐量**: ≥ 100 QPS  
- **服务可用性**: 99.5% SLA
- **内存占用**: < 512MB

## 🐛 问题报告

如果你发现了bug或有功能请求，请：

1. 搜索现有的Issues
2. 如果没有相关问题，[创建新Issue](../../issues/new)
3. 提供详细的问题描述和重现步骤

## 📄 许可证

本项目采用 [MIT许可证](LICENSE)。

## 📞 联系我们

- 📧 **技术支持**: tech-support@universal-query-api.com
- 💬 **社区讨论**: [GitHub Discussions](../../discussions)
- 📖 **在线文档**: https://universal-query-api.readthedocs.io/

---

<div align="center">

**🌟 如果这个项目对你有帮助，请给我们一个Star！**

Made with ❤️ by Universal Query API Team

</div>