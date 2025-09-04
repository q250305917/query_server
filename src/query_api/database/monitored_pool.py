"""
带监控功能的连接池包装器。

为现有连接池添加监控功能而不修改原有实现。
"""

import asyncio
import time
import logging
from typing import Any, Dict, Optional, AsyncContextManager
from contextlib import asynccontextmanager

from .base import ConnectionPool, DatabaseConnection
from ..monitoring.collector import get_connection_pool_collector
from ..monitoring.decorators import ConnectionPoolMonitor


logger = logging.getLogger(__name__)


class MonitoredConnectionPool:
    """带监控功能的连接池包装器。"""
    
    def __init__(
        self,
        wrapped_pool: ConnectionPool,
        pool_name: str,
        database_type: str,
        enable_monitoring: bool = True
    ):
        """
        初始化监控连接池包装器。
        
        Args:
            wrapped_pool: 被包装的原始连接池
            pool_name: 连接池名称
            database_type: 数据库类型
            enable_monitoring: 是否启用监控
        """
        self._wrapped_pool = wrapped_pool
        self.pool_name = pool_name
        self.database_type = database_type
        self.enable_monitoring = enable_monitoring
        
        # 初始化监控器
        if enable_monitoring:
            self._monitor = ConnectionPoolMonitor(pool_name, database_type)
            self._collector = get_connection_pool_collector()
        else:
            self._monitor = None
            self._collector = None
        
        logger.info(
            f"MonitoredConnectionPool initialized: "
            f"name={pool_name}, type={database_type}, monitoring={enable_monitoring}"
        )
    
    async def initialize(self) -> None:
        """初始化连接池。"""
        await self._wrapped_pool.initialize()
        
        # 初次更新监控指标
        if self.enable_monitoring:
            await self._update_pool_metrics()
    
    async def get_connection(self, timeout: float = 30.0) -> DatabaseConnection:
        """
        从连接池获取连接。
        
        Args:
            timeout: 获取连接超时时间
            
        Returns:
            数据库连接实例
        """
        if not self.enable_monitoring:
            return await self._wrapped_pool.get_connection(timeout)
        
        # 使用监控器跟踪连接获取
        async with self._monitor.track_connection_acquisition():
            connection = await self._wrapped_pool.get_connection(timeout)
            
            # 更新池状态指标
            await self._update_pool_metrics()
            
            return connection
    
    async def return_connection(self, connection: DatabaseConnection) -> None:
        """
        归还连接到连接池。
        
        Args:
            connection: 要归还的连接
        """
        await self._wrapped_pool.return_connection(connection)
        
        # 更新池状态指标
        if self.enable_monitoring:
            await self._update_pool_metrics()
    
    @asynccontextmanager
    async def connection(self, timeout: float = 30.0) -> AsyncContextManager[DatabaseConnection]:
        """
        连接上下文管理器。
        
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
        关闭连接池。
        
        Args:
            timeout: 关闭超时时间
        """
        await self._wrapped_pool.close(timeout)
        
        # 清零监控指标
        if self.enable_monitoring:
            self._collector.update_pool_status(
                pool_name=self.pool_name,
                database_type=self.database_type,
                active_connections=0,
                idle_connections=0,
                max_connections=0
            )
    
    async def _update_pool_metrics(self) -> None:
        """更新连接池监控指标。"""
        if not self.enable_monitoring:
            return
        
        try:
            # 获取连接池统计信息
            stats = self.get_pool_stats()
            
            # 更新监控指标
            self._collector.update_pool_status(
                pool_name=self.pool_name,
                database_type=self.database_type,
                active_connections=stats.get('active_connections', 0),
                idle_connections=stats.get('idle_connections', 0),
                max_connections=stats.get('max_connections')
            )
            
        except Exception as e:
            logger.warning(f"Failed to update pool metrics: {e}")
    
    def get_pool_stats(self) -> Dict[str, Any]:
        """
        获取连接池统计信息。
        
        Returns:
            连接池统计信息字典
        """
        # 获取基础统计信息
        stats = self._wrapped_pool.get_stats()
        
        # 添加监控相关信息
        if self.enable_monitoring:
            stats.update({
                'monitoring_enabled': True,
                'pool_name': self.pool_name,
                'database_type': self.database_type
            })
        
        return stats
    
    def is_closed(self) -> bool:
        """检查连接池是否已关闭。"""
        return self._wrapped_pool._closed
    
    # 代理其他属性和方法
    def __getattr__(self, name):
        """代理未定义的属性到被包装的连接池。"""
        return getattr(self._wrapped_pool, name)


def create_monitored_pool(
    pool_class: type,
    connection_config: Dict[str, Any],
    pool_name: str,
    database_type: str,
    enable_monitoring: bool = True,
    **pool_kwargs
) -> MonitoredConnectionPool:
    """
    创建带监控的连接池。
    
    Args:
        pool_class: 连接池类
        connection_config: 连接配置
        pool_name: 连接池名称
        database_type: 数据库类型
        enable_monitoring: 是否启用监控
        **pool_kwargs: 连接池额外参数
        
    Returns:
        MonitoredConnectionPool实例
    """
    # 创建原始连接池
    original_pool = pool_class(
        connection_config=connection_config,
        **pool_kwargs
    )
    
    # 包装为监控连接池
    monitored_pool = MonitoredConnectionPool(
        wrapped_pool=original_pool,
        pool_name=pool_name,
        database_type=database_type,
        enable_monitoring=enable_monitoring
    )
    
    logger.info(f"Created monitored pool: {pool_name} ({database_type})")
    
    return monitored_pool


# 方便的工厂函数
def create_monitored_clickhouse_pool(
    connection_config: Dict[str, Any],
    pool_name: str = "clickhouse_default",
    enable_monitoring: bool = True,
    **pool_kwargs
) -> MonitoredConnectionPool:
    """创建带监控的ClickHouse连接池。"""
    from .clickhouse import ClickHousePool
    
    return create_monitored_pool(
        pool_class=ClickHousePool,
        connection_config=connection_config,
        pool_name=pool_name,
        database_type="clickhouse",
        enable_monitoring=enable_monitoring,
        **pool_kwargs
    )


def create_monitored_mysql_pool(
    connection_config: Dict[str, Any],
    pool_name: str = "mysql_default",
    enable_monitoring: bool = True,
    **pool_kwargs
) -> MonitoredConnectionPool:
    """创建带监控的MySQL连接池。"""
    from .mysql import MySQLPool
    
    return create_monitored_pool(
        pool_class=MySQLPool,
        connection_config=connection_config,
        pool_name=pool_name,
        database_type="mysql",
        enable_monitoring=enable_monitoring,
        **pool_kwargs
    )