# Epic 1 开发环境搭建指南

## 概览

本指南为Epic 1开发团队提供详细的环境搭建步骤，确保所有开发人员拥有一致的开发环境。

## 前置要求

### 系统要求
- Python 3.9 或更高版本
- Docker 和 Docker Compose
- Git
- 4GB+ 可用内存
- 2GB+ 可用磁盘空间

### 验证Python版本
```bash
python --version  # 应该显示 Python 3.9.x 或更高
pip --version      # 确认pip已安装
```

## 环境搭建步骤

### 1. 克隆项目并进入目录
```bash
git clone <repository-url>
cd universal-query-api
```

### 2. 创建虚拟环境
```bash
python -m venv venv

# 激活虚拟环境
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate
```

### 3. 安装开发依赖
```bash
# 安装所有依赖包
pip install -e ".[dev,test]"

# 验证安装
pip list | grep fastapi
pip list | grep pytest
```

### 4. 配置pre-commit hooks
```bash
pre-commit install
```

### 5. 配置环境变量
```bash
# 复制环境变量模板
cp .env.example .env

# 编辑.env文件，配置你的具体环境
# 大多数设置可以保持默认值用于开发
```

### 6. 验证开发环境

#### 运行代码质量检查
```bash
# 运行black格式化
black src tests

# 运行isort导入排序
isort src tests

# 运行flake8检查
flake8 src tests

# 运行mypy类型检查（可选，初期可能有错误）
mypy src
```

#### 运行测试
```bash
# 运行所有测试
pytest

# 运行测试并显示覆盖率
pytest --cov=src/query_api --cov-report=term-missing
```

## 项目结构说明

```
universal-query-api/
├── src/                    # 源代码目录
│   └── query_api/         # 主应用包
│       └── __init__.py    # 包初始化文件
├── tests/                 # 测试代码目录
│   └── __init__.py       # 测试包初始化
├── config/               # 配置文件目录
│   └── __init__.py      # 配置包初始化
├── docs/                # 文档目录
│   ├── epics/          # 史诗文档
│   └── stories/        # 用户故事
├── pyproject.toml      # 项目配置和依赖
├── pytest.ini         # pytest配置
├── .env.example        # 环境变量模板
├── .pre-commit-config.yaml  # 代码质量检查配置
└── README.md          # 项目说明文档
```

## Epic 1 特定配置

### 技术栈
- **Web框架**: FastAPI 0.104+
- **SQL转译**: SQLGlot 19.0+
- **数据验证**: Pydantic 2.0+
- **测试框架**: pytest + pytest-asyncio
- **代码质量**: black, isort, flake8, mypy

### 开发工作流

1. **创建功能分支**
   ```bash
   git checkout -b feature/epic1-story-1-1
   ```

2. **编写代码**
   - 遵循代码规范（black + isort + flake8）
   - 添加类型注解
   - 编写docstring

3. **编写测试**
   ```bash
   # 创建对应的测试文件
   touch tests/test_your_feature.py
   ```

4. **运行测试和检查**
   ```bash
   # 运行pre-commit检查
   pre-commit run --all-files
   
   # 运行测试
   pytest
   ```

5. **提交代码**
   ```bash
   git add .
   git commit -m "feat: implement story 1.1 - your feature"
   ```

## 常见问题排查

### 问题：Python版本不兼容
**解决方案**：确保使用Python 3.9+
```bash
python --version
# 如果版本太低，安装新版本Python并重新创建虚拟环境
```

### 问题：依赖安装失败
**解决方案**：
```bash
# 升级pip
pip install --upgrade pip

# 清理缓存重新安装
pip cache purge
pip install -e ".[dev,test]" --no-cache-dir
```

### 问题：pre-commit hooks失败
**解决方案**：
```bash
# 跳过hooks进行提交（仅在必要时使用）
git commit --no-verify -m "your message"

# 或者修复代码后重新提交
black src tests
isort src tests
git add .
git commit -m "your message"
```

### 问题：测试失败
**解决方案**：
```bash
# 详细运行测试查看错误
pytest -v -s

# 运行特定测试文件
pytest tests/test_specific.py -v
```

## IDE配置建议

### VS Code配置
创建`.vscode/settings.json`：
```json
{
    "python.defaultInterpreterPath": "./venv/bin/python",
    "python.linting.enabled": true,
    "python.linting.flake8Enabled": true,
    "python.formatting.provider": "black",
    "editor.formatOnSave": true,
    "python.sortImports.args": ["--profile", "black"],
    "[python]": {
        "editor.codeActionsOnSave": {
            "source.organizeImports": true
        }
    }
}
```

### PyCharm配置
1. 设置解释器：File → Settings → Project → Python Interpreter → 选择venv/bin/python
2. 配置代码格式化：File → Settings → Tools → External Tools → 添加black和isort
3. 启用pytest：File → Settings → Tools → Python Integrated Tools → Testing → pytest

## 下一步

环境搭建完成后，Epic 1团队可以开始：

1. **Story 1.1**: 项目初始化与基础设施
2. **Story 1.2**: 查询请求模型定义
3. **Story 1.3**: 基础查询构建器实现
4. **Story 1.4**: SQLGlot集成基础
5. **Story 1.5**: 核心Query API端点

每个故事的详细要求请参考 `docs/stories/` 目录中的对应文件。

## 支持和联系

如果遇到环境搭建问题，请：
1. 查看本文档的常见问题部分
2. 检查项目的Issue列表
3. 联系Epic 1技术负责人

---
**文档版本**: v1.0  
**最后更新**: 2025-01-23  
**维护者**: Epic 1开发团队