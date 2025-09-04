"""
缓存指标收集器。

定期收集缓存系统的性能指标并上报到监控系统。
"""

import asyncio
import logging
import time
from typing import Optional, Dict, Any, List
from contextlib import asynccontextmanager

from ..cache.manager import CacheManager, get_cache_manager
from ..cache.base import CacheBackend
from .metrics import get_metrics_registry, MetricsRegistry


logger = logging.getLogger(__name__)


class CacheMetricsCollector:
    """缓存指标收集器，负责收集和上报缓存性能指标。"""
    
    def __init__(
        self,
        metrics_registry: Optional[MetricsRegistry] = None,
        cache_manager: Optional[CacheManager] = None,
        collection_interval: float = 30.0,
        detailed_metrics: bool = True
    ):
        """
        初始化缓存指标收集器。
        
        Args:
            metrics_registry: 指标注册中心
            cache_manager: 缓存管理器
            collection_interval: 指标收集间隔（秒）
            detailed_metrics: 是否收集详细指标
        """
        self.metrics_registry = metrics_registry or get_metrics_registry()
        self.cache_manager = cache_manager or get_cache_manager()
        self.collection_interval = collection_interval
        self.detailed_metrics = detailed_metrics
        
        # 收集任务相关
        self._collection_task: Optional[asyncio.Task] = None
        self._running = False
        
        # 缓存统计历史
        self._last_stats: Optional[Dict[str, Any]] = None
        self._start_time = time.time()
        
        logger.info(f"缓存指标收集器初始化: interval={collection_interval}s, "
                   f"detailed={detailed_metrics}")
    
    async def start_collection(self) -> None:
        """启动指标收集。"""
        if self._running:
            logger.warning("缓存指标收集器已经在运行")
            return
        
        if not self.cache_manager:
            logger.warning("缓存管理器未初始化，跳过指标收集")
            return
        
        self._running = True
        self._collection_task = asyncio.create_task(self._collection_loop())
        logger.info("缓存指标收集器已启动")
    
    async def stop_collection(self) -> None:
        """停止指标收集。"""
        self._running = False
        
        if self._collection_task and not self._collection_task.done():
            self._collection_task.cancel()
            try:
                await self._collection_task
            except asyncio.CancelledError:
                pass
        
        logger.info("缓存指标收集器已停止")
    
    async def _collection_loop(self) -> None:
        """指标收集循环。"""
        while self._running:
            try:
                await self.collect_metrics()
                await asyncio.sleep(self.collection_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"缓存指标收集失败: {e}")
                await asyncio.sleep(min(self.collection_interval, 10.0))
    
    async def collect_metrics(self) -> Dict[str, Any]:
        """
        收集当前缓存指标。
        
        Returns:
            收集到的指标数据
        """
        if not self.cache_manager:
            return {}
        
        try:
            # 获取缓存统计信息
            stats = await self.cache_manager.get_cache_stats()
            
            # 基础指标
            await self._collect_basic_metrics(stats)
            
            # 详细指标
            if self.detailed_metrics:
                await self._collect_detailed_metrics()
            
            # 更新历史统计
            self._last_stats = stats
            
            return stats
            
        except Exception as e:
            logger.error(f"收集缓存指标失败: {e}")
            # 记录错误指标
            self.metrics_registry.record_error("cache_metrics_collection", "cache_collector")
            return {}
    
    async def _collect_basic_metrics(self, stats: Dict[str, Any]) -> None:
        """
        收集基础缓存指标。
        
        Args:
            stats: 缓存统计信息
        """
        if not stats.get("enabled", False):
            return
        
        backend_type = stats.get("backend_type", "unknown")
        backend_stats = stats.get("stats", {})
        config_summary = stats.get("config_summary", {})
        
        # 计算命中率
        hit_rate = backend_stats.get("hit_rate", 0.0)
        
        # 更新基础指标
        self.metrics_registry.update_cache_metrics(
            cache_backend=backend_type,
            hit_ratio=hit_rate,
            total_entries=backend_stats.get("total_entries", 0),
            size_bytes=backend_stats.get("total_size_bytes", 0),
            max_size_bytes=config_summary.get("max_size_mb", 0) * 1024 * 1024
        )
        
        logger.debug(f"基础缓存指标已更新: backend={backend_type}, "
                    f"hit_rate={hit_rate:.2%}, entries={backend_stats.get('total_entries', 0)}")
    
    async def _collect_detailed_metrics(self) -> None:
        """收集详细缓存指标。"""
        try:
            # 获取后端详细信息
            backend = self.cache_manager.backend
            if hasattr(backend, 'get_detailed_info'):
                detailed_info = await backend.get_detailed_info()
                await self._process_detailed_info(detailed_info)
            
            # 获取健康状态指标
            health = await self.cache_manager.get_cache_health()
            await self._process_health_metrics(health)
            
        except Exception as e:
            logger.error(f"收集详细缓存指标失败: {e}")
    
    async def _process_detailed_info(self, detailed_info: Dict[str, Any]) -> None:
        """
        处理详细缓存信息。
        
        Args:
            detailed_info: 详细缓存信息
        """
        memory_usage = detailed_info.get("memory_usage", {})
        distributions = detailed_info.get("distributions", {})
        
        # 记录内存使用分布
        if memory_usage:
            utilization = memory_usage.get("utilization_percent", 0.0) / 100.0
            backend_type = detailed_info.get("config", {}).get("backend_type", "memory")
            
            self.metrics_registry.get_metric("cache_memory_utilization_ratio").labels(
                cache_backend=backend_type
            ).set(utilization)
        
        # 记录分布统计（可以添加自定义指标）
        if distributions and self.detailed_metrics:
            await self._record_distribution_metrics(distributions)
    
    async def _record_distribution_metrics(self, distributions: Dict[str, Any]) -> None:
        """
        记录分布统计指标。
        
        Args:
            distributions: 分布统计信息
        """
        # 这里可以添加更详细的分布指标
        # 例如缓存项年龄分布、命中次数分布等
        age_dist = distributions.get("age", {})
        hit_count_dist = distributions.get("hit_count", {})
        
        # 记录到日志用于调试
        logger.debug(f"缓存分布统计 - 年龄: {age_dist}, 命中次数: {hit_count_dist}")
    
    async def _process_health_metrics(self, health: Dict[str, Any]) -> None:
        """
        处理健康状态指标。
        
        Args:
            health: 健康状态信息
        """
        status = health.get("status", "unknown")
        metrics = health.get("metrics", {})
        
        # 可以添加健康状态指标
        # 目前只记录到日志
        logger.debug(f"缓存健康状态: {status}, 指标: {metrics}")
    
    @asynccontextmanager
    async def timed_operation(self, operation: str, cache_backend: str = "memory"):
        """
        带时间统计的缓存操作上下文管理器。
        
        Args:
            operation: 操作类型
            cache_backend: 缓存后端类型
            
        Yields:
            None
        """
        start_time = time.time()
        operation_success = True
        
        try:
            yield
        except Exception as e:
            operation_success = False
            logger.error(f"缓存操作 {operation} 失败: {e}")
            raise
        finally:
            duration = time.time() - start_time
            status = "success" if operation_success else "error"
            
            # 记录操作指标
            self.metrics_registry.record_cache_operation(
                cache_backend=cache_backend,
                operation=operation,
                status=status,
                duration=duration
            )
    
    def record_cache_hit(self, cache_backend: str = "memory") -> None:
        """
        记录缓存命中。
        
        Args:
            cache_backend: 缓存后端类型
        """
        self.metrics_registry.record_cache_operation(
            cache_backend=cache_backend,
            operation="get",
            status="hit"
        )
    
    def record_cache_miss(self, cache_backend: str = "memory") -> None:
        """
        记录缓存未命中。
        
        Args:
            cache_backend: 缓存后端类型
        """
        self.metrics_registry.record_cache_operation(
            cache_backend=cache_backend,
            operation="get",
            status="miss"
        )
    
    def record_cache_set(self, cache_backend: str = "memory", success: bool = True) -> None:
        """
        记录缓存设置操作。
        
        Args:
            cache_backend: 缓存后端类型
            success: 是否成功
        """
        status = "success" if success else "error"
        self.metrics_registry.record_cache_operation(
            cache_backend=cache_backend,
            operation="set",
            status=status
        )
    
    def record_cache_eviction(
        self, 
        cache_backend: str = "memory", 
        reason: str = "lru", 
        count: int = 1
    ) -> None:
        """
        记录缓存淘汰。
        
        Args:
            cache_backend: 缓存后端类型
            reason: 淘汰原因
            count: 淘汰项数
        """
        self.metrics_registry.record_cache_eviction(
            cache_backend=cache_backend,
            eviction_reason=reason,
            count=count
        )
    
    def record_cache_cleanup(
        self,
        cache_backend: str = "memory",
        expired_count: int = 0
    ) -> None:
        """
        记录缓存清理。
        
        Args:
            cache_backend: 缓存后端类型
            expired_count: 清理的过期项数
        """
        if expired_count > 0:
            self.metrics_registry.record_cache_expiration_cleanup(
                cache_backend=cache_backend,
                expired_count=expired_count
            )
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """
        获取收集器统计信息。
        
        Returns:
            收集器统计信息
        """
        return {
            "running": self._running,
            "collection_interval": self.collection_interval,
            "detailed_metrics": self.detailed_metrics,
            "uptime_seconds": time.time() - self._start_time,
            "last_collection": self._last_stats is not None
        }


# 全局缓存指标收集器实例
_global_cache_collector: Optional[CacheMetricsCollector] = None


def get_cache_collector() -> Optional[CacheMetricsCollector]:
    """
    获取全局缓存指标收集器实例。
    
    Returns:
        全局缓存指标收集器，如果未初始化则返回None
    """
    return _global_cache_collector


def initialize_cache_collector(
    metrics_registry: Optional[MetricsRegistry] = None,
    cache_manager: Optional[CacheManager] = None,
    collection_interval: float = 30.0,
    detailed_metrics: bool = True
) -> CacheMetricsCollector:
    """
    初始化全局缓存指标收集器。
    
    Args:
        metrics_registry: 指标注册中心
        cache_manager: 缓存管理器
        collection_interval: 收集间隔
        detailed_metrics: 是否收集详细指标
        
    Returns:
        初始化的缓存指标收集器
    """
    global _global_cache_collector
    
    _global_cache_collector = CacheMetricsCollector(
        metrics_registry=metrics_registry,
        cache_manager=cache_manager,
        collection_interval=collection_interval,
        detailed_metrics=detailed_metrics
    )
    
    logger.info("全局缓存指标收集器已初始化")
    
    return _global_cache_collector


async def shutdown_cache_collector() -> None:
    """关闭全局缓存指标收集器。"""
    global _global_cache_collector
    
    if _global_cache_collector:
        await _global_cache_collector.stop_collection()
        _global_cache_collector = None
        logger.info("全局缓存指标收集器已关闭")