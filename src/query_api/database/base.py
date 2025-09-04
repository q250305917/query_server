"""
数据库连接基础抽象

定义数据库连接和连接池的基础接口。
Epic 2 Story 2.2 实现。
"""

import asyncio
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, AsyncContextManager, Tuple
from datetime import datetime
from enum import Enum
from contextlib import asynccontextmanager

from .exceptions import PoolClosedError, PoolExhaustedError


class ConnectionStatus(str, Enum):
    """连接状态枚举"""
    IDLE = "idle"           # 空闲
    BUSY = "busy"           # 忙碌  
    CLOSED = "closed"       # 已关闭
    ERROR = "error"         # 错误状态


class DatabaseConnection(ABC):
    """数据库连接基础抽象类"""
    
    def __init__(self, connection_config: Dict[str, Any]):
        """
        初始化数据库连接
        
        Args:
            connection_config: 连接配置字典
        """
        self.config = connection_config
        self.status = ConnectionStatus.CLOSED
        self.created_at = datetime.now()
        self.last_used = None
        self.query_count = 0
        self.error_count = 0
        self._connection = None
        
    @abstractmethod
    async def connect(self) -> None:
        """建立数据库连接"""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """关闭数据库连接"""
        pass
    
    @abstractmethod
    async def is_healthy(self) -> bool:
        """检查连接是否健康"""
        pass
    
    @abstractmethod
    async def execute_query(self, query: str, parameters: Optional[Dict[str, Any]] = None) -> Any:
        """
        执行查询
        
        Args:
            query: SQL查询语句
            parameters: 查询参数
            
        Returns:
            查询结果
        """
        pass
    
    @abstractmethod
    async def execute_many(self, query: str, parameters: List[Dict[str, Any]]) -> Any:
        """
        批量执行查询
        
        Args:
            query: SQL查询语句
            parameters: 批量查询参数
            
        Returns:
            批量执行结果
        """
        pass
    
    def get_stats(self) -> Dict[str, Any]:
        """获取连接统计信息"""
        return {
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "last_used": self.last_used.isoformat() if self.last_used else None,
            "query_count": self.query_count,
            "error_count": self.error_count,
            "uptime": (datetime.now() - self.created_at).total_seconds()
        }
    
    def mark_used(self) -> None:
        """标记连接已使用"""
        self.last_used = datetime.now()
        self.query_count += 1
    
    def mark_error(self) -> None:
        """标记连接出错"""
        self.error_count += 1
        self.status = ConnectionStatus.ERROR


class ConnectionPool(ABC):
    """连接池基础抽象类"""
    
    def __init__(self, 
                 connection_config: Dict[str, Any],
                 min_size: int = 1,
                 max_size: int = 10,
                 max_idle_time: int = 300,
                 health_check_interval: int = 30):
        """
        初始化连接池
        
        Args:
            connection_config: 连接配置
            min_size: 最小连接数
            max_size: 最大连接数  
            max_idle_time: 最大空闲时间(秒)
            health_check_interval: 健康检查间隔(秒)
        """
        self.connection_config = connection_config
        self.min_size = min_size
        self.max_size = max_size
        self.max_idle_time = max_idle_time
        self.health_check_interval = health_check_interval
        
        # 连接池状态
        self._connections: List[DatabaseConnection] = []
        self._idle_connections = asyncio.Queue()
        self._lock = asyncio.Lock()
        self._closed = False
        self._health_check_task: Optional[asyncio.Task] = None
        
        # 统计信息
        self.created_at = datetime.now()
        self.total_connections_created = 0
        self.total_connections_closed = 0
        self.total_queries_executed = 0
        self.total_errors = 0
    
    @abstractmethod
    async def create_connection(self) -> DatabaseConnection:
        """创建新连接"""
        pass
    
    async def initialize(self) -> None:
        """初始化连接池"""
        async with self._lock:
            if self._closed:
                raise PoolClosedError("连接池已关闭")
            
            # 创建最小连接数
            for _ in range(self.min_size):
                conn = await self._create_and_add_connection()
                await self._idle_connections.put(conn)
            
            # 启动健康检查任务
            self._health_check_task = asyncio.create_task(self._health_check_loop())
    
    async def get_connection(self, timeout: float = 30.0) -> DatabaseConnection:
        """
        从连接池获取连接
        
        Args:
            timeout: 获取连接超时时间
            
        Returns:
            数据库连接实例
        """
        if self._closed:
            raise PoolClosedError("连接池已关闭")
        
        try:
            # 尝试从空闲连接获取
            conn = await asyncio.wait_for(
                self._idle_connections.get(),
                timeout=timeout
            )
            
            # 检查连接健康状态
            if not await conn.is_healthy():
                await self._remove_connection(conn)
                return await self.get_connection(timeout)
            
            conn.status = ConnectionStatus.BUSY
            return conn
            
        except asyncio.TimeoutError:
            # 超时，尝试创建新连接
            async with self._lock:
                if len(self._connections) < self.max_size:
                    conn = await self._create_and_add_connection()
                    conn.status = ConnectionStatus.BUSY
                    return conn
                else:
                    raise PoolExhaustedError("连接池已耗尽，无法获取新连接")
    
    async def return_connection(self, connection: DatabaseConnection) -> None:
        """
        归还连接到连接池
        
        Args:
            connection: 要归还的连接
        """
        if self._closed:
            await connection.disconnect()
            return
        
        # 检查连接状态
        if connection.status == ConnectionStatus.ERROR:
            await self._remove_connection(connection)
            return
        
        # 检查连接健康状态
        if not await connection.is_healthy():
            await self._remove_connection(connection)
            return
        
        # 归还到空闲连接队列
        connection.status = ConnectionStatus.IDLE
        await self._idle_connections.put(connection)
    
    @asynccontextmanager
    async def connection(self, timeout: float = 30.0) -> AsyncContextManager[DatabaseConnection]:
        """
        连接上下文管理器
        
        Args:
            timeout: 获取连接超时时间
            
        Yields:
            数据库连接实例
        """
        conn = await self.get_connection(timeout)
        try:
            yield conn
        finally:
            await self.return_connection(conn)
    
    async def close(self, timeout: float = 30.0) -> None:
        """
        关闭连接池
        
        Args:
            timeout: 关闭超时时间
        """
        async with self._lock:
            if self._closed:
                return
            
            self._closed = True
            
            # 停止健康检查
            if self._health_check_task:
                self._health_check_task.cancel()
                try:
                    await self._health_check_task
                except asyncio.CancelledError:
                    pass
            
            # 关闭所有连接
            close_tasks = []
            for conn in self._connections:
                close_tasks.append(conn.disconnect())
            
            if close_tasks:
                try:
                    await asyncio.wait_for(
                        asyncio.gather(*close_tasks, return_exceptions=True),
                        timeout=timeout
                    )
                except asyncio.TimeoutError:
                    pass
            
            self._connections.clear()
            
            # 清空空闲连接队列
            while not self._idle_connections.empty():
                try:
                    self._idle_connections.get_nowait()
                except asyncio.QueueEmpty:
                    break
    
    async def _create_and_add_connection(self) -> DatabaseConnection:
        """创建并添加新连接"""
        conn = await self.create_connection()
        await conn.connect()
        self._connections.append(conn)
        self.total_connections_created += 1
        return conn
    
    async def _remove_connection(self, connection: DatabaseConnection) -> None:
        """移除连接"""
        if connection in self._connections:
            self._connections.remove(connection)
            self.total_connections_closed += 1
        
        try:
            await connection.disconnect()
        except Exception:
            pass
    
    async def _health_check_loop(self) -> None:
        """健康检查循环"""
        while not self._closed:
            try:
                await asyncio.sleep(self.health_check_interval)
                await self._perform_health_check()
            except asyncio.CancelledError:
                break
            except Exception:
                pass
    
    async def _perform_health_check(self) -> None:
        """执行健康检查"""
        async with self._lock:
            unhealthy_connections = []
            
            for conn in self._connections:
                if conn.status == ConnectionStatus.IDLE:
                    if not await conn.is_healthy():
                        unhealthy_connections.append(conn)
                    elif (conn.last_used and 
                          (datetime.now() - conn.last_used).seconds > self.max_idle_time):
                        # 空闲时间过长，关闭连接
                        unhealthy_connections.append(conn)
            
            # 移除不健康的连接
            for conn in unhealthy_connections:
                await self._remove_connection(conn)
            
            # 确保最小连接数
            current_idle = len([c for c in self._connections if c.status == ConnectionStatus.IDLE])
            needed = self.min_size - current_idle
            
            for _ in range(max(0, needed)):
                if len(self._connections) < self.max_size:
                    try:
                        conn = await self._create_and_add_connection()
                        await self._idle_connections.put(conn)
                    except Exception:
                        break
    
    def get_stats(self) -> Dict[str, Any]:
        """获取连接池统计信息"""
        idle_count = len([c for c in self._connections if c.status == ConnectionStatus.IDLE])
        busy_count = len([c for c in self._connections if c.status == ConnectionStatus.BUSY])
        error_count = len([c for c in self._connections if c.status == ConnectionStatus.ERROR])
        
        return {
            "total_connections": len(self._connections),
            "idle_connections": idle_count,
            "busy_connections": busy_count,
            "error_connections": error_count,
            "min_size": self.min_size,
            "max_size": self.max_size,
            "total_created": self.total_connections_created,
            "total_closed": self.total_connections_closed,
            "total_queries": self.total_queries_executed,
            "total_errors": self.total_errors,
            "uptime": (datetime.now() - self.created_at).total_seconds(),
            "is_closed": self._closed
        }