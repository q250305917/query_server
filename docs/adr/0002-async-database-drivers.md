# ADR-0002: 异步数据库驱动选择

**状态**: 已接受  
**日期**: 2025-01-24  
**决策者**: 开发团队  

## 背景

Universal Query API需要支持多种数据库（ClickHouse、Apache Doris），由于选择了FastAPI的异步架构，需要选择合适的异步数据库驱动来避免阻塞事件循环，确保高性能。

## 决策

- **ClickHouse**: 使用 `aioch` (异步HTTP客户端) + `httpx`
- **Apache Doris**: 使用 `aiomysql` (异步MySQL协议)
- **连接池管理**: 使用 `SQLAlchemy` 的异步版本进行统一管理

## 理由

### ClickHouse驱动选择

**选项分析**:

1. **aioch + httpx** (选择)
   - ✅ 原生异步支持
   - ✅ 基于ClickHouse HTTP接口，稳定可靠
   - ✅ 支持各种数据格式(JSON, CSV, Parquet等)
   - ✅ 良好的错误处理
   - ❌ 不支持原生TCP协议的高级特性

2. **clickhouse-driver** (未选择)
   - ✅ 官方推荐的Python客户端
   - ✅ 功能最完整
   - ❌ 同步阻塞操作
   - ❌ 需要使用 `asyncio.to_thread()` 包装

3. **asynch** (未选择)
   - ✅ 异步TCP客户端
   - ⚠️ 社区维护，稳定性待验证
   - ⚠️ 文档不够完善

### Apache Doris驱动选择

**选项分析**:

1. **aiomysql** (选择)
   - ✅ 成熟的异步MySQL驱动
   - ✅ 完全兼容MySQL协议
   - ✅ 良好的连接池支持
   - ✅ 广泛使用，稳定可靠

2. **asyncmy** (未选择)
   - ✅ 更现代的异步MySQL驱动
   - ⚠️ 相对较新，生态系统较小
   - ⚠️ 与Doris的兼容性未充分测试

### 实现方案

```python
# ClickHouse连接实现
import httpx
from typing import Dict, Any, List

class ClickHouseClient:
    def __init__(self, host: str, port: int = 8123, user: str = "default", password: str = ""):
        self.base_url = f"http://{host}:{port}"
        self.auth = (user, password) if password else None
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def execute(self, query: str, format: str = "JSONEachRow") -> Dict[str, Any]:
        """执行ClickHouse查询"""
        params = {
            "query": f"{query} FORMAT {format}",
        }
        
        response = await self.client.post(
            self.base_url,
            params=params,
            auth=self.auth
        )
        
        response.raise_for_status()
        return response.json()

# Doris连接实现
import aiomysql
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

class DorisClient:
    def __init__(self, host: str, port: int = 9030, user: str = "root", password: str = ""):
        connection_string = f"mysql+aiomysql://{user}:{password}@{host}:{port}/information_schema"
        self.engine = create_async_engine(
            connection_string,
            pool_size=10,
            max_overflow=20,
            pool_timeout=30
        )
    
    async def execute(self, query: str) -> List[Dict[str, Any]]:
        """执行Doris查询"""
        async with AsyncSession(self.engine) as session:
            result = await session.execute(text(query))
            rows = result.fetchall()
            columns = result.keys()
            return [dict(zip(columns, row)) for row in rows]
```

## 后果

### 正面影响

1. **性能优势**
   - 完全异步，不阻塞事件循环
   - 支持高并发查询
   - 连接池复用提高效率

2. **可维护性**
   - 统一的异步接口
   - 良好的错误处理
   - 便于测试和调试

3. **可扩展性**
   - 易于添加新的数据库支持
   - 连接池配置灵活
   - 支持负载均衡

### 负面影响

1. **复杂性增加**
   - 需要管理多种不同的客户端
   - 异步编程的学习成本
   - 错误处理更复杂

2. **依赖管理**
   - 多个驱动依赖需要维护
   - 版本兼容性需要持续关注
   - 可能的驱动特定bug

## 实现细节

### 连接池配置

```python
# config.yaml
databases:
  clickhouse:
    host: "localhost"
    port: 8123
    user: "default"
    password: ""
    pool:
      size: 10
      timeout: 30
      max_retries: 3
  
  doris:
    host: "localhost" 
    port: 9030
    user: "root"
    password: ""
    pool:
      size: 15
      max_overflow: 25
      timeout: 30
      recycle: 3600
```

### 统一查询接口

```python
from abc import ABC, abstractmethod
from typing import Dict, Any, List

class DatabaseClient(ABC):
    """数据库客户端抽象基类"""
    
    @abstractmethod
    async def execute(self, query: str, parameters: dict = None) -> List[Dict[str, Any]]:
        """执行查询"""
        pass
    
    @abstractmethod
    async def health_check(self) -> bool:
        """健康检查"""
        pass
    
    @abstractmethod
    async def close(self) -> None:
        """关闭连接"""
        pass

class DatabaseManager:
    """数据库管理器"""
    
    def __init__(self):
        self.clients: Dict[str, DatabaseClient] = {}
    
    def register_client(self, name: str, client: DatabaseClient):
        """注册数据库客户端"""
        self.clients[name] = client
    
    async def execute_query(self, database: str, query: str) -> List[Dict[str, Any]]:
        """执行查询"""
        if database not in self.clients:
            raise ValueError(f"Unknown database: {database}")
        
        return await self.clients[database].execute(query)
```

### 错误处理

```python
class DatabaseException(Exception):
    """数据库异常基类"""
    pass

class ClickHouseException(DatabaseException):
    """ClickHouse异常"""
    pass

class DorisException(DatabaseException):
    """Doris异常"""
    pass

async def handle_clickhouse_error(response: httpx.Response):
    """处理ClickHouse错误响应"""
    if response.status_code == 400:
        error_text = response.text
        raise ClickHouseException(f"Query error: {error_text}")
    elif response.status_code == 500:
        raise ClickHouseException("ClickHouse internal server error")
    else:
        response.raise_for_status()
```

## 性能考虑

### 连接池调优

```python
# 根据不同数据库特性调整连接池参数
CLICKHOUSE_POOL_CONFIG = {
    "size": 10,          # ClickHouse处理查询较快，连接数可以较少
    "timeout": 30,       # HTTP连接超时
    "max_retries": 3,    # 重试次数
}

DORIS_POOL_CONFIG = {
    "size": 20,          # Doris查询可能较慢，需要更多连接
    "max_overflow": 10,  # 临时连接数
    "timeout": 60,       # 查询可能耗时较长
    "recycle": 3600,     # 连接回收时间
}
```

### 查询优化

```python
class QueryOptimizer:
    """查询优化器"""
    
    def optimize_for_clickhouse(self, query: str) -> str:
        """ClickHouse查询优化"""
        # 自动添加LIMIT防止大结果集
        if "LIMIT" not in query.upper():
            query += " LIMIT 10000"
        
        # 推荐使用列存储优势
        if "SELECT *" in query.upper():
            logger.warning("建议使用具体列名而不是SELECT *")
        
        return query
    
    def optimize_for_doris(self, query: str) -> str:
        """Doris查询优化"""
        # 添加查询提示
        if query.strip().upper().startswith("SELECT"):
            # 可以添加Doris特定的优化提示
            pass
        
        return query
```

## 监控和日志

```python
import time
import logging
from contextlib import asynccontextmanager

logger = logging.getLogger(__name__)

@asynccontextmanager
async def query_timing(database: str, query: str):
    """查询计时上下文管理器"""
    start_time = time.time()
    try:
        yield
    finally:
        duration = time.time() - start_time
        logger.info(f"Query executed", extra={
            "database": database,
            "duration": duration,
            "query_hash": hash(query) % 1000000
        })
        
        # 慢查询告警
        if duration > 5.0:
            logger.warning(f"Slow query detected: {duration:.2f}s")
```

## 测试策略

```python
import pytest
from unittest.mock import AsyncMock, Mock

@pytest.fixture
async def mock_clickhouse_client():
    """模拟ClickHouse客户端"""
    client = Mock(spec=ClickHouseClient)
    client.execute = AsyncMock(return_value={"data": [{"result": 1}]})
    client.health_check = AsyncMock(return_value=True)
    return client

@pytest.mark.asyncio
async def test_database_manager_execute(mock_clickhouse_client):
    """测试数据库管理器执行查询"""
    manager = DatabaseManager()
    manager.register_client("clickhouse", mock_clickhouse_client)
    
    result = await manager.execute_query("clickhouse", "SELECT 1")
    
    assert result == {"data": [{"result": 1}]}
    mock_clickhouse_client.execute.assert_called_once_with("SELECT 1")
```

## 迁移考虑

如果未来需要更换驱动：

1. **接口保持不变**：通过DatabaseClient抽象层隔离变化
2. **渐进式迁移**：可以并行运行新旧驱动进行对比测试
3. **配置驱动**：通过配置文件控制使用哪种驱动

## 相关决策

- [ADR-0001: FastAPI Web框架选择](0001-fastapi-web-framework.md)
- [ADR-0003: API认证方案](0003-api-authentication.md)

## 参考资料

- [httpx异步HTTP客户端](https://www.python-httpx.org/)
- [aiomysql文档](https://aiomysql.readthedocs.io/)
- [SQLAlchemy异步教程](https://docs.sqlalchemy.org/en/14/orm/extensions/asyncio.html)
- [ClickHouse HTTP接口文档](https://clickhouse.com/docs/en/interfaces/http/)

---

**记录创建**: 2025-01-24  
**最后更新**: 2025-01-24  
**负责人**: 后端团队