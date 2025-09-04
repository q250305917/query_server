"""
查询执行器相关异常

定义查询执行、超时控制和结果处理相关的异常类型。
Epic 2 Story 2.4 实现。
"""

from ..exceptions import QueryAPIException


class ExecutorError(QueryAPIException):
    """查询执行器基础异常"""
    pass


class QueryExecutionError(ExecutorError):
    """查询执行异常"""
    
    def __init__(self, message: str, query: str = None, datasource: str = None, original_error: Exception = None):
        super().__init__(message)
        self.query = query
        self.datasource = datasource
        self.original_error = original_error


class QueryTimeoutError(ExecutorError):
    """查询超时异常"""
    
    def __init__(self, message: str, timeout_seconds: float, query: str = None):
        super().__init__(message)
        self.timeout_seconds = timeout_seconds
        self.query = query


class QueryCancelledError(ExecutorError):
    """查询取消异常"""
    
    def __init__(self, message: str = "查询被取消", query_id: str = None):
        super().__init__(message)
        self.query_id = query_id


class ResultProcessingError(ExecutorError):
    """结果处理异常"""
    
    def __init__(self, message: str, format_type: str = None, original_error: Exception = None):
        super().__init__(message)
        self.format_type = format_type
        self.original_error = original_error


class StreamingError(ExecutorError):
    """流式处理异常"""
    
    def __init__(self, message: str, chunk_index: int = None, original_error: Exception = None):
        super().__init__(message)
        self.chunk_index = chunk_index
        self.original_error = original_error


class ExecutorConfigurationError(ExecutorError):
    """执行器配置异常"""
    pass


class RetryExhaustedError(ExecutorError):
    """重试次数耗尽异常"""
    
    def __init__(self, message: str, retry_count: int, original_errors: list = None):
        super().__init__(message)
        self.retry_count = retry_count
        self.original_errors = original_errors or []