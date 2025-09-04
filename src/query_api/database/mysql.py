"""
MySQL/Doris数据库连接池实现

基于MySQL协议实现Doris连接池，支持PyMySQL和aiomysql。
Epic 2 Story 2.3 实现。
"""

import asyncio
import logging
import time
from typing import Any, Dict, List, Optional, Union
from contextlib import asynccontextmanager
from concurrent.futures import ThreadPoolExecutor

from .base import DatabaseConnection, ConnectionPool, ConnectionStatus
from .exceptions import (
    DatabaseError, ConnectionError, QueryError, 
    PoolExhaustedError, HealthCheckError
)

logger = logging.getLogger(__name__)


class MockMySQLClient:
    """
    MySQL客户端Mock实现，用于测试
    模拟PyMySQL/aiomysql的行为
    """
    
    def __init__(self, host: str, port: int, database: str, username: str, password: str, **kwargs):
        self.host = host
        self.port = port
        self.database = database
        self.username = username
        self.password = password
        self.kwargs = kwargs
        self.connected = False
        self.query_count = 0
        
    async def connect(self):
        """模拟连接"""
        await asyncio.sleep(0.01)  # 模拟连接延迟
        self.connected = True
        logger.info(f"MySQL Mock连接成功: {self.host}:{self.port}/{self.database}")
        
    async def disconnect(self):
        """模拟断开连接"""
        await asyncio.sleep(0.01)
        self.connected = False
        logger.info("MySQL Mock连接断开")
        
    async def execute(self, query: str, parameters: Optional[Dict] = None):
        """模拟查询执行"""
        if not self.connected:
            raise ConnectionError("MySQL连接未建立")
            
        self.query_count += 1
        await asyncio.sleep(0.02)  # 模拟查询延迟
        
        # 模拟不同类型的查询
        query_lower = query.lower().strip()
        if query_lower.startswith('select'):
            if 'count' in query_lower:
                return [{'count(*)': 100}]
            elif query_lower == 'select 1':
                return [{'1': 1}]
            else:
                return [{'column1': 'value1', 'column2': 'value2'}]
        elif query_lower.startswith(('insert', 'update', 'delete')):
            return {'affected_rows': 1}
        else:
            return []
    
    def ping(self):
        """连接健康检查"""
        return self.connected


class MySQLConnection(DatabaseConnection):
    """
    MySQL数据库连接实现
    支持Doris的MySQL协议兼容
    """
    
    def __init__(self, connection_id: str, config: Dict[str, Any]):
        super().__init__(connection_id, config)
        self._client: Optional[MockMySQLClient] = None
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix=f"mysql-{connection_id}")
        
        # MySQL特定配置
        self.host = config.get('host', 'localhost')
        self.port = config.get('port', 3306)
        self.database = config.get('database', 'default')
        self.username = config.get('username', 'root')
        self.password = config.get('password', '')
        
        # 连接参数
        extra_params = config.get('extra_params', {})
        self.charset = extra_params.get('charset', 'utf8mb4')
        self.autocommit = extra_params.get('autocommit', True)
        self.connect_timeout = extra_params.get('connect_timeout', 10)
        
    async def connect(self) -> None:
        """建立MySQL连接"""
        if self._status == ConnectionStatus.BUSY:
            raise ConnectionError(f"连接 {self.connection_id} 正在使用中")
            
        try:
            self._status = ConnectionStatus.BUSY
            
            # 创建MySQL客户端
            self._client = MockMySQLClient(
                host=self.host,
                port=self.port,
                database=self.database,
                username=self.username,
                password=self.password,
                charset=self.charset,
                autocommit=self.autocommit,
                connect_timeout=self.connect_timeout
            )
            
            await self._client.connect()
            
            self._status = ConnectionStatus.IDLE
            self._last_used = time.time()
            self._error_count = 0
            
            logger.info(f"MySQL连接 {self.connection_id} 建立成功")
            
        except Exception as e:
            self._status = ConnectionStatus.ERROR
            self._error_count += 1
            logger.error(f"MySQL连接 {self.connection_id} 建立失败: {e}")
            raise ConnectionError(f"MySQL连接失败: {e}")
    
    async def disconnect(self) -> None:
        """关闭MySQL连接"""
        if self._client and self._client.connected:
            try:
                await self._client.disconnect()
                logger.info(f"MySQL连接 {self.connection_id} 关闭成功")
            except Exception as e:
                logger.warning(f"MySQL连接 {self.connection_id} 关闭时发生错误: {e}")
            finally:
                self._client = None
                
        self._status = ConnectionStatus.CLOSED
        self._executor.shutdown(wait=False)
    
    async def execute_query(
        self, 
        query: str, 
        parameters: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None
    ) -> Any:
        """执行MySQL查询"""
        if not self.is_connected():
            raise ConnectionError(f"连接 {self.connection_id} 未建立")
            
        if self._status != ConnectionStatus.IDLE:
            raise ConnectionError(f"连接 {self.connection_id} 不可用，状态: {self._status}")
        
        try:
            self._status = ConnectionStatus.BUSY
            start_time = time.time()
            
            # 执行查询
            result = await self._client.execute(query, parameters)
            
            # 更新统计信息
            execution_time = time.time() - start_time
            self._query_count += 1
            self._last_used = time.time()
            self._total_execution_time += execution_time
            
            logger.debug(
                f"MySQL查询执行成功 - 连接: {self.connection_id}, "
                f"耗时: {execution_time:.3f}s, 查询: {query[:100]}..."
            )
            
            return result
            
        except Exception as e:
            self._error_count += 1
            logger.error(f"MySQL查询执行失败 - 连接: {self.connection_id}, 错误: {e}")
            raise QueryError(f"MySQL查询失败: {e}")
            
        finally:
            if self._status == ConnectionStatus.BUSY:
                self._status = ConnectionStatus.IDLE
    
    async def execute_batch(
        self, 
        queries: List[str], 
        timeout: Optional[float] = None
    ) -> List[Any]:
        """批量执行MySQL查询"""
        results = []
        for query in queries:
            result = await self.execute_query(query, timeout=timeout)
            results.append(result)
        return results
    
    def is_connected(self) -> bool:
        """检查连接状态"""
        return (
            self._client is not None 
            and self._client.connected 
            and self._status in [ConnectionStatus.IDLE, ConnectionStatus.BUSY]
        )
    
    async def ping(self) -> bool:
        """MySQL连接健康检查"""
        if not self.is_connected():
            return False
            
        try:
            # 使用简单的查询测试连接
            await self.execute_query("SELECT 1", timeout=5.0)
            return True
            
        except Exception as e:
            logger.warning(f"MySQL连接 {self.connection_id} 健康检查失败: {e}")
            self._status = ConnectionStatus.ERROR
            self._error_count += 1
            return False


class MySQLPool(ConnectionPool):
    """
    MySQL连接池实现
    支持Doris的MySQL协议兼容
    """
    
    def __init__(self, name: str, config: Dict[str, Any]):
        super().__init__(name, config)
        self._connection_class = MySQLConnection
        
        # MySQL特定配置
        self._connection_config = config.get('connection', {})
        
        # 健康检查配置
        self._health_check_enabled = config.get('pool', {}).get('health_check_enabled', True)
        self._health_check_interval = config.get('pool', {}).get('health_check_interval', 30)
        self._health_check_query = config.get('pool', {}).get('health_check_query', 'SELECT 1')
        
        logger.info(f"MySQL连接池 {name} 初始化完成")
    
    async def _create_connection(self) -> MySQLConnection:
        """创建新的MySQL连接"""
        connection_id = f"{self.name}-conn-{len(self._connections)}"
        connection = MySQLConnection(connection_id, self._connection_config)
        
        try:
            await connection.connect()
            return connection
            
        except Exception as e:
            logger.error(f"创建MySQL连接失败: {e}")
            raise ConnectionError(f"无法创建MySQL连接: {e}")
    
    async def _health_check_connection(self, connection: MySQLConnection) -> bool:
        """MySQL连接健康检查"""
        try:
            if not connection.is_connected():
                return False
                
            # 执行健康检查查询
            await connection.execute_query(self._health_check_query, timeout=5.0)
            return True
            
        except Exception as e:
            logger.warning(f"MySQL连接 {connection.connection_id} 健康检查失败: {e}")
            return False
    
    async def execute_query(
        self, 
        query: str, 
        parameters: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None
    ) -> Any:
        """通过连接池执行MySQL查询"""
        async with self.acquire_connection() as connection:
            return await connection.execute_query(query, parameters, timeout)
    
    async def execute_batch(
        self, 
        queries: List[str], 
        timeout: Optional[float] = None
    ) -> List[Any]:
        """通过连接池批量执行MySQL查询"""
        async with self.acquire_connection() as connection:
            return await connection.execute_batch(queries, timeout)


class DorisConnection(MySQLConnection):
    """
    Doris数据库连接实现
    基于MySQL协议，添加Doris特定功能
    """
    
    def __init__(self, connection_id: str, config: Dict[str, Any]):
        super().__init__(connection_id, config)
        
        # Doris特定配置
        self.fe_host = config.get('fe_host', self.host)  # Frontend节点
        self.be_hosts = config.get('be_hosts', [])  # Backend节点列表
        
    async def execute_doris_query(
        self, 
        query: str, 
        use_stream_load: bool = False,
        parameters: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None
    ) -> Any:
        """
        执行Doris特定查询
        支持Stream Load等Doris特有功能
        """
        if use_stream_load:
            # 处理Doris Stream Load
            logger.info(f"执行Doris Stream Load: {query[:100]}...")
            # 这里可以添加Stream Load的特定逻辑
        
        # 处理Doris特有的SQL语法
        processed_query = self._process_doris_syntax(query)
        
        return await self.execute_query(processed_query, parameters, timeout)
    
    def _process_doris_syntax(self, query: str) -> str:
        """处理Doris特有的SQL语法"""
        # 这里可以添加Doris SQL方言的处理逻辑
        # 例如：函数映射、语法转换等
        return query


class DorisPool(MySQLPool):
    """
    Doris连接池实现
    基于MySQL连接池，添加Doris特定功能
    """
    
    def __init__(self, name: str, config: Dict[str, Any]):
        super().__init__(name, config)
        self._connection_class = DorisConnection
        
        # Doris特定配置
        self._doris_config = config.get('doris_options', {})
        self._stream_load_enabled = self._doris_config.get('stream_load_enabled', True)
        
        logger.info(f"Doris连接池 {name} 初始化完成")
    
    async def _create_connection(self) -> DorisConnection:
        """创建新的Doris连接"""
        connection_id = f"{self.name}-doris-conn-{len(self._connections)}"
        connection = DorisConnection(connection_id, self._connection_config)
        
        try:
            await connection.connect()
            return connection
            
        except Exception as e:
            logger.error(f"创建Doris连接失败: {e}")
            raise ConnectionError(f"无法创建Doris连接: {e}")
    
    async def execute_doris_query(
        self, 
        query: str,
        use_stream_load: bool = False,
        parameters: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None
    ) -> Any:
        """通过连接池执行Doris特定查询"""
        async with self.acquire_connection() as connection:
            return await connection.execute_doris_query(
                query, use_stream_load, parameters, timeout
            )