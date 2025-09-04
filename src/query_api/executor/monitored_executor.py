"""
带监控功能的查询执行器包装器。

为现有查询执行器添加监控功能而不修改原有实现。
"""

import asyncio
import time
import logging
from typing import Any, Dict, List, Optional, Union, AsyncIterator
from dataclasses import dataclass

from .base import QueryExecutor, ExecutionContext, QueryResult, QueryStatus
from ..monitoring.collector import get_query_performance_collector, get_api_metrics_collector
from ..monitoring.decorators import monitor_query_execution


logger = logging.getLogger(__name__)


@dataclass
class MonitoredExecutionContext(ExecutionContext):
    """带监控的执行上下文。"""
    monitoring_enabled: bool = True
    monitor_query_id: Optional[str] = None


class MonitoredQueryExecutor:
    """带监控功能的查询执行器包装器。"""
    
    def __init__(
        self,
        wrapped_executor: QueryExecutor,
        database_type: str,
        enable_monitoring: bool = True
    ):
        """
        初始化监控查询执行器包装器。
        
        Args:
            wrapped_executor: 被包装的原始查询执行器
            database_type: 数据库类型
            enable_monitoring: 是否启用监控
        """
        self._wrapped_executor = wrapped_executor
        self.database_type = database_type
        self.enable_monitoring = enable_monitoring
        
        # 获取监控收集器
        if enable_monitoring:
            self._query_collector = get_query_performance_collector()
            self._api_collector = get_api_metrics_collector()
        else:
            self._query_collector = None
            self._api_collector = None
        
        logger.info(
            f"MonitoredQueryExecutor initialized: "
            f"type={database_type}, monitoring={enable_monitoring}"
        )
    
    async def execute(
        self,
        context: ExecutionContext,
        timeout: Optional[float] = None
    ) -> QueryResult:
        """
        执行查询。
        
        Args:
            context: 执行上下文
            timeout: 超时时间
            
        Returns:
            查询结果
        """
        if not self.enable_monitoring:
            return await self._wrapped_executor.execute(context, timeout)
        
        # 确定查询类型
        query_type = self._determine_query_type(context.query)
        
        # 使用监控器跟踪查询执行
        with self._query_collector.track_query_execution(
            database_type=self.database_type,
            query_type=query_type,
            query_id=context.query_id
        ) as monitor_context:
            
            try:
                # 执行查询
                result = await self._wrapped_executor.execute(context, timeout)
                
                # 记录结果行数到监控上下文
                if hasattr(result, 'rows') and result.rows:
                    monitor_context.result_rows = len(result.rows)
                elif hasattr(result, 'row_count') and result.row_count is not None:
                    monitor_context.result_rows = result.row_count
                
                return result
                
            except Exception as e:
                # 记录错误到监控上下文
                monitor_context.error = e
                raise
    
    async def execute_stream(
        self,
        context: ExecutionContext,
        chunk_size: int = 1000,
        timeout: Optional[float] = None
    ) -> AsyncIterator[List[Dict[str, Any]]]:
        """
        流式执行查询。
        
        Args:
            context: 执行上下文
            chunk_size: 数据块大小
            timeout: 超时时间
            
        Yields:
            数据块
        """
        if not self.enable_monitoring:
            async for chunk in self._wrapped_executor.execute_stream(
                context, chunk_size, timeout
            ):
                yield chunk
            return
        
        # 确定查询类型
        query_type = self._determine_query_type(context.query)
        
        # 使用监控器跟踪流式查询执行
        with self._query_collector.track_query_execution(
            database_type=self.database_type,
            query_type=f"{query_type}_stream",
            query_id=context.query_id
        ) as monitor_context:
            
            total_rows = 0
            
            try:
                # 流式执行查询
                async for chunk in self._wrapped_executor.execute_stream(
                    context, chunk_size, timeout
                ):
                    total_rows += len(chunk)
                    yield chunk
                
                # 记录总行数
                monitor_context.result_rows = total_rows
                
            except Exception as e:
                # 记录错误到监控上下文
                monitor_context.error = e
                raise
    
    async def cancel_query(self, query_id: str) -> bool:
        """
        取消查询。
        
        Args:
            query_id: 查询ID
            
        Returns:
            是否成功取消
        """
        success = await self._wrapped_executor.cancel_query(query_id)
        
        # 记录取消操作
        if self.enable_monitoring and self._api_collector:
            self._api_collector.record_api_request(
                endpoint="cancel_query",
                method="POST",
                status_code=200 if success else 500,
                processing_time=0.01  # 取消操作通常很快
            )
        
        return success
    
    async def get_query_status(self, query_id: str) -> Optional[QueryStatus]:
        """
        获取查询状态。
        
        Args:
            query_id: 查询ID
            
        Returns:
            查询状态
        """
        return await self._wrapped_executor.get_query_status(query_id)
    
    def _determine_query_type(self, query: str) -> str:
        """
        根据SQL语句确定查询类型。
        
        Args:
            query: SQL查询语句
            
        Returns:
            查询类型字符串
        """
        if not query:
            return "unknown"
        
        # 简化的查询类型识别
        query_upper = query.strip().upper()
        
        if query_upper.startswith('SELECT'):
            return "SELECT"
        elif query_upper.startswith('INSERT'):
            return "INSERT"
        elif query_upper.startswith('UPDATE'):
            return "UPDATE"
        elif query_upper.startswith('DELETE'):
            return "DELETE"
        elif query_upper.startswith('CREATE'):
            return "CREATE"
        elif query_upper.startswith('DROP'):
            return "DROP"
        elif query_upper.startswith('ALTER'):
            return "ALTER"
        elif query_upper.startswith('WITH'):
            return "CTE"
        else:
            return "OTHER"
    
    def get_executor_stats(self) -> Dict[str, Any]:
        """
        获取执行器统计信息。
        
        Returns:
            执行器统计信息
        """
        stats = {
            'database_type': self.database_type,
            'monitoring_enabled': self.enable_monitoring
        }
        
        # 获取原始执行器的统计信息（如果有）
        if hasattr(self._wrapped_executor, 'get_stats'):
            stats.update(self._wrapped_executor.get_stats())
        
        # 获取当前活跃查询信息
        if self.enable_monitoring and self._query_collector:
            stats.update({
                'active_queries': self._query_collector.get_active_queries_count(),
                'active_queries_info': self._query_collector.get_active_queries_info()
            })
        
        return stats
    
    # 代理其他属性和方法
    def __getattr__(self, name):
        """代理未定义的属性到被包装的执行器。"""
        return getattr(self._wrapped_executor, name)


def create_monitored_executor(
    executor_class: type,
    executor_kwargs: Dict[str, Any],
    database_type: str,
    enable_monitoring: bool = True
) -> MonitoredQueryExecutor:
    """
    创建带监控的查询执行器。
    
    Args:
        executor_class: 查询执行器类
        executor_kwargs: 执行器初始化参数
        database_type: 数据库类型
        enable_monitoring: 是否启用监控
        
    Returns:
        MonitoredQueryExecutor实例
    """
    # 创建原始执行器
    original_executor = executor_class(**executor_kwargs)
    
    # 包装为监控执行器
    monitored_executor = MonitoredQueryExecutor(
        wrapped_executor=original_executor,
        database_type=database_type,
        enable_monitoring=enable_monitoring
    )
    
    logger.info(f"Created monitored executor: {database_type}")
    
    return monitored_executor


# 方便的工厂函数
def create_monitored_clickhouse_executor(
    pool,
    enable_monitoring: bool = True,
    **executor_kwargs
) -> MonitoredQueryExecutor:
    """创建带监控的ClickHouse查询执行器。"""
    from .clickhouse import ClickHouseExecutor
    
    return create_monitored_executor(
        executor_class=ClickHouseExecutor,
        executor_kwargs={'pool': pool, **executor_kwargs},
        database_type="clickhouse",
        enable_monitoring=enable_monitoring
    )


def create_monitored_doris_executor(
    pool,
    enable_monitoring: bool = True,
    **executor_kwargs
) -> MonitoredQueryExecutor:
    """创建带监控的Doris查询执行器。"""
    from .doris import DorisExecutor
    
    return create_monitored_executor(
        executor_class=DorisExecutor,
        executor_kwargs={'pool': pool, **executor_kwargs},
        database_type="doris",
        enable_monitoring=enable_monitoring
    )