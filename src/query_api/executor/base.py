"""
查询执行器基础抽象

定义查询执行器的统一接口、执行上下文和结果模型。
Epic 2 Story 2.4 实现。
"""

import asyncio
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union, AsyncIterator
from enum import Enum

from .exceptions import QueryTimeoutError, QueryCancelledError


class QueryStatus(str, Enum):
    """查询状态枚举"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class ResultFormat(str, Enum):
    """结果格式枚举"""
    JSON = "json"
    CSV = "csv"
    PARQUET = "parquet"
    ARROW = "arrow"


@dataclass
class ExecutionMetrics:
    """查询执行指标"""
    query_id: str
    start_time: float
    end_time: Optional[float] = None
    execution_time: Optional[float] = None
    rows_processed: int = 0
    bytes_processed: int = 0
    memory_usage: int = 0
    cpu_time: float = 0.0
    network_io: int = 0
    retry_count: int = 0
    error_count: int = 0
    
    def mark_completed(self):
        """标记查询完成"""
        self.end_time = time.time()
        self.execution_time = self.end_time - self.start_time
    
    def add_retry(self):
        """增加重试次数"""
        self.retry_count += 1
    
    def add_error(self):
        """增加错误次数"""
        self.error_count += 1


@dataclass
class ExecutionContext:
    """查询执行上下文"""
    query_id: str
    query: str
    parameters: Optional[Dict[str, Any]] = None
    datasource_name: str = ""
    timeout_seconds: Optional[float] = None
    max_retries: int = 0
    retry_delay: float = 1.0
    result_format: ResultFormat = ResultFormat.JSON
    streaming: bool = False
    chunk_size: int = 1000
    max_result_size: Optional[int] = None
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        if not self.query_id:
            self.query_id = str(uuid.uuid4())


@dataclass 
class QueryResult:
    """查询结果"""
    query_id: str
    status: QueryStatus
    data: Optional[Any] = None
    columns: Optional[List[str]] = None
    row_count: int = 0
    execution_time: float = 0.0
    metrics: Optional[ExecutionMetrics] = None
    error_message: Optional[str] = None
    error_code: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def is_success(self) -> bool:
        """是否成功"""
        return self.status == QueryStatus.COMPLETED
    
    @property 
    def is_failed(self) -> bool:
        """是否失败"""
        return self.status in [QueryStatus.FAILED, QueryStatus.TIMEOUT, QueryStatus.CANCELLED]


class QueryExecutor(ABC):
    """查询执行器抽象基类"""
    
    def __init__(self, name: str, config: Dict[str, Any]):
        self.name = name
        self.config = config
        self._running_queries: Dict[str, asyncio.Task] = {}
        
        # 配置参数
        self.default_timeout = config.get('default_timeout', 300.0)
        self.max_retries = config.get('max_retries', 3)
        self.retry_delay = config.get('retry_delay', 1.0)
        self.max_result_size = config.get('max_result_size', 100_000_000)  # 100MB
        self.chunk_size = config.get('chunk_size', 1000)
    
    @abstractmethod
    async def execute_query(self, context: ExecutionContext) -> QueryResult:
        """
        执行查询
        
        Args:
            context: 执行上下文
            
        Returns:
            查询结果
        """
        pass
    
    @abstractmethod
    async def execute_streaming_query(self, context: ExecutionContext) -> AsyncIterator[Any]:
        """
        执行流式查询
        
        Args:
            context: 执行上下文
            
        Yields:
            结果数据块
        """
        pass
    
    async def execute_with_timeout(self, context: ExecutionContext) -> QueryResult:
        """
        带超时控制的查询执行
        
        Args:
            context: 执行上下文
            
        Returns:
            查询结果
            
        Raises:
            QueryTimeoutError: 查询超时
            QueryCancelledError: 查询取消
        """
        timeout = context.timeout_seconds or self.default_timeout
        
        try:
            # 创建执行任务
            task = asyncio.create_task(self.execute_query(context))
            self._running_queries[context.query_id] = task
            
            # 等待完成或超时
            result = await asyncio.wait_for(task, timeout=timeout)
            return result
            
        except asyncio.TimeoutError:
            # 取消任务
            if context.query_id in self._running_queries:
                task = self._running_queries[context.query_id]
                task.cancel()
                
            raise QueryTimeoutError(
                f"查询超时 ({timeout}s)",
                timeout_seconds=timeout,
                query=context.query
            )
        except asyncio.CancelledError:
            raise QueryCancelledError("查询被取消", query_id=context.query_id)
        finally:
            # 清理任务引用
            self._running_queries.pop(context.query_id, None)
    
    async def cancel_query(self, query_id: str) -> bool:
        """
        取消查询
        
        Args:
            query_id: 查询ID
            
        Returns:
            是否成功取消
        """
        if query_id in self._running_queries:
            task = self._running_queries[query_id]
            task.cancel()
            return True
        return False
    
    async def execute_with_retry(self, context: ExecutionContext) -> QueryResult:
        """
        带重试机制的查询执行
        
        Args:
            context: 执行上下文
            
        Returns:
            查询结果
        """
        max_retries = context.max_retries or self.max_retries
        retry_delay = context.retry_delay or self.retry_delay
        
        last_error = None
        
        for attempt in range(max_retries + 1):
            try:
                result = await self.execute_with_timeout(context)
                return result
                
            except Exception as e:
                last_error = e
                
                # 如果是最后一次尝试，抛出异常
                if attempt == max_retries:
                    break
                
                # 等待重试
                if retry_delay > 0:
                    await asyncio.sleep(retry_delay * (2 ** attempt))  # 指数退避
        
        # 重试耗尽，抛出最后的错误
        raise last_error
    
    def get_running_queries(self) -> List[str]:
        """获取正在运行的查询ID列表"""
        return list(self._running_queries.keys())
    
    def get_query_count(self) -> int:
        """获取正在运行的查询数量"""
        return len(self._running_queries)
    
    @abstractmethod
    def get_supported_formats(self) -> List[ResultFormat]:
        """获取支持的结果格式"""
        pass
    
    @abstractmethod
    async def validate_query(self, query: str) -> bool:
        """
        验证查询语法
        
        Args:
            query: SQL查询语句
            
        Returns:
            是否有效
        """
        pass
    
    def create_metrics(self, query_id: str) -> ExecutionMetrics:
        """创建执行指标"""
        return ExecutionMetrics(
            query_id=query_id,
            start_time=time.time()
        )
    
    def create_result(self, query_id: str, status: QueryStatus, **kwargs) -> QueryResult:
        """创建查询结果"""
        return QueryResult(
            query_id=query_id,
            status=status,
            **kwargs
        )