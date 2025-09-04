"""
缓存系统集成模块。

提供缓存与查询执行器的集成功能。
"""

import asyncio
import logging
import time
from typing import Any, Dict, Optional, Union
from contextlib import asynccontextmanager

from ..executor.base import QueryExecutor, ExecutionContext, QueryResult
from ..models.query import QueryRequest
from .manager import CacheManager, get_cache_manager
from .fingerprint import QueryContext
from .base import CacheStatus


logger = logging.getLogger(__name__)


class CachedQueryExecutor:
    """带缓存功能的查询执行器包装器。"""
    
    def __init__(
        self,
        wrapped_executor: QueryExecutor,
        cache_manager: Optional[CacheManager] = None,
        enable_caching: bool = True
    ):
        """
        初始化缓存查询执行器。
        
        Args:
            wrapped_executor: 被包装的查询执行器
            cache_manager: 缓存管理器
            enable_caching: 是否启用缓存
        """
        self.wrapped_executor = wrapped_executor
        self.cache_manager = cache_manager or get_cache_manager()
        self.enable_caching = enable_caching and (self.cache_manager is not None)
        
        # 监控集成（延迟导入避免循环依赖）
        self._metrics_collector = None
        self._enable_monitoring = True
        
        logger.info(f"缓存查询执行器初始化: caching={self.enable_caching}")
    
    def _get_metrics_collector(self):
        """获取监控收集器（延迟导入）。"""
        if self._metrics_collector is None and self._enable_monitoring:
            try:
                from ..monitoring.cache_collector import get_cache_collector
                self._metrics_collector = get_cache_collector()
            except ImportError:
                # 如果监控模块未可用，禁用监控
                self._enable_monitoring = False
                logger.debug("监控模块不可用，禁用缓存监控")
        return self._metrics_collector
    
    def _record_cache_operation_timing(self, operation: str, duration: float, status: str) -> None:
        """记录带时间统计的缓存操作。"""
        collector = self._get_metrics_collector()
        if collector and self.cache_manager:
            backend_type = getattr(self.cache_manager.config, 'backend_type', 'memory')
            if hasattr(backend_type, 'value'):
                backend_type = backend_type.value
            
            # 通过MetricsRegistry记录
            from ..monitoring.metrics import get_metrics_registry
            metrics = get_metrics_registry()
            metrics.record_cache_operation(
                cache_backend=backend_type,
                operation=operation,
                status=status,
                duration=duration
            )
    
    def _create_query_context(
        self,
        execution_context: ExecutionContext,
        request_metadata: Optional[Dict[str, Any]] = None
    ) -> QueryContext:
        """
        从执行上下文创建查询上下文。
        
        Args:
            execution_context: 查询执行上下文
            request_metadata: 请求元数据
            
        Returns:
            查询上下文
        """
        return QueryContext(
            query_text=execution_context.query,
            parameters=execution_context.parameters,
            database_type=getattr(execution_context, 'database_type', None),
            database_name=getattr(execution_context, 'database_name', None),
            user_id=getattr(execution_context, 'user_id', None),
            query_mode="execute",
            metadata=request_metadata
        )
    
    async def execute(
        self,
        context: ExecutionContext,
        timeout: Optional[float] = None,
        force_refresh: bool = False,
        cache_ttl: Optional[int] = None,
        request_metadata: Optional[Dict[str, Any]] = None
    ) -> QueryResult:
        """
        执行查询（带缓存）。
        
        Args:
            context: 执行上下文
            timeout: 超时时间
            force_refresh: 是否强制刷新缓存
            cache_ttl: 自定义缓存TTL
            request_metadata: 请求元数据
            
        Returns:
            查询结果
        """
        # 如果缓存未启用，直接执行查询
        if not self.enable_caching:
            return await self.wrapped_executor.execute(context, timeout)
        
        # 创建查询上下文
        query_context = self._create_query_context(context, request_metadata)
        
        try:
            # 尝试从缓存获取结果 - 记录时间
            cache_get_start = time.time()
            cached_result, cache_status = await self.cache_manager.get_query_result(
                query_context, force_refresh
            )
            cache_get_duration = time.time() - cache_get_start
            
            if cache_status == CacheStatus.HIT:
                # 记录缓存命中的时间指标
                self._record_cache_operation_timing("get", cache_get_duration, "hit")
                
                logger.debug(f"缓存命中: query_id={context.query_id}")
                
                # 如果缓存结果是QueryResult对象，直接返回
                if isinstance(cached_result, QueryResult):
                    # 标记结果来自缓存
                    cached_result.metadata = cached_result.metadata or {}
                    cached_result.metadata.update({
                        "from_cache": True,
                        "cache_status": cache_status.value,
                        "cache_get_time": cache_get_duration
                    })
                    return cached_result
                
                # 如果是其他格式，包装为QueryResult
                return QueryResult(
                    query_id=context.query_id,
                    status="success",
                    rows=cached_result.get("rows", []) if isinstance(cached_result, dict) else cached_result,
                    row_count=len(cached_result.get("rows", [])) if isinstance(cached_result, dict) and cached_result.get("rows") else 0,
                    metadata={
                        "from_cache": True,
                        "cache_status": cache_status.value,
                        "execution_time": 0.0
                    }
                )
            
            # 缓存未命中，执行实际查询
            # 记录缓存未命中的时间指标
            self._record_cache_operation_timing("get", cache_get_duration, "miss")
            
            logger.debug(f"缓存未命中: query_id={context.query_id}, status={cache_status.value}")
            
            result = await self.wrapped_executor.execute(context, timeout)
            
            # 如果查询成功，缓存结果
            if result.status == "success":
                # 准备缓存的数据
                cache_data = {
                    "query_id": result.query_id,
                    "status": result.status,
                    "rows": result.rows,
                    "row_count": result.row_count,
                    "metadata": {
                        **(result.metadata or {}),
                        "cached_at": asyncio.get_event_loop().time(),
                        "original_execution_time": result.metadata.get("execution_time", 0) if result.metadata else 0
                    }
                }
                
                # 异步缓存结果（不阻塞返回） - 记录时间
                async def _cache_result():
                    cache_set_start = time.time()
                    try:
                        success = await self.cache_manager.set_query_result(
                            query_context, cache_data, cache_ttl
                        )
                        cache_set_duration = time.time() - cache_set_start
                        status = "success" if success else "error"
                        self._record_cache_operation_timing("set", cache_set_duration, status)
                    except Exception as e:
                        cache_set_duration = time.time() - cache_set_start
                        self._record_cache_operation_timing("set", cache_set_duration, "error")
                        logger.warning(f"异步缓存设置失败: {e}")
                
                asyncio.create_task(_cache_result())
                
                logger.debug(f"查询结果已缓存: query_id={context.query_id}")
            
            # 标记结果元数据
            result.metadata = result.metadata or {}
            result.metadata.update({
                "from_cache": False,
                "cache_status": cache_status.value
            })
            
            return result
            
        except Exception as e:
            logger.error(f"缓存查询执行失败: {e}")
            # 如果缓存操作失败，回退到直接执行
            return await self.wrapped_executor.execute(context, timeout)
    
    async def execute_stream(
        self,
        context: ExecutionContext,
        chunk_size: int = 1000,
        timeout: Optional[float] = None,
        force_refresh: bool = False
    ) -> Any:
        """
        流式执行查询（缓存功能有限）。
        
        注意：流式查询通常不适合缓存，此方法主要是为了保持接口兼容性。
        
        Args:
            context: 执行上下文
            chunk_size: 数据块大小
            timeout: 超时时间
            force_refresh: 是否强制刷新
            
        Returns:
            异步生成器
        """
        # 流式查询一般不缓存，直接执行
        if hasattr(self.wrapped_executor, 'execute_stream'):
            return self.wrapped_executor.execute_stream(context, chunk_size, timeout)
        else:
            # 如果包装的执行器不支持流式执行，回退到普通执行
            result = await self.execute(context, timeout, force_refresh)
            
            # 将结果转换为流式格式
            async def stream_results():
                if result.rows:
                    for i in range(0, len(result.rows), chunk_size):
                        yield result.rows[i:i + chunk_size]
            
            return stream_results()
    
    async def cancel_query(self, query_id: str) -> bool:
        """
        取消查询。
        
        Args:
            query_id: 查询ID
            
        Returns:
            是否成功取消
        """
        return await self.wrapped_executor.cancel_query(query_id)
    
    async def get_query_status(self, query_id: str) -> Optional[str]:
        """
        获取查询状态。
        
        Args:
            query_id: 查询ID
            
        Returns:
            查询状态
        """
        return await self.wrapped_executor.get_query_status(query_id)
    
    def get_cache_stats(self) -> Optional[Dict[str, Any]]:
        """
        获取缓存统计信息。
        
        Returns:
            缓存统计信息
        """
        if self.cache_manager:
            return asyncio.create_task(self.cache_manager.get_cache_stats())
        return None
    
    async def invalidate_cache(self, pattern: Optional[str] = None) -> int:
        """
        使缓存失效。
        
        Args:
            pattern: 键名模式，None表示清空所有缓存
            
        Returns:
            失效的缓存项数量
        """
        if not self.cache_manager:
            return 0
        
        if pattern:
            return await self.cache_manager.invalidate_pattern(pattern)
        else:
            await self.cache_manager.backend.clear()
            return 0  # clear()没有返回计数
    
    # 代理其他方法到被包装的执行器
    def __getattr__(self, name: str) -> Any:
        return getattr(self.wrapped_executor, name)


def create_cached_executor(
    executor: QueryExecutor,
    cache_manager: Optional[CacheManager] = None,
    enable_caching: bool = True
) -> CachedQueryExecutor:
    """
    创建带缓存功能的查询执行器。
    
    Args:
        executor: 原始查询执行器
        cache_manager: 缓存管理器
        enable_caching: 是否启用缓存
        
    Returns:
        带缓存功能的查询执行器
    """
    return CachedQueryExecutor(
        wrapped_executor=executor,
        cache_manager=cache_manager,
        enable_caching=enable_caching
    )


class QueryCacheMiddleware:
    """查询缓存中间件，用于API层面的缓存集成。"""
    
    def __init__(self, cache_manager: Optional[CacheManager] = None):
        """
        初始化查询缓存中间件。
        
        Args:
            cache_manager: 缓存管理器
        """
        self.cache_manager = cache_manager or get_cache_manager()
    
    async def process_query_request(
        self,
        request: QueryRequest,
        force_refresh: bool = False,
        custom_ttl: Optional[int] = None
    ) -> tuple[Optional[QueryResult], bool]:
        """
        处理查询请求的缓存逻辑。
        
        Args:
            request: 查询请求
            force_refresh: 是否强制刷新
            custom_ttl: 自定义TTL
            
        Returns:
            (缓存结果, 是否来自缓存)
        """
        if not self.cache_manager:
            return None, False
        
        # 从QueryRequest创建QueryContext
        query_context = QueryContext(
            query_text=str(request.query),  # 需要将Query对象转换为SQL字符串
            parameters=getattr(request, 'parameters', None),
            database_type=request.target_dialect,
            query_mode=request.mode,
            metadata={
                "request_id": getattr(request, 'request_id', None),
                "timestamp": asyncio.get_event_loop().time()
            }
        )
        
        # 尝试获取缓存结果
        cached_result, cache_status = await self.cache_manager.get_query_result(
            query_context, force_refresh
        )
        
        if cache_status == CacheStatus.HIT:
            return cached_result, True
        
        return None, False
    
    async def cache_query_result(
        self,
        request: QueryRequest,
        result: QueryResult,
        custom_ttl: Optional[int] = None
    ) -> bool:
        """
        缓存查询结果。
        
        Args:
            request: 查询请求
            result: 查询结果
            custom_ttl: 自定义TTL
            
        Returns:
            是否缓存成功
        """
        if not self.cache_manager or result.status != "success":
            return False
        
        query_context = QueryContext(
            query_text=str(request.query),
            parameters=getattr(request, 'parameters', None),
            database_type=request.target_dialect,
            query_mode=request.mode,
            metadata={
                "request_id": getattr(request, 'request_id', None),
                "timestamp": asyncio.get_event_loop().time()
            }
        )
        
        return await self.cache_manager.set_query_result(
            query_context, result, custom_ttl
        )