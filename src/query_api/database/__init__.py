"""
数据库连接管理模块

提供数据库连接池、连接抽象和数据库操作接口。
Epic 2 Story 2.2 & 2.3 实现。
"""

from .base import DatabaseConnection, ConnectionPool
from .clickhouse import ClickHouseConnection, ClickHousePool
from .mysql import MySQLConnection, MySQLPool, DorisConnection, DorisPool
from .exceptions import DatabaseError, ConnectionError, PoolExhaustedError, QueryError
from .factory import ConnectionFactory, PoolManager

__all__ = [
    # 基础接口
    'DatabaseConnection',
    'ConnectionPool',
    
    # ClickHouse实现
    'ClickHouseConnection',
    'ClickHousePool',
    
    # MySQL/Doris实现
    'MySQLConnection',
    'MySQLPool',
    'DorisConnection',
    'DorisPool',
    
    # 异常
    'DatabaseError',
    'ConnectionError',
    'PoolExhaustedError',
    'QueryError',
    
    # 工厂
    'ConnectionFactory',
    'PoolManager',
]

__version__ = "2.3.0"