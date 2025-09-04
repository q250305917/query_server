"""
数据库连接工厂

提供统一的连接池创建和管理接口。
Epic 2 Story 2.2 & 2.3 实现。
"""

import logging
from typing import Dict, Any, Optional
from enum import Enum

from ..config.models import DataSourceType, DataSourceConfig
from .base import ConnectionPool
from .clickhouse import ClickHousePool
from .mysql import MySQLPool, DorisPool
from .exceptions import DatabaseError


logger = logging.getLogger(__name__)


class ConnectionFactory:
    """数据库连接工厂"""
    
    # 支持的数据库类型和对应的连接池类
    _POOL_CLASSES = {
        DataSourceType.CLICKHOUSE: ClickHousePool,
        DataSourceType.MYSQL: MySQLPool,
        DataSourceType.DORIS: DorisPool,
        # 其他数据库类型的连接池可以在后续Story中添加
        # DataSourceType.POSTGRESQL: PostgreSQLPool,
    }
    
    @classmethod
    def create_pool(cls, 
                   datasource_config: DataSourceConfig,
                   **pool_kwargs) -> ConnectionPool:
        """
        创建连接池
        
        Args:
            datasource_config: 数据源配置
            **pool_kwargs: 连接池额外参数
            
        Returns:
            连接池实例
            
        Raises:
            DatabaseError: 不支持的数据库类型或创建失败
        """
        if datasource_config.type not in cls._POOL_CLASSES:
            raise DatabaseError(f"不支持的数据库类型: {datasource_config.type}")
        
        # 构建连接配置
        connection_config = cls._build_connection_config(datasource_config)
        
        # 获取连接池类
        pool_class = cls._POOL_CLASSES[datasource_config.type]
        
        # 合并池配置参数
        pool_config = {
            'min_size': datasource_config.pool.min_size,
            'max_size': datasource_config.pool.max_size,
            'max_idle_time': datasource_config.pool.max_idle_time,
            'health_check_interval': datasource_config.pool.health_check_interval,
            **pool_kwargs
        }
        
        # 添加类型特定的配置
        if datasource_config.type == DataSourceType.CLICKHOUSE:
            pool_config.update({
                'retry_attempts': datasource_config.pool.retry_attempts,
                'retry_delay': datasource_config.pool.retry_delay,
            })
        elif datasource_config.type in [DataSourceType.MYSQL, DataSourceType.DORIS]:
            pool_config.update({
                'retry_attempts': datasource_config.pool.retry_attempts,
                'retry_delay': datasource_config.pool.retry_delay,
                'health_check_enabled': datasource_config.pool.health_check_enabled,
                'health_check_query': datasource_config.pool.health_check_query,
            })
        
        try:
            # 创建连接池实例  
            config_dict = {
                'connection': connection_config,
                'pool': pool_config
            }
            pool = pool_class(datasource_config.name, config_dict)
            
            logger.info(f"创建{datasource_config.type.value}连接池: {datasource_config.name}")
            return pool
            
        except Exception as e:
            logger.error(f"创建连接池失败 [{datasource_config.name}]: {e}")
            raise DatabaseError(f"创建连接池失败: {e}")
    
    @classmethod
    def _build_connection_config(cls, datasource_config: DataSourceConfig) -> Dict[str, Any]:
        """构建连接配置字典"""
        config = {
            'host': datasource_config.connection.host,
            'port': datasource_config.connection.port,
            'database': datasource_config.connection.database,
            'username': datasource_config.connection.username,
            'password': datasource_config.connection.password.get_secret_value(),
            'charset': datasource_config.connection.charset,
            'timezone': datasource_config.connection.timezone,
            'connect_timeout': datasource_config.pool.connect_timeout,
            'send_receive_timeout': datasource_config.pool.query_timeout,
        }
        
        # 添加SSL配置
        if datasource_config.connection.ssl and datasource_config.connection.ssl.enabled:
            config.update({
                'secure': True,
                'ssl_cert': datasource_config.connection.ssl.cert_file,
                'ssl_key': datasource_config.connection.ssl.key_file,
                'ssl_ca': datasource_config.connection.ssl.ca_file,
            })
        else:
            config['secure'] = False
        
        # 添加额外的连接参数
        config.update(datasource_config.connection.extra_params)
        
        # 添加方言特定选项
        config.update(datasource_config.dialect_options)
        
        return config
    
    @classmethod
    def get_supported_types(cls) -> list[DataSourceType]:
        """获取支持的数据库类型"""
        return list(cls._POOL_CLASSES.keys())
    
    @classmethod
    def is_supported(cls, datasource_type: DataSourceType) -> bool:
        """检查是否支持指定的数据库类型"""
        return datasource_type in cls._POOL_CLASSES
    
    @classmethod
    def register_pool_class(cls, 
                           datasource_type: DataSourceType, 
                           pool_class: type) -> None:
        """
        注册新的连接池类
        
        Args:
            datasource_type: 数据源类型
            pool_class: 连接池类
        """
        if not issubclass(pool_class, ConnectionPool):
            raise ValueError("连接池类必须继承自ConnectionPool")
        
        cls._POOL_CLASSES[datasource_type] = pool_class
        logger.info(f"注册连接池类: {datasource_type.value} -> {pool_class.__name__}")


class PoolManager:
    """连接池管理器"""
    
    def __init__(self):
        """初始化连接池管理器"""
        self._pools: Dict[str, ConnectionPool] = {}
        self._pool_configs: Dict[str, DataSourceConfig] = {}
    
    async def create_pool(self, 
                         name: str, 
                         datasource_config: DataSourceConfig,
                         **pool_kwargs) -> ConnectionPool:
        """
        创建并管理连接池
        
        Args:
            name: 连接池名称
            datasource_config: 数据源配置
            **pool_kwargs: 连接池额外参数
            
        Returns:
            连接池实例
        """
        if name in self._pools:
            logger.warning(f"连接池已存在，将关闭旧连接池: {name}")
            await self.close_pool(name)
        
        # 创建连接池
        pool = ConnectionFactory.create_pool(datasource_config, **pool_kwargs)
        
        # 初始化连接池
        await pool.initialize()
        
        # 保存引用
        self._pools[name] = pool
        self._pool_configs[name] = datasource_config
        
        logger.info(f"连接池已创建并初始化: {name}")
        return pool
    
    def get_pool(self, name: str) -> Optional[ConnectionPool]:
        """获取连接池"""
        return self._pools.get(name)
    
    async def close_pool(self, name: str) -> bool:
        """
        关闭指定连接池
        
        Args:
            name: 连接池名称
            
        Returns:
            是否成功关闭
        """
        if name not in self._pools:
            return False
        
        try:
            pool = self._pools.pop(name)
            self._pool_configs.pop(name, None)
            
            await pool.close()
            logger.info(f"连接池已关闭: {name}")
            return True
            
        except Exception as e:
            logger.error(f"关闭连接池失败 [{name}]: {e}")
            return False
    
    async def close_all(self) -> None:
        """关闭所有连接池"""
        pool_names = list(self._pools.keys())
        
        for name in pool_names:
            await self.close_pool(name)
        
        logger.info(f"所有连接池已关闭: {len(pool_names)}个")
    
    def list_pools(self) -> Dict[str, Dict[str, Any]]:
        """列出所有连接池及其状态"""
        result = {}
        
        for name, pool in self._pools.items():
            config = self._pool_configs.get(name)
            result[name] = {
                'type': config.type.value if config else 'unknown',
                'status': pool.get_stats(),
                'config': {
                    'host': config.connection.host if config else 'unknown',
                    'database': config.connection.database if config else 'unknown',
                    'enabled': config.enabled if config else False,
                }
            }
        
        return result
    
    def get_stats(self) -> Dict[str, Any]:
        """获取管理器统计信息"""
        return {
            'total_pools': len(self._pools),
            'pool_names': list(self._pools.keys()),
            'supported_types': [t.value for t in ConnectionFactory.get_supported_types()],
        }