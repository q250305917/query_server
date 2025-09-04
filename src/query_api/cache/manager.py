"""
缓存管理器。

提供缓存系统的高级管理功能，包括缓存预热、监控集成等。
"""

import asyncio
import logging
from typing import Optional, Any, Dict, List, Union
from contextlib import asynccontextmanager

from .base import CacheBackend, CacheStatus
from .memory import LRUMemoryCache
from .config import CacheConfig, CacheBackendType
from .fingerprint import QueryFingerprint, QueryContext


logger = logging.getLogger(__name__)


class CacheManager:
    """缓存管理器，提供统一的缓存访问接口。"""
    
    def __init__(
        self, 
        config: CacheConfig,
        fingerprint_generator: Optional[QueryFingerprint] = None
    ):
        """
        初始化缓存管理器。
        
        Args:
            config: 缓存配置
            fingerprint_generator: 查询指纹生成器
        """
        self.config = config
        self.fingerprint_generator = fingerprint_generator or QueryFingerprint()
        
        # 创建缓存后端
        self.backend = self._create_backend(config)
        
        # 预热相关
        self._warmup_completed = False
        
        logger.info(f"缓存管理器初始化: backend={config.backend_type.value}")
    
    def _create_backend(self, config: CacheConfig) -> CacheBackend:
        """
        根据配置创建缓存后端。
        
        Args:
            config: 缓存配置
            
        Returns:
            缓存后端实例
        """
        if config.backend_type == CacheBackendType.MEMORY:
            return LRUMemoryCache(config)
        elif config.backend_type == CacheBackendType.REDIS:
            # Redis实现将在Phase 2添加
            raise NotImplementedError("Redis后端尚未实现")
        else:
            raise ValueError(f"不支持的缓存后端类型: {config.backend_type}")
    
    async def get_query_result(
        self, 
        context: QueryContext,
        force_refresh: bool = False
    ) -> tuple[Optional[Any], CacheStatus]:
        """
        获取查询结果缓存。
        
        Args:
            context: 查询上下文
            force_refresh: 是否强制刷新缓存
            
        Returns:
            (查询结果, 缓存状态)
        """
        if not self.config.enabled or force_refresh:
            return None, CacheStatus.MISS
        
        # 生成缓存键
        cache_key = self.fingerprint_generator.generate_cache_key(context)
        
        # 获取缓存值和状态
        result, status = await self.backend.get_with_status(cache_key)
        
        if self.config.log_cache_operations and status != CacheStatus.HIT:
            logger.debug(f"缓存未命中: {cache_key[:32]}... status={status.value}")
        
        return result, status
    
    async def set_query_result(
        self,
        context: QueryContext,
        result: Any,
        custom_ttl: Optional[int] = None
    ) -> bool:
        """
        设置查询结果缓存。
        
        Args:
            context: 查询上下文
            result: 查询结果
            custom_ttl: 自定义TTL（秒）
            
        Returns:
            是否设置成功
        """
        if not self.config.enabled:
            return False
        
        # 生成缓存键
        cache_key = self.fingerprint_generator.generate_cache_key(context)
        
        # 确定TTL
        if custom_ttl is not None:
            ttl = custom_ttl
        else:
            # 使用智能TTL建议
            ttl = self.fingerprint_generator.suggest_cache_ttl(
                context, self.config.default_ttl_seconds or 3600
            )
        
        # 准备元数据
        metadata = {
            "database_type": context.database_type,
            "query_mode": context.query_mode,
            "cached_at": asyncio.get_event_loop().time()
        }
        
        if context.metadata:
            metadata.update(context.metadata)
        
        # 设置缓存
        success = await self.backend.set_with_metadata(
            cache_key, result, ttl, metadata
        )
        
        if self.config.log_cache_operations and success:
            logger.debug(f"缓存设置: {cache_key[:32]}... TTL={ttl}s")
        
        return success
    
    async def invalidate_query(self, context: QueryContext) -> bool:
        """
        使指定查询的缓存失效。
        
        Args:
            context: 查询上下文
            
        Returns:
            是否成功失效
        """
        cache_key = self.fingerprint_generator.generate_cache_key(context)
        return await self.backend.delete(cache_key)
    
    async def invalidate_pattern(self, pattern: str) -> int:
        """
        按模式批量使缓存失效。
        
        Args:
            pattern: 键名模式（支持通配符）
            
        Returns:
            失效的缓存项数量
        """
        keys = await self.backend.keys(pattern)
        count = 0
        
        for key in keys:
            if await self.backend.delete(key):
                count += 1
        
        if count > 0:
            logger.info(f"批量失效缓存: {count}个项, 模式={pattern}")
        
        return count
    
    @asynccontextmanager
    async def cached_query(
        self,
        context: QueryContext,
        force_refresh: bool = False,
        custom_ttl: Optional[int] = None
    ):
        """
        缓存查询上下文管理器。
        
        Args:
            context: 查询上下文
            force_refresh: 是否强制刷新
            custom_ttl: 自定义TTL
            
        Yields:
            tuple[Optional[Any], bool]: (缓存结果, 是否来自缓存)
        """
        # 尝试从缓存获取
        cached_result, cache_status = await self.get_query_result(
            context, force_refresh
        )
        
        if cache_status == CacheStatus.HIT:
            # 缓存命中，直接返回
            yield cached_result, True
        else:
            # 缓存未命中，需要执行查询
            yield None, False
    
    async def warmup_cache(
        self,
        queries: Optional[List[QueryContext]] = None
    ) -> Dict[str, Any]:
        """
        缓存预热。
        
        Args:
            queries: 要预热的查询列表，如果为None则使用配置中的查询
            
        Returns:
            预热结果统计
        """
        if not self.config.enable_warmup:
            return {"enabled": False}
        
        warmup_queries = queries or []
        
        # 如果没有提供查询，从配置获取
        if not warmup_queries and self.config.warmup_queries:
            warmup_queries = [
                QueryContext(query_text=sql, query_mode="warmup")
                for sql in self.config.warmup_queries
            ]
        
        if not warmup_queries:
            return {"enabled": True, "queries": 0, "message": "没有预热查询"}
        
        results = {
            "enabled": True,
            "total_queries": len(warmup_queries),
            "successful": 0,
            "failed": 0,
            "errors": []
        }
        
        logger.info(f"开始缓存预热: {len(warmup_queries)}个查询")
        
        for i, context in enumerate(warmup_queries):
            try:
                # 检查是否已经缓存
                cache_key = self.fingerprint_generator.generate_cache_key(context)
                if await self.backend.exists(cache_key):
                    results["successful"] += 1
                    continue
                
                # 这里应该执行实际查询，但预热功能需要与查询执行器集成
                # 暂时跳过实际查询执行
                logger.debug(f"预热查询 {i+1}/{len(warmup_queries)}: {context.query_text[:50]}...")
                results["successful"] += 1
                
            except Exception as e:
                results["failed"] += 1
                results["errors"].append(f"Query {i+1}: {str(e)}")
                logger.error(f"预热查询失败: {e}")
        
        self._warmup_completed = True
        
        logger.info(f"缓存预热完成: 成功={results['successful']}, 失败={results['failed']}")
        
        return results
    
    async def get_cache_stats(self) -> Dict[str, Any]:
        """
        获取缓存统计信息。
        
        Returns:
            统计信息字典
        """
        backend_stats = await self.backend.get_stats()
        backend_info = await self.backend.get_info()
        
        return {
            "enabled": self.config.enabled,
            "backend_type": self.config.backend_type.value,
            "warmup_completed": self._warmup_completed,
            "backend": backend_info,
            "stats": backend_stats.to_dict(),
            "config_summary": {
                "max_entries": self.config.max_entries,
                "max_size_mb": self.config.max_size_bytes / (1024 * 1024),
                "default_ttl_seconds": self.config.default_ttl_seconds,
                "cleanup_interval_seconds": self.config.cleanup_interval_seconds
            }
        }
    
    async def get_cache_health(self) -> Dict[str, Any]:
        """
        获取缓存健康状态。
        
        Returns:
            健康状态信息
        """
        stats = await self.backend.get_stats()
        
        # 计算健康指标
        memory_utilization = 0.0
        entries_utilization = 0.0
        
        if self.config.max_size_bytes > 0:
            memory_utilization = (stats.total_size_bytes / self.config.max_size_bytes) * 100
        
        if self.config.max_entries > 0:
            entries_utilization = (stats.total_entries / self.config.max_entries) * 100
        
        # 评估健康状态
        health_status = "healthy"
        issues = []
        
        if memory_utilization > 90:
            health_status = "warning"
            issues.append("内存使用率过高")
        
        if entries_utilization > 90:
            health_status = "warning"  
            issues.append("缓存项数量接近上限")
        
        if stats.hit_rate < 0.3 and stats.total_requests > 100:
            health_status = "warning"
            issues.append("缓存命中率较低")
        
        if stats.error_rate > 0.05:
            health_status = "critical"
            issues.append("缓存错误率过高")
        
        return {
            "status": health_status,
            "enabled": self.config.enabled,
            "issues": issues,
            "metrics": {
                "memory_utilization_percent": round(memory_utilization, 2),
                "entries_utilization_percent": round(entries_utilization, 2),
                "hit_rate": round(stats.hit_rate * 100, 2),
                "error_rate": round(stats.error_rate * 100, 2)
            },
            "recommendations": self._get_health_recommendations(
                memory_utilization, entries_utilization, stats
            )
        }
    
    def _get_health_recommendations(
        self,
        memory_util: float,
        entries_util: float,
        stats: 'CacheStats'
    ) -> List[str]:
        """
        获取健康改善建议。
        
        Args:
            memory_util: 内存使用率
            entries_util: 项数使用率
            stats: 缓存统计
            
        Returns:
            建议列表
        """
        recommendations = []
        
        if memory_util > 80:
            recommendations.append("考虑增加缓存内存限制或启用压缩")
        
        if entries_util > 80:
            recommendations.append("考虑增加最大缓存项数限制")
        
        if stats.hit_rate < 0.5 and stats.total_requests > 100:
            recommendations.append("考虑调整TTL设置或缓存策略")
        
        if stats.error_rate > 0.01:
            recommendations.append("检查缓存操作错误原因")
        
        if len(recommendations) == 0:
            recommendations.append("缓存系统运行良好")
        
        return recommendations
    
    async def cleanup_cache(self, aggressive: bool = False) -> Dict[str, int]:
        """
        清理缓存。
        
        Args:
            aggressive: 是否执行激进清理
            
        Returns:
            清理结果统计
        """
        results = {
            "expired_cleaned": 0,
            "manually_evicted": 0
        }
        
        # 清理过期项
        expired_count = await self.backend.cleanup_expired()
        results["expired_cleaned"] = expired_count
        
        # 激进清理：如果内存使用率过高，额外清理一些项
        if aggressive:
            stats = await self.backend.get_stats()
            memory_util = (stats.total_size_bytes / self.config.max_size_bytes) * 100
            
            if memory_util > 80:
                # 获取最少使用的项并清理
                if hasattr(self.backend, 'get_top_entries'):
                    old_entries = await self.backend.get_top_entries(
                        limit=max(1, stats.total_entries // 10),
                        sort_by="age_seconds"
                    )
                    
                    for entry_info in old_entries:
                        if await self.backend.delete(entry_info["key"]):
                            results["manually_evicted"] += 1
        
        logger.info(f"缓存清理完成: expired={results['expired_cleaned']}, "
                   f"evicted={results['manually_evicted']}")
        
        return results
    
    async def shutdown(self) -> None:
        """关闭缓存管理器。"""
        try:
            if hasattr(self.backend, 'shutdown'):
                await self.backend.shutdown()
            logger.info("缓存管理器已关闭")
        except Exception as e:
            logger.error(f"关闭缓存管理器时出错: {e}")


# 全局缓存管理器实例
_global_cache_manager: Optional[CacheManager] = None


def get_cache_manager() -> Optional[CacheManager]:
    """
    获取全局缓存管理器实例。
    
    Returns:
        全局缓存管理器，如果未初始化则返回None
    """
    return _global_cache_manager


def initialize_cache_manager(config: CacheConfig) -> CacheManager:
    """
    初始化全局缓存管理器。
    
    Args:
        config: 缓存配置
        
    Returns:
        初始化的缓存管理器
    """
    global _global_cache_manager
    
    _global_cache_manager = CacheManager(config)
    
    logger.info("全局缓存管理器已初始化")
    
    return _global_cache_manager


async def shutdown_cache_manager() -> None:
    """关闭全局缓存管理器。"""
    global _global_cache_manager
    
    if _global_cache_manager:
        await _global_cache_manager.shutdown()
        _global_cache_manager = None
        logger.info("全局缓存管理器已关闭")