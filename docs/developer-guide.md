# Universal Query API 开发者指南

## 目录

- [快速开始](#快速开始)
- [项目架构](#项目架构)
- [开发环境设置](#开发环境设置)
- [编码规范](#编码规范)
- [API设计原则](#api设计原则)
- [数据库集成](#数据库集成)
- [测试指南](#测试指南)
- [性能优化](#性能优化)
- [安全最佳实践](#安全最佳实践)
- [贡献指南](#贡献指南)

## 快速开始

### 环境要求

- Python 3.11+
- ClickHouse 23.8+
- Apache Doris 2.0+
- Redis 7+ (可选，用于缓存)

### 本地开发设置

```bash
# 1. 克隆项目
git clone https://github.com/yourusername/universal-query-api.git
cd universal-query-api

# 2. 创建虚拟环境
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

# 3. 安装依赖
pip install -r requirements/dev.txt

# 4. 复制配置文件
cp config.yaml.example config.yaml
cp .env.example .env

# 5. 启动服务
uvicorn src.query_api.main:app --reload --host 0.0.0.0 --port 8000
```

### 第一个查询

```python
import httpx

# 生成API密钥
response = httpx.post(
    "http://localhost:8000/api/v1/auth/keys",
    json={
        "name": "my-dev-key",
        "scopes": ["read", "write"],
        "expires_in_days": 30
    }
)
api_key = response.json()["api_key"]

# 执行查询
headers = {"X-API-Key": api_key}
query_response = httpx.post(
    "http://localhost:8000/api/v1/query",
    json={
        "database": "clickhouse",
        "query": "SELECT version() as version",
        "format": "json"
    },
    headers=headers
)
print(query_response.json())
```

## 项目架构

### 目录结构

```
universal-query-api/
├── src/query_api/           # 主要源代码
│   ├── api/                 # API路由和模型
│   ├── auth/                # 认证和授权
│   ├── core/                # 核心功能
│   ├── db/                  # 数据库连接和操作
│   ├── monitoring/          # 监控和指标
│   └── docs/                # API文档生成
├── tests/                   # 测试文件
│   ├── unit/                # 单元测试
│   ├── integration/         # 集成测试
│   ├── e2e/                 # 端到端测试
│   ├── performance/         # 性能测试
│   └── security/            # 安全测试
├── docs/                    # 项目文档
├── scripts/                 # 工具脚本
├── k8s/                     # Kubernetes配置
└── requirements/            # Python依赖
```

### 架构组件

#### 1. API层 (`src/query_api/api/`)
```python
# 路由定义
@router.post("/query")
async def execute_query(
    request: QueryRequest,
    auth: AuthContext = Depends(require_auth)
) -> QueryResponse:
    """执行数据库查询"""
    pass
```

#### 2. 认证层 (`src/query_api/auth/`)
```python
# API密钥管理
class APIKeyManager:
    async def validate_key(self, api_key: str) -> Optional[KeyInfo]:
        """验证API密钥"""
        pass
    
    async def create_key(self, request: CreateKeyRequest) -> KeyInfo:
        """创建新的API密钥"""
        pass
```

#### 3. 数据库层 (`src/query_api/db/`)
```python
# 数据库连接管理
class DatabaseManager:
    async def execute_query(
        self,
        database: str,
        query: str,
        parameters: Optional[List[Any]] = None
    ) -> QueryResult:
        """执行数据库查询"""
        pass
```

## 开发环境设置

### IDE配置

推荐使用VSCode，配置文件 `.vscode/settings.json`：

```json
{
    "python.defaultInterpreterPath": ".venv/bin/python",
    "python.linting.enabled": true,
    "python.linting.flake8Enabled": true,
    "python.linting.mypyEnabled": true,
    "python.formatting.provider": "black",
    "python.sortImports.args": ["--profile", "black"],
    "editor.formatOnSave": true,
    "editor.codeActionsOnSave": {
        "source.organizeImports": true
    }
}
```

### 预提交钩子

安装pre-commit钩子：

```bash
pip install pre-commit
pre-commit install
```

配置文件 `.pre-commit-config.yaml` 已包含：
- Black代码格式化
- isort导入排序
- flake8代码检查
- mypy类型检查

### 调试配置

VSCode调试配置 `.vscode/launch.json`：

```json
{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "Debug FastAPI",
            "type": "python",
            "request": "launch",
            "program": "${workspaceFolder}/.venv/bin/uvicorn",
            "args": [
                "src.query_api.main:app",
                "--reload",
                "--host", "0.0.0.0",
                "--port", "8000"
            ],
            "console": "integratedTerminal",
            "cwd": "${workspaceFolder}"
        }
    ]
}
```

## 编码规范

### Python代码风格

遵循PEP 8，使用Black格式化：

```python
# 好的示例
class QueryExecutor:
    """查询执行器 - 负责执行数据库查询"""
    
    def __init__(self, db_manager: DatabaseManager):
        """
        初始化查询执行器
        
        Args:
            db_manager: 数据库管理器实例
        """
        self.db_manager = db_manager
    
    async def execute(self, request: QueryRequest) -> QueryResult:
        """
        执行查询请求
        
        Args:
            request: 查询请求对象
            
        Returns:
            查询结果对象
            
        Raises:
            QueryException: 查询执行失败
        """
        try:
            # 验证查询
            await self._validate_query(request.query)
            
            # 执行查询
            result = await self.db_manager.execute_query(
                database=request.database,
                query=request.query,
                parameters=request.parameters
            )
            
            return QueryResult(
                data=result.data,
                columns=result.columns,
                execution_time=result.execution_time
            )
            
        except Exception as e:
            logger.error(f"查询执行失败: {e}")
            raise QueryException(f"查询执行失败: {str(e)}")
```

### 类型注解

必须使用类型注解：

```python
from typing import Optional, List, Dict, Any, Union
from datetime import datetime

async def create_api_key(
    name: str,
    scopes: List[str],
    expires_at: Optional[datetime] = None
) -> Dict[str, Any]:
    """创建API密钥"""
    pass

# 复杂类型使用TypedDict
class QueryRequest(TypedDict):
    database: str
    query: str
    parameters: Optional[List[Any]]
    format: str
    timeout: Optional[int]
```

### 错误处理

使用自定义异常类：

```python
class QueryAPIException(Exception):
    """API基础异常"""
    pass

class QueryException(QueryAPIException):
    """查询异常"""
    pass

class AuthenticationException(QueryAPIException):
    """认证异常"""
    pass

# 使用方式
try:
    result = await execute_query(query)
except QueryException as e:
    logger.error(f"查询失败: {e}")
    raise HTTPException(status_code=400, detail=str(e))
```

### 日志规范

统一的日志格式：

```python
import logging

logger = logging.getLogger(__name__)

# 不同级别的使用
logger.debug(f"执行查询: {query[:100]}...")  # 调试信息
logger.info(f"用户 {user_id} 执行了查询")     # 一般信息
logger.warning(f"查询耗时较长: {duration:.2f}s")  # 警告
logger.error(f"查询执行失败: {error}")        # 错误
logger.critical(f"数据库连接丢失")             # 严重错误

# 带上下文的日志
logger.info(
    "查询执行完成",
    extra={
        "user_id": user_id,
        "database": database,
        "query_hash": query_hash,
        "execution_time": duration
    }
)
```

## API设计原则

### RESTful API设计

```python
# 资源导向的URL设计
GET    /api/v1/auth/keys           # 获取密钥列表
POST   /api/v1/auth/keys           # 创建新密钥
GET    /api/v1/auth/keys/{key_id}  # 获取特定密钥
DELETE /api/v1/auth/keys/{key_id}  # 删除密钥

POST   /api/v1/query               # 执行查询
GET    /api/v1/databases           # 获取数据库列表
GET    /api/v1/health              # 健康检查
```

### 请求/响应模型

使用Pydantic模型定义：

```python
from pydantic import BaseModel, Field
from typing import Optional, List, Any
from enum import Enum

class DatabaseType(str, Enum):
    CLICKHOUSE = "clickhouse"
    DORIS = "doris"

class QueryRequest(BaseModel):
    """查询请求模型"""
    database: DatabaseType = Field(..., description="目标数据库")
    query: str = Field(..., min_length=1, description="SQL查询语句")
    parameters: Optional[List[Any]] = Field(None, description="查询参数")
    format: str = Field("json", description="返回格式")
    timeout: Optional[int] = Field(None, ge=1, le=300, description="超时时间(秒)")

class QueryResponse(BaseModel):
    """查询响应模型"""
    data: List[Dict[str, Any]] = Field(..., description="查询结果数据")
    columns: List[str] = Field(..., description="列名列表")
    execution_time: float = Field(..., description="执行时间(秒)")
    rows_affected: Optional[int] = Field(None, description="影响的行数")
```

### 错误响应标准

```python
class ErrorResponse(BaseModel):
    """标准错误响应"""
    error: str = Field(..., description="错误类型")
    message: str = Field(..., description="错误消息")
    detail: Optional[str] = Field(None, description="详细信息")
    code: Optional[str] = Field(None, description="错误代码")
    timestamp: datetime = Field(default_factory=datetime.utcnow)

# HTTP状态码使用规范
200: "请求成功"
201: "资源创建成功"
400: "请求参数错误"
401: "未授权访问"
403: "权限不足"
404: "资源不存在"
429: "请求频率过高"
500: "服务器内部错误"
```

## 数据库集成

### 连接池管理

```python
import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

class DatabaseConnectionPool:
    """数据库连接池管理器"""
    
    def __init__(self, database_config: Dict[str, Any]):
        self.config = database_config
        self.engine = None
        self.session_factory = None
    
    async def initialize(self):
        """初始化连接池"""
        connection_string = self._build_connection_string()
        
        self.engine = create_async_engine(
            connection_string,
            pool_size=self.config.get("pool_size", 10),
            max_overflow=self.config.get("max_overflow", 20),
            pool_timeout=self.config.get("pool_timeout", 30),
            pool_recycle=self.config.get("pool_recycle", 3600),
            echo=self.config.get("echo", False)
        )
        
        self.session_factory = sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False
        )
    
    async def get_session(self) -> AsyncSession:
        """获取数据库会话"""
        async with self.session_factory() as session:
            yield session
    
    async def close(self):
        """关闭连接池"""
        if self.engine:
            await self.engine.dispose()
```

### 查询执行模式

```python
class QueryExecutor:
    """查询执行器"""
    
    async def execute_raw_query(
        self,
        database: str,
        query: str,
        parameters: Optional[List[Any]] = None
    ) -> QueryResult:
        """执行原始SQL查询"""
        
        # 1. 获取数据库连接
        pool = self.get_connection_pool(database)
        
        # 2. 执行查询
        start_time = time.time()
        try:
            async with pool.get_session() as session:
                # 参数化查询防止SQL注入
                if parameters:
                    result = await session.execute(text(query), parameters)
                else:
                    result = await session.execute(text(query))
                
                # 获取结果
                rows = result.fetchall()
                columns = list(result.keys()) if rows else []
                
                execution_time = time.time() - start_time
                
                return QueryResult(
                    data=[dict(zip(columns, row)) for row in rows],
                    columns=columns,
                    execution_time=execution_time,
                    rows_affected=result.rowcount
                )
                
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"查询执行失败: {e}, 耗时: {execution_time:.3f}s")
            raise QueryException(f"查询执行失败: {str(e)}")
    
    async def execute_prepared_statement(
        self,
        database: str,
        statement_id: str,
        parameters: List[Any]
    ) -> QueryResult:
        """执行预编译语句"""
        # 实现预编译语句逻辑
        pass
```

## 测试指南

### 测试结构

```
tests/
├── conftest.py              # 测试配置和fixtures
├── unit/                    # 单元测试
│   ├── test_auth.py
│   ├── test_query.py
│   └── test_models.py
├── integration/             # 集成测试
│   ├── test_api_integration.py
│   └── test_db_integration.py
├── e2e/                     # 端到端测试
│   └── test_complete_flow.py
├── performance/             # 性能测试
│   └── test_benchmark.py
└── security/                # 安全测试
    ├── test_sql_injection.py
    └── test_auth_security.py
```

### 单元测试示例

```python
import pytest
from unittest.mock import Mock, AsyncMock
from src.query_api.auth.manager import APIKeyManager

@pytest.fixture
def mock_storage():
    """模拟存储"""
    storage = Mock()
    storage.save_key = AsyncMock()
    storage.get_key = AsyncMock()
    storage.delete_key = AsyncMock()
    return storage

@pytest.fixture
def api_key_manager(mock_storage):
    """API密钥管理器fixture"""
    return APIKeyManager(storage=mock_storage)

class TestAPIKeyManager:
    """API密钥管理器测试"""
    
    @pytest.mark.asyncio
    async def test_create_key_success(self, api_key_manager, mock_storage):
        """测试成功创建API密钥"""
        # 准备测试数据
        request = CreateKeyRequest(
            name="test-key",
            scopes=["read", "write"],
            expires_in_days=30
        )
        
        # 执行测试
        result = await api_key_manager.create_key(request)
        
        # 验证结果
        assert result.name == "test-key"
        assert result.scopes == ["read", "write"]
        assert result.api_key is not None
        
        # 验证存储调用
        mock_storage.save_key.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_validate_key_invalid(self, api_key_manager, mock_storage):
        """测试无效密钥验证"""
        # 模拟存储返回None
        mock_storage.get_key.return_value = None
        
        # 执行测试
        result = await api_key_manager.validate_key("invalid-key")
        
        # 验证结果
        assert result is None
        mock_storage.get_key.assert_called_once_with("invalid-key")
```

### 集成测试示例

```python
@pytest.mark.asyncio
async def test_query_api_integration(test_client):
    """测试查询API集成"""
    # 1. 创建API密钥
    response = await test_client.post(
        "/api/v1/auth/keys",
        json={"name": "test-key", "scopes": ["read"]}
    )
    assert response.status_code == 201
    api_key = response.json()["api_key"]
    
    # 2. 使用密钥执行查询
    headers = {"X-API-Key": api_key}
    response = await test_client.post(
        "/api/v1/query",
        json={
            "database": "clickhouse",
            "query": "SELECT 1 as test_value",
            "format": "json"
        },
        headers=headers
    )
    assert response.status_code == 200
    result = response.json()
    assert result["data"][0]["test_value"] == 1
```

### 运行测试

```bash
# 运行所有测试
pytest

# 运行特定测试
pytest tests/unit/test_auth.py

# 运行带覆盖率的测试
pytest --cov=src/query_api --cov-report=html

# 运行性能测试
pytest tests/performance/ -v

# 运行安全测试
pytest tests/security/ -v
```

## 性能优化

### 连接池优化

```python
# 配置合适的连接池参数
DATABASE_CONFIG = {
    "pool_size": 20,        # 基础连接数
    "max_overflow": 10,     # 额外连接数
    "pool_timeout": 30,     # 获取连接超时
    "pool_recycle": 3600,   # 连接回收时间
    "pool_pre_ping": True,  # 连接健康检查
}
```

### 查询优化

```python
class QueryOptimizer:
    """查询优化器"""
    
    def optimize_query(self, query: str, database: str) -> str:
        """优化查询语句"""
        # 1. 移除不必要的空格和注释
        optimized = self._clean_query(query)
        
        # 2. 添加适当的LIMIT（如果没有）
        if not self._has_limit(optimized):
            optimized = self._add_default_limit(optimized)
        
        # 3. 数据库特定优化
        if database == "clickhouse":
            optimized = self._optimize_for_clickhouse(optimized)
        elif database == "doris":
            optimized = self._optimize_for_doris(optimized)
        
        return optimized
    
    def _optimize_for_clickhouse(self, query: str) -> str:
        """ClickHouse特定优化"""
        # 添加FORMAT子句（如果没有）
        if not query.strip().upper().endswith(('FORMAT JSON', 'FORMAT JSONCOMPACT')):
            query += ' FORMAT JSON'
        
        return query
```

### 缓存策略

```python
from functools import wraps
import hashlib
import json

def cache_query_result(ttl: int = 3600):
    """查询结果缓存装饰器"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # 生成缓存键
            cache_key = _generate_cache_key(args, kwargs)
            
            # 尝试从缓存获取
            cached_result = await redis_client.get(cache_key)
            if cached_result:
                return json.loads(cached_result)
            
            # 执行查询
            result = await func(*args, **kwargs)
            
            # 存储到缓存
            await redis_client.setex(
                cache_key,
                ttl,
                json.dumps(result, default=str)
            )
            
            return result
        return wrapper
    return decorator

def _generate_cache_key(*args, **kwargs) -> str:
    """生成缓存键"""
    key_data = json.dumps((args, kwargs), sort_keys=True, default=str)
    return f"query:{hashlib.md5(key_data.encode()).hexdigest()}"
```

## 安全最佳实践

### SQL注入防护

```python
# 使用参数化查询
async def safe_query(query: str, parameters: List[Any]):
    """安全的参数化查询"""
    # 永远不要直接拼接SQL
    # 错误示例: f"SELECT * FROM users WHERE id = {user_id}"
    
    # 正确示例: 使用参数化查询
    result = await session.execute(
        text("SELECT * FROM users WHERE id = :user_id"),
        {"user_id": user_id}
    )
    return result

# 查询验证
class QueryValidator:
    """查询验证器"""
    
    FORBIDDEN_PATTERNS = [
        r'(?i)\bDROP\s+TABLE\b',
        r'(?i)\bDELETE\s+FROM\b',
        r'(?i)\bTRUNCATE\b',
        r'(?i)\bALTER\s+TABLE\b',
        r'(?i)\bCREATE\s+TABLE\b',
    ]
    
    def validate_query(self, query: str) -> None:
        """验证查询安全性"""
        for pattern in self.FORBIDDEN_PATTERNS:
            if re.search(pattern, query):
                raise QuerySecurityException(f"查询包含禁止的操作: {pattern}")
```

### API密钥安全

```python
import secrets
import hashlib
from datetime import datetime, timedelta

class APIKeyGenerator:
    """API密钥生成器"""
    
    @staticmethod
    def generate_secure_key() -> str:
        """生成安全的API密钥"""
        # 使用加密安全的随机数生成器
        random_bytes = secrets.token_bytes(32)
        return secrets.token_urlsafe(32)
    
    @staticmethod
    def hash_key(api_key: str) -> str:
        """对密钥进行哈希处理存储"""
        # 使用安全的哈希算法
        return hashlib.sha256(api_key.encode()).hexdigest()
    
    @staticmethod
    def verify_key(api_key: str, hashed_key: str) -> bool:
        """验证密钥"""
        return hashlib.sha256(api_key.encode()).hexdigest() == hashed_key
```

### 速率限制

```python
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

@app.state.limiter = limiter
@app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@limiter.limit("100/minute")
@router.post("/query")
async def execute_query(request: Request, query_request: QueryRequest):
    """执行查询（带速率限制）"""
    pass
```

## 贡献指南

### 提交流程

1. **Fork项目**
```bash
git clone https://github.com/yourusername/universal-query-api.git
cd universal-query-api
```

2. **创建功能分支**
```bash
git checkout -b feature/your-feature-name
```

3. **开发和测试**
```bash
# 安装开发依赖
pip install -r requirements/dev.txt

# 运行测试
pytest

# 代码格式化
black src/ tests/
isort src/ tests/

# 类型检查
mypy src/
```

4. **提交代码**
```bash
git add .
git commit -m "feat: 添加新功能描述"
git push origin feature/your-feature-name
```

5. **创建Pull Request**

### 提交消息规范

使用传统提交格式：

```
type(scope): description

[optional body]

[optional footer]
```

类型包括：
- `feat`: 新功能
- `fix`: 错误修复
- `docs`: 文档更改
- `style`: 代码格式（不影响功能）
- `refactor`: 重构
- `test`: 添加测试
- `chore`: 构建工具或辅助工具的变动

示例：
```
feat(auth): 添加API密钥过期检查

添加了自动检查和清理过期API密钥的功能。
现在系统会定期检查并撤销过期的密钥。

Closes #123
```

### 代码审查清单

- [ ] 代码符合PEP 8规范
- [ ] 添加了适当的类型注解
- [ ] 编写了单元测试
- [ ] 更新了相关文档
- [ ] 通过了所有现有测试
- [ ] 添加了适当的日志记录
- [ ] 考虑了安全性影响
- [ ] 性能影响已评估
- [ ] API变更已记录

---

**最后更新**: 2025-01-24  
**版本**: 1.0.0

如有问题或建议，请提交Issue或联系开发团队。