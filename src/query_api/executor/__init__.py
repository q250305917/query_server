"""
查询执行引擎模块

提供统一的查询执行接口，支持多数据源的异步查询执行、结果处理和性能监控。
Epic 2 Story 2.4 实现。
"""

from .base import QueryExecutor, QueryResult, ExecutionContext, ExecutionMetrics
from .clickhouse import ClickHouseQueryExecutor
from .doris import DorisQueryExecutor
from .factory import ExecutorFactory, ExecutorManager
from .exceptions import ExecutorError, QueryExecutionError, QueryTimeoutError, QueryCancelledError
from .formatter import ResultFormatter, JSONResultFormatter, CSVResultFormatter
from .stream import StreamingResult, ResultChunk

__all__ = [
    # 基础接口
    'QueryExecutor',
    'QueryResult',
    'ExecutionContext', 
    'ExecutionMetrics',
    
    # 具体执行器
    'ClickHouseQueryExecutor',
    'DorisQueryExecutor',
    
    # 工厂和管理
    'ExecutorFactory',
    'ExecutorManager',
    
    # 异常
    'ExecutorError',
    'QueryExecutionError', 
    'QueryTimeoutError',
    'QueryCancelledError',
    
    # 结果处理
    'ResultFormatter',
    'JSONResultFormatter',
    'CSVResultFormatter',
    'StreamingResult',
    'ResultChunk',
]

__version__ = "2.4.0"