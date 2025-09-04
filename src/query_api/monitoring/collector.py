"""
专用指标收集器。

提供连接池、查询性能和API业务逻辑的专门监控收集器。
"""

import time
import logging
from typing import Dict, Any, Optional, List
from contextlib import contextmanager
import threading
from dataclasses import dataclass

from .metrics import get_metrics_registry, MetricsRegistry


logger = logging.getLogger(__name__)


@dataclass
class QueryExecutionContext:
    """查询执行上下文信息。"""
    database_type: str
    query_type: str
    start_time: float
    connection_wait_time: Optional[float] = None
    result_rows: Optional[int] = None
    error: Optional[Exception] = None


class ConnectionPoolCollector:
    """数据库连接池监控收集器。"""
    
    def __init__(self, metrics_registry: Optional[MetricsRegistry] = None):
        """
        初始化连接池收集器。
        
        Args:
            metrics_registry: 指标注册中心
        """
        self.metrics_registry = metrics_registry or get_metrics_registry()
        self._lock = threading.RLock()
        self._pool_stats: Dict[str, Dict[str, Any]] = {}
        
        logger.info("连接池监控收集器已初始化")
    
    def update_pool_status(
        self,
        pool_name: str,
        database_type: str,
        active_connections: int,
        idle_connections: int,
        max_connections: Optional[int] = None
    ) -> None:
        """
        更新连接池状态指标。
        
        Args:
            pool_name: 连接池名称
            database_type: 数据库类型
            active_connections: 活跃连接数
            idle_connections: 空闲连接数
            max_connections: 最大连接数
        """
        with self._lock:
            # 记录指标
            self.metrics_registry.update_connection_pool_metrics(
                pool_name=pool_name,
                database_type=database_type,
                active_connections=active_connections,
                idle_connections=idle_connections
            )
            
            # 存储统计信息
            pool_key = f"{database_type}:{pool_name}"
            self._pool_stats[pool_key] = {
                "database_type": database_type,
                "active_connections": active_connections,
                "idle_connections": idle_connections,
                "total_connections": active_connections + idle_connections,
                "max_connections": max_connections,
                "updated_at": time.time()
            }
            
            # 记录详细日志
            logger.debug(
                f"Pool {pool_name} ({database_type}): "
                f"active={active_connections}, idle={idle_connections}"
            )
    
    def record_connection_acquisition(
        self,
        pool_name: str,
        database_type: str,
        wait_time: float,
        success: bool = True
    ) -> None:
        """
        记录连接获取操作。
        
        Args:
            pool_name: 连接池名称
            database_type: 数据库类型
            wait_time: 等待时间（秒）
            success: 是否成功获取连接
        """
        # 记录等待时间
        self.metrics_registry.record_connection_wait_time(
            pool_name=pool_name,
            database_type=database_type,
            wait_time=wait_time
        )
        
        # 如果获取连接失败，记录错误
        if not success:
            self.metrics_registry.record_error(
                error_type="connection_acquisition_failed",
                component="connection_pool"
            )
            
            logger.warning(
                f"Failed to acquire connection from pool {pool_name} "
                f"after {wait_time:.3f}s"
            )
    
    def get_pool_statistics(self) -> Dict[str, Dict[str, Any]]:
        """
        获取所有连接池的统计信息。
        
        Returns:
            连接池统计信息字典
        """
        with self._lock:
            return self._pool_stats.copy()


class QueryPerformanceCollector:
    """查询性能监控收集器。"""
    
    def __init__(self, metrics_registry: Optional[MetricsRegistry] = None):
        """
        初始化查询性能收集器。
        
        Args:
            metrics_registry: 指标注册中心
        """
        self.metrics_registry = metrics_registry or get_metrics_registry()
        self._lock = threading.RLock()
        self._active_queries: Dict[str, QueryExecutionContext] = {}
        
        logger.info("查询性能监控收集器已初始化")
    
    @contextmanager
    def track_query_execution(
        self,
        database_type: str,
        query_type: str,
        query_id: Optional[str] = None
    ):
        """
        查询执行跟踪上下文管理器。
        
        Args:
            database_type: 数据库类型
            query_type: 查询类型
            query_id: 查询ID（用于跟踪）
            
        Yields:
            QueryExecutionContext: 查询执行上下文
        """
        # 生成查询ID
        if query_id is None:
            query_id = f"{database_type}_{query_type}_{int(time.time() * 1000000)}"
        
        # 创建执行上下文
        context = QueryExecutionContext(
            database_type=database_type,
            query_type=query_type,
            start_time=time.time()
        )
        
        with self._lock:
            self._active_queries[query_id] = context
        
        try:
            yield context
            
            # 成功执行
            status = "success"
            
        except Exception as e:
            # 执行失败
            context.error = e
            status = "error"
            
            # 记录错误
            self.metrics_registry.record_error(
                error_type="query_execution_failed",
                component="query_executor"
            )
            
            logger.error(f"Query execution failed: {e}")
            raise
            
        finally:
            # 清理活跃查询记录
            with self._lock:
                self._active_queries.pop(query_id, None)
            
            # 计算执行时间
            duration = time.time() - context.start_time
            
            # 记录查询指标
            self.metrics_registry.record_query_execution(
                database_type=database_type,
                query_type=query_type,
                status=status,
                duration=duration,
                result_rows=context.result_rows
            )
            
            logger.debug(
                f"Query {query_type} on {database_type} completed: "
                f"status={status}, duration={duration:.3f}s, "
                f"rows={context.result_rows or 0}"
            )
    
    def record_query_result(self, query_id: str, result_rows: int) -> None:
        """
        记录查询结果行数。
        
        Args:
            query_id: 查询ID
            result_rows: 结果行数
        """
        with self._lock:
            if query_id in self._active_queries:
                self._active_queries[query_id].result_rows = result_rows
    
    def record_connection_wait(self, query_id: str, wait_time: float) -> None:
        """
        记录连接等待时间。
        
        Args:
            query_id: 查询ID
            wait_time: 等待时间（秒）
        """
        with self._lock:
            if query_id in self._active_queries:
                self._active_queries[query_id].connection_wait_time = wait_time
    
    def get_active_queries_count(self) -> int:
        """
        获取当前活跃查询数量。
        
        Returns:
            活跃查询数量
        """
        with self._lock:
            return len(self._active_queries)
    
    def get_active_queries_info(self) -> List[Dict[str, Any]]:
        """
        获取当前活跃查询信息。
        
        Returns:
            活跃查询信息列表
        """
        with self._lock:
            queries_info = []
            current_time = time.time()
            
            for query_id, context in self._active_queries.items():
                queries_info.append({
                    "query_id": query_id,
                    "database_type": context.database_type,
                    "query_type": context.query_type,
                    "duration": current_time - context.start_time,
                    "connection_wait_time": context.connection_wait_time
                })
            
            return queries_info


class APIMetricsCollector:
    """API业务指标收集器。"""
    
    def __init__(self, metrics_registry: Optional[MetricsRegistry] = None):
        """
        初始化API指标收集器。
        
        Args:
            metrics_registry: 指标注册中心
        """
        self.metrics_registry = metrics_registry or get_metrics_registry()
        self._lock = threading.RLock()
        self._api_stats: Dict[str, Any] = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "validation_errors": 0,
            "authentication_errors": 0
        }
        
        logger.info("API业务指标收集器已初始化")
    
    def record_api_request(
        self,
        endpoint: str,
        method: str,
        status_code: int,
        processing_time: float,
        error_type: Optional[str] = None
    ) -> None:
        """
        记录API请求业务指标。
        
        Args:
            endpoint: API端点
            method: HTTP方法
            status_code: HTTP状态码
            processing_time: 处理时间（秒）
            error_type: 错误类型（如果有错误）
        """
        with self._lock:
            self._api_stats["total_requests"] += 1
            
            if 200 <= status_code < 400:
                self._api_stats["successful_requests"] += 1
            else:
                self._api_stats["failed_requests"] += 1
                
                # 分类错误类型
                if status_code == 422:
                    self._api_stats["validation_errors"] += 1
                elif status_code in (401, 403):
                    self._api_stats["authentication_errors"] += 1
                
                # 记录错误到指标系统
                if error_type:
                    self.metrics_registry.record_error(
                        error_type=error_type,
                        component="api_endpoint"
                    )
    
    def record_query_operation(
        self,
        operation_type: str,  # 'dryrun', 'validate', 'execute'
        database_dialect: str,
        success: bool,
        processing_time: float,
        error_type: Optional[str] = None
    ) -> None:
        """
        记录查询操作业务指标。
        
        Args:
            operation_type: 操作类型
            database_dialect: 数据库方言
            success: 是否成功
            processing_time: 处理时间（秒）
            error_type: 错误类型（如果失败）
        """
        # 这里可以扩展自定义业务指标
        # 例如：各种操作类型的成功率、响应时间等
        pass
    
    def get_api_statistics(self) -> Dict[str, Any]:
        """
        获取API统计信息。
        
        Returns:
            API统计信息字典
        """
        with self._lock:
            return self._api_stats.copy()


# 全局收集器实例
_global_collectors: Dict[str, Any] = {}
_collectors_lock = threading.Lock()


def get_connection_pool_collector() -> ConnectionPoolCollector:
    """获取全局连接池收集器实例。"""
    with _collectors_lock:
        if "connection_pool" not in _global_collectors:
            _global_collectors["connection_pool"] = ConnectionPoolCollector()
        return _global_collectors["connection_pool"]


def get_query_performance_collector() -> QueryPerformanceCollector:
    """获取全局查询性能收集器实例。"""
    with _collectors_lock:
        if "query_performance" not in _global_collectors:
            _global_collectors["query_performance"] = QueryPerformanceCollector()
        return _global_collectors["query_performance"]


def get_api_metrics_collector() -> APIMetricsCollector:
    """获取全局API指标收集器实例。"""
    with _collectors_lock:
        if "api_metrics" not in _global_collectors:
            _global_collectors["api_metrics"] = APIMetricsCollector()
        return _global_collectors["api_metrics"]