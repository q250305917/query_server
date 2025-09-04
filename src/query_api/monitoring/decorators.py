"""
监控装饰器。

提供用于监控方法调用、性能和错误的装饰器。
"""

import time
import functools
import asyncio
import logging
from typing import Callable, Any, Optional, Dict
from contextlib import asynccontextmanager

from .collector import (
    get_connection_pool_collector, 
    get_query_performance_collector,
    get_api_metrics_collector
)


logger = logging.getLogger(__name__)


def monitor_connection_pool_operation(
    pool_name: str,
    database_type: str,
    operation_type: str = "get_connection"
):
    """
    监控连接池操作的装饰器。
    
    Args:
        pool_name: 连接池名称
        database_type: 数据库类型
        operation_type: 操作类型
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            start_time = time.time()
            success = False
            
            try:
                result = await func(*args, **kwargs)
                success = True
                return result
            except Exception as e:
                logger.error(f"Connection pool operation failed: {e}")
                raise
            finally:
                wait_time = time.time() - start_time
                
                # 记录连接获取指标
                collector = get_connection_pool_collector()
                collector.record_connection_acquisition(
                    pool_name=pool_name,
                    database_type=database_type,
                    wait_time=wait_time,
                    success=success
                )
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            start_time = time.time()
            success = False
            
            try:
                result = func(*args, **kwargs)
                success = True
                return result
            except Exception as e:
                logger.error(f"Connection pool operation failed: {e}")
                raise
            finally:
                wait_time = time.time() - start_time
                
                # 记录连接获取指标
                collector = get_connection_pool_collector()
                collector.record_connection_acquisition(
                    pool_name=pool_name,
                    database_type=database_type,
                    wait_time=wait_time,
                    success=success
                )
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    
    return decorator


def monitor_query_execution(
    database_type: str,
    query_type: str = "unknown"
):
    """
    监控查询执行的装饰器。
    
    Args:
        database_type: 数据库类型
        query_type: 查询类型
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            collector = get_query_performance_collector()
            
            # 使用查询性能监控器跟踪执行
            with collector.track_query_execution(
                database_type=database_type,
                query_type=query_type
            ) as context:
                try:
                    result = await func(*args, **kwargs)
                    
                    # 如果结果包含行数信息，记录到上下文
                    if isinstance(result, dict) and 'rows' in result:
                        context.result_rows = len(result['rows'])
                    elif isinstance(result, (list, tuple)):
                        context.result_rows = len(result)
                    
                    return result
                except Exception as e:
                    context.error = e
                    raise
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            collector = get_query_performance_collector()
            
            # 使用查询性能监控器跟踪执行
            with collector.track_query_execution(
                database_type=database_type,
                query_type=query_type
            ) as context:
                try:
                    result = func(*args, **kwargs)
                    
                    # 如果结果包含行数信息，记录到上下文
                    if isinstance(result, dict) and 'rows' in result:
                        context.result_rows = len(result['rows'])
                    elif isinstance(result, (list, tuple)):
                        context.result_rows = len(result)
                    
                    return result
                except Exception as e:
                    context.error = e
                    raise
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    
    return decorator


class ConnectionPoolMonitor:
    """连接池状态监控器。"""
    
    def __init__(self, pool_name: str, database_type: str):
        """
        初始化监控器。
        
        Args:
            pool_name: 连接池名称
            database_type: 数据库类型
        """
        self.pool_name = pool_name
        self.database_type = database_type
        self.collector = get_connection_pool_collector()
    
    def update_pool_status(
        self,
        active_connections: int,
        idle_connections: int,
        max_connections: Optional[int] = None
    ) -> None:
        """
        更新连接池状态。
        
        Args:
            active_connections: 活跃连接数
            idle_connections: 空闲连接数
            max_connections: 最大连接数
        """
        self.collector.update_pool_status(
            pool_name=self.pool_name,
            database_type=self.database_type,
            active_connections=active_connections,
            idle_connections=idle_connections,
            max_connections=max_connections
        )
    
    @asynccontextmanager
    async def track_connection_acquisition(self):
        """跟踪连接获取操作的上下文管理器。"""
        start_time = time.time()
        success = False
        
        try:
            yield
            success = True
        except Exception as e:
            logger.error(f"Connection acquisition failed: {e}")
            raise
        finally:
            wait_time = time.time() - start_time
            self.collector.record_connection_acquisition(
                pool_name=self.pool_name,
                database_type=self.database_type,
                wait_time=wait_time,
                success=success
            )


def monitor_api_endpoint(
    endpoint: str,
    operation_type: str = "request"
):
    """
    监控API端点的装饰器。
    
    Args:
        endpoint: API端点名称
        operation_type: 操作类型
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            start_time = time.time()
            status_code = 200
            error_type = None
            
            try:
                result = await func(*args, **kwargs)
                
                # 从结果中提取状态码（如果有）
                if hasattr(result, 'status_code'):
                    status_code = result.status_code
                elif isinstance(result, dict) and 'status_code' in result:
                    status_code = result['status_code']
                
                return result
                
            except Exception as e:
                status_code = 500
                error_type = type(e).__name__
                logger.error(f"API endpoint {endpoint} failed: {e}")
                raise
            finally:
                processing_time = time.time() - start_time
                
                # 记录API指标
                collector = get_api_metrics_collector()
                collector.record_api_request(
                    endpoint=endpoint,
                    method=operation_type,
                    status_code=status_code,
                    processing_time=processing_time,
                    error_type=error_type
                )
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            start_time = time.time()
            status_code = 200
            error_type = None
            
            try:
                result = func(*args, **kwargs)
                
                # 从结果中提取状态码（如果有）
                if hasattr(result, 'status_code'):
                    status_code = result.status_code
                elif isinstance(result, dict) and 'status_code' in result:
                    status_code = result['status_code']
                
                return result
                
            except Exception as e:
                status_code = 500
                error_type = type(e).__name__
                logger.error(f"API endpoint {endpoint} failed: {e}")
                raise
            finally:
                processing_time = time.time() - start_time
                
                # 记录API指标
                collector = get_api_metrics_collector()
                collector.record_api_request(
                    endpoint=endpoint,
                    method=operation_type,
                    status_code=status_code,
                    processing_time=processing_time,
                    error_type=error_type
                )
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    
    return decorator