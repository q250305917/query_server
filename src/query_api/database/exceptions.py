"""
数据库连接相关异常

定义数据库连接、连接池和查询执行相关的异常类型。
Epic 2 Story 2.2 & 2.3 实现。
"""

from ..exceptions import QueryAPIException


class DatabaseError(QueryAPIException):
    """数据库操作基础异常"""
    pass


class ConnectionError(DatabaseError):
    """数据库连接异常"""
    pass


class ConnectionTimeoutError(ConnectionError):
    """连接超时异常"""
    pass


class PoolError(DatabaseError):
    """连接池相关异常"""
    pass


class PoolExhaustedError(PoolError):
    """连接池耗尽异常"""
    pass


class PoolClosedError(PoolError):
    """连接池已关闭异常"""
    pass


class QueryError(DatabaseError):
    """查询执行异常"""
    pass


class QueryTimeoutError(QueryError):
    """查询超时异常"""
    pass


class ClickHouseError(DatabaseError):
    """ClickHouse特定异常"""
    pass


class ClickHouseConnectionError(ClickHouseError, ConnectionError):
    """ClickHouse连接异常"""
    pass


class ClickHouseQueryError(ClickHouseError, QueryError):
    """ClickHouse查询异常"""
    pass


class MySQLError(DatabaseError):
    """MySQL特定异常"""
    pass


class MySQLConnectionError(MySQLError, ConnectionError):
    """MySQL连接异常"""
    pass


class MySQLQueryError(MySQLError, QueryError):
    """MySQL查询异常"""
    pass


class DorisError(MySQLError):
    """Doris特定异常"""
    pass


class DorisConnectionError(DorisError, ConnectionError):
    """Doris连接异常"""
    pass


class DorisQueryError(DorisError, QueryError):
    """Doris查询异常"""
    pass


class HealthCheckError(DatabaseError):
    """健康检查异常"""
    pass