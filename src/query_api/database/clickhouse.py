"""
ClickHouse数据库连接实现

实现ClickHouse专用的连接和连接池管理。
Epic 2 Story 2.2 实现。
"""

import asyncio
import logging
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime

from .base import DatabaseConnection, ConnectionPool, ConnectionStatus
from .exceptions import (
    ClickHouseConnectionError, ClickHouseQueryError, 
    ConnectionTimeoutError, QueryTimeoutError
)


logger = logging.getLogger(__name__)


class ClickHouseConnection(DatabaseConnection):
    """ClickHouse数据库连接实现"""
    
    def __init__(self, connection_config: Dict[str, Any]):
        """
        初始化ClickHouse连接
        
        Args:
            connection_config: ClickHouse连接配置
        """
        super().__init__(connection_config)
        self._native_connection = None
        self._connection_lock = asyncio.Lock()
        
        # ClickHouse特定配置
        self.host = connection_config.get('host', 'localhost')
        self.port = connection_config.get('port', 9000)
        self.database = connection_config.get('database', 'default')
        self.username = connection_config.get('username', 'default')
        self.password = connection_config.get('password', '')
        self.secure = connection_config.get('secure', False)
        self.compression = connection_config.get('compression', True)
        self.connect_timeout = connection_config.get('connect_timeout', 10)
        self.send_receive_timeout = connection_config.get('send_receive_timeout', 300)
    
    async def connect(self) -> None:
        """建立ClickHouse连接"""
        if self.status != ConnectionStatus.CLOSED:
            return
        
        async with self._connection_lock:
            try:
                # 模拟clickhouse-driver的异步连接
                # 在实际实现中，这里会使用真实的clickhouse-driver
                self._native_connection = MockClickHouseClient(
                    host=self.host,
                    port=self.port,
                    database=self.database,
                    user=self.username,
                    password=self.password,
                    secure=self.secure,
                    compression=self.compression,
                    connect_timeout=self.connect_timeout,
                    send_receive_timeout=self.send_receive_timeout
                )
                
                await self._native_connection.connect()
                self.status = ConnectionStatus.IDLE
                
                logger.info(f"ClickHouse连接已建立: {self.host}:{self.port}/{self.database}")
                
            except Exception as e:
                self.status = ConnectionStatus.ERROR
                logger.error(f"ClickHouse连接失败: {e}")
                raise ClickHouseConnectionError(f"连接ClickHouse失败: {e}")
    
    async def disconnect(self) -> None:
        """关闭ClickHouse连接"""
        if self.status == ConnectionStatus.CLOSED:
            return
        
        async with self._connection_lock:
            try:
                if self._native_connection:
                    await self._native_connection.disconnect()
                    self._native_connection = None
                
                self.status = ConnectionStatus.CLOSED
                logger.info(f"ClickHouse连接已关闭: {self.host}:{self.port}")
                
            except Exception as e:
                logger.error(f"关闭ClickHouse连接时出错: {e}")
                self.status = ConnectionStatus.ERROR
    
    async def is_healthy(self) -> bool:
        """检查ClickHouse连接是否健康"""
        if self.status == ConnectionStatus.CLOSED or not self._native_connection:
            return False
        
        try:
            # 执行简单的健康检查查询
            result = await self.execute_query("SELECT 1", timeout=5.0)
            return result is not None
            
        except Exception as e:
            logger.warning(f"ClickHouse健康检查失败: {e}")
            self.status = ConnectionStatus.ERROR
            return False
    
    async def execute_query(self, 
                           query: str, 
                           parameters: Optional[Dict[str, Any]] = None,
                           timeout: Optional[float] = None) -> Any:
        """
        执行ClickHouse查询
        
        Args:
            query: SQL查询语句
            parameters: 查询参数
            timeout: 查询超时时间
            
        Returns:
            查询结果
        """
        if self.status != ConnectionStatus.IDLE:
            if self.status == ConnectionStatus.CLOSED:
                raise ClickHouseConnectionError("连接已关闭")
            elif self.status == ConnectionStatus.ERROR:
                raise ClickHouseConnectionError("连接处于错误状态")
        
        self.status = ConnectionStatus.BUSY
        
        try:
            start_time = datetime.now()
            
            if not self._native_connection:
                raise ClickHouseConnectionError("连接不可用")
            
            # 设置超时
            query_timeout = timeout or self.send_receive_timeout
            
            # 执行查询
            result = await asyncio.wait_for(
                self._native_connection.execute(query, parameters or {}),
                timeout=query_timeout
            )
            
            # 更新统计信息
            self.mark_used()
            execution_time = (datetime.now() - start_time).total_seconds()
            
            logger.debug(f"ClickHouse查询执行完成，耗时: {execution_time:.3f}s")
            
            return result
            
        except asyncio.TimeoutError:
            self.mark_error()
            raise QueryTimeoutError(f"ClickHouse查询超时: {timeout}s")
            
        except Exception as e:
            self.mark_error()
            logger.error(f"ClickHouse查询执行失败: {e}")
            raise ClickHouseQueryError(f"查询执行失败: {e}")
            
        finally:
            if self.status == ConnectionStatus.BUSY:
                self.status = ConnectionStatus.IDLE
    
    async def execute_many(self, 
                          query: str, 
                          parameters: List[Dict[str, Any]],
                          timeout: Optional[float] = None) -> Any:
        """
        批量执行ClickHouse查询
        
        Args:
            query: SQL查询语句
            parameters: 批量查询参数
            timeout: 查询超时时间
            
        Returns:
            批量执行结果
        """
        if not parameters:
            return []
        
        if self.status != ConnectionStatus.IDLE:
            if self.status == ConnectionStatus.CLOSED:
                raise ClickHouseConnectionError("连接已关闭")
            elif self.status == ConnectionStatus.ERROR:
                raise ClickHouseConnectionError("连接处于错误状态")
        
        self.status = ConnectionStatus.BUSY
        
        try:
            start_time = datetime.now()
            
            if not self._native_connection:
                raise ClickHouseConnectionError("连接不可用")
            
            # 设置超时
            query_timeout = timeout or self.send_receive_timeout
            
            # 批量执行查询
            result = await asyncio.wait_for(
                self._native_connection.execute_many(query, parameters),
                timeout=query_timeout
            )
            
            # 更新统计信息
            self.query_count += len(parameters)
            self.last_used = datetime.now()
            execution_time = (datetime.now() - start_time).total_seconds()
            
            logger.debug(f"ClickHouse批量查询执行完成，{len(parameters)}条记录，耗时: {execution_time:.3f}s")
            
            return result
            
        except asyncio.TimeoutError:
            self.mark_error()
            raise QueryTimeoutError(f"ClickHouse批量查询超时: {timeout}s")
            
        except Exception as e:
            self.mark_error()
            logger.error(f"ClickHouse批量查询执行失败: {e}")
            raise ClickHouseQueryError(f"批量查询执行失败: {e}")
            
        finally:
            if self.status == ConnectionStatus.BUSY:
                self.status = ConnectionStatus.IDLE
    
    async def ping(self) -> bool:
        """测试连接响应"""
        try:
            await self.execute_query("SELECT 1", timeout=1.0)
            return True
        except Exception:
            return False
    
    def get_connection_info(self) -> Dict[str, Any]:
        """获取连接信息"""
        return {
            "host": self.host,
            "port": self.port,
            "database": self.database,
            "username": self.username,
            "secure": self.secure,
            "compression": self.compression
        }


class ClickHousePool(ConnectionPool):
    """ClickHouse连接池实现"""
    
    def __init__(self,
                 connection_config: Dict[str, Any],
                 min_size: int = 1,
                 max_size: int = 10,
                 max_idle_time: int = 300,
                 health_check_interval: int = 30,
                 retry_attempts: int = 3,
                 retry_delay: float = 1.0):
        """
        初始化ClickHouse连接池
        
        Args:
            connection_config: 连接配置
            min_size: 最小连接数
            max_size: 最大连接数
            max_idle_time: 最大空闲时间(秒)
            health_check_interval: 健康检查间隔(秒)
            retry_attempts: 重试次数
            retry_delay: 重试延迟(秒)
        """
        super().__init__(
            connection_config, 
            min_size, 
            max_size, 
            max_idle_time, 
            health_check_interval
        )
        
        self.retry_attempts = retry_attempts
        self.retry_delay = retry_delay
        
        # ClickHouse池特定统计
        self.reconnection_count = 0
        self.health_check_failures = 0
        
        logger.info(f"ClickHouse连接池初始化: min={min_size}, max={max_size}")
    
    async def create_connection(self) -> ClickHouseConnection:
        """创建新的ClickHouse连接"""
        for attempt in range(self.retry_attempts):
            try:
                connection = ClickHouseConnection(self.connection_config)
                await connection.connect()
                return connection
                
            except Exception as e:
                logger.warning(f"创建ClickHouse连接失败 (尝试 {attempt + 1}/{self.retry_attempts}): {e}")
                
                if attempt < self.retry_attempts - 1:
                    await asyncio.sleep(self.retry_delay * (attempt + 1))
                else:
                    raise ClickHouseConnectionError(f"创建连接失败，已重试{self.retry_attempts}次: {e}")
    
    async def execute_query(self, 
                           query: str, 
                           parameters: Optional[Dict[str, Any]] = None,
                           timeout: float = 30.0) -> Any:
        """
        通过连接池执行查询
        
        Args:
            query: SQL查询语句
            parameters: 查询参数
            timeout: 超时时间
            
        Returns:
            查询结果
        """
        async with self.connection(timeout) as conn:
            result = await conn.execute_query(query, parameters, timeout)
            self.total_queries_executed += 1
            return result
    
    async def execute_many(self, 
                          query: str, 
                          parameters: List[Dict[str, Any]],
                          timeout: float = 60.0) -> Any:
        """
        通过连接池批量执行查询
        
        Args:
            query: SQL查询语句
            parameters: 批量查询参数
            timeout: 超时时间
            
        Returns:
            批量执行结果
        """
        async with self.connection(timeout) as conn:
            result = await conn.execute_many(query, parameters, timeout)
            self.total_queries_executed += len(parameters)
            return result
    
    async def _perform_health_check(self) -> None:
        """执行ClickHouse特定的健康检查"""
        async with self._lock:
            unhealthy_connections = []
            successful_checks = 0
            
            for conn in self._connections:
                if conn.status == ConnectionStatus.IDLE:
                    try:
                        if await conn.is_healthy():
                            successful_checks += 1
                        else:
                            unhealthy_connections.append(conn)
                            
                    except Exception as e:
                        logger.warning(f"ClickHouse健康检查异常: {e}")
                        unhealthy_connections.append(conn)
                        self.health_check_failures += 1
                    
                    # 检查空闲时间
                    if (conn.last_used and 
                        (datetime.now() - conn.last_used).seconds > self.max_idle_time):
                        unhealthy_connections.append(conn)
            
            # 移除不健康的连接
            for conn in unhealthy_connections:
                await self._remove_connection(conn)
                self.reconnection_count += 1
            
            # 确保最小连接数
            current_healthy = len(self._connections) - len(unhealthy_connections)
            needed = max(0, self.min_size - current_healthy)
            
            for _ in range(needed):
                if len(self._connections) < self.max_size:
                    try:
                        conn = await self._create_and_add_connection()
                        await self._idle_connections.put(conn)
                        
                    except Exception as e:
                        logger.error(f"健康检查时创建连接失败: {e}")
                        break
            
            logger.debug(f"ClickHouse健康检查完成: {successful_checks}个健康连接, "
                        f"移除{len(unhealthy_connections)}个不健康连接")
    
    def get_clickhouse_stats(self) -> Dict[str, Any]:
        """获取ClickHouse特定的统计信息"""
        base_stats = self.get_stats()
        clickhouse_stats = {
            "reconnection_count": self.reconnection_count,
            "health_check_failures": self.health_check_failures,
            "retry_attempts": self.retry_attempts,
            "retry_delay": self.retry_delay,
            "connection_info": self.connection_config
        }
        
        return {**base_stats, **clickhouse_stats}


class MockClickHouseClient:
    """Mock ClickHouse客户端，用于测试"""
    
    def __init__(self, **kwargs):
        """初始化Mock客户端"""
        self.config = kwargs
        self.connected = False
        
    async def connect(self) -> None:
        """模拟连接"""
        await asyncio.sleep(0.01)  # 模拟连接延迟
        self.connected = True
        
    async def disconnect(self) -> None:
        """模拟断开连接"""
        await asyncio.sleep(0.01)  # 模拟断开延迟
        self.connected = False
        
    async def execute(self, query: str, parameters: Dict[str, Any]) -> Any:
        """模拟执行查询"""
        if not self.connected:
            raise Exception("连接未建立")
        
        await asyncio.sleep(0.05)  # 模拟查询延迟
        
        # 模拟不同查询的结果
        if "SELECT 1" in query:
            return [(1,)]
        elif "SELECT" in query.upper():
            return [(1, "test", datetime.now())]
        else:
            return None
    
    async def execute_many(self, query: str, parameters: List[Dict[str, Any]]) -> Any:
        """模拟批量执行查询"""
        if not self.connected:
            raise Exception("连接未建立")
        
        await asyncio.sleep(0.1 * len(parameters))  # 模拟批量查询延迟
        return [None] * len(parameters)