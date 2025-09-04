"""
缓存管理功能。

提供缓存管理、监控、预热和维护相关的高级功能。
"""

import asyncio
import logging
import time
from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass
from enum import Enum

from .manager import CacheManager, get_cache_manager
from .fingerprint import QueryContext
from .config import CacheConfig
from .base import CacheStatus


logger = logging.getLogger(__name__)


class CacheOperationType(str, Enum):
    """缓存操作类型枚举。"""
    CLEAR_ALL = "clear_all"              # 清空所有缓存
    CLEAR_PATTERN = "clear_pattern"       # 按模式清理
    INVALIDATE_KEY = "invalidate_key"     # 使指定键失效
    WARMUP = "warmup"                     # 预热缓存
    CLEANUP_EXPIRED = "cleanup_expired"   # 清理过期项
    OPTIMIZE = "optimize"                 # 优化缓存


@dataclass
class CacheOperationResult:
    """缓存操作结果。"""
    operation: CacheOperationType
    success: bool
    message: str
    details: Dict[str, Any] = None
    duration_seconds: float = 0.0
    affected_items: int = 0


class CacheManagementService:
    """缓存管理服务，提供缓存维护和管理功能。"""
    
    def __init__(
        self,
        cache_manager: Optional[CacheManager] = None,
        enable_auto_optimization: bool = True,
        optimization_interval: int = 3600  # 1小时
    ):
        """
        初始化缓存管理服务。
        
        Args:
            cache_manager: 缓存管理器实例
            enable_auto_optimization: 是否启用自动优化
            optimization_interval: 自动优化间隔（秒）
        """
        self.cache_manager = cache_manager or get_cache_manager()
        self.enable_auto_optimization = enable_auto_optimization
        self.optimization_interval = optimization_interval
        
        # 自动优化任务
        self._optimization_task: Optional[asyncio.Task] = None
        self._running = False
        
        # 操作历史
        self._operation_history: List[CacheOperationResult] = []
        self._max_history_size = 100
        
        logger.info(f"缓存管理服务初始化: auto_optimization={enable_auto_optimization}")
    
    async def start_auto_optimization(self) -> None:
        """启动自动优化任务。"""
        if not self.enable_auto_optimization or self._running:
            return
        
        self._running = True
        self._optimization_task = asyncio.create_task(self._auto_optimization_loop())
        logger.info("缓存自动优化已启动")
    
    async def stop_auto_optimization(self) -> None:
        """停止自动优化任务。"""
        self._running = False
        
        if self._optimization_task and not self._optimization_task.done():
            self._optimization_task.cancel()
            try:
                await self._optimization_task
            except asyncio.CancelledError:
                pass
        
        logger.info("缓存自动优化已停止")
    
    async def _auto_optimization_loop(self) -> None:
        """自动优化循环。"""
        while self._running:
            try:
                await asyncio.sleep(self.optimization_interval)
                if self._running and self.cache_manager:
                    await self.optimize_cache()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"自动优化失败: {e}")
                # 短暂等待后继续
                await asyncio.sleep(60)
    
    async def clear_all_cache(self) -> CacheOperationResult:
        """
        清空所有缓存。
        
        Returns:
            操作结果
        """
        start_time = time.time()
        
        try:
            if not self.cache_manager:
                return CacheOperationResult(
                    operation=CacheOperationType.CLEAR_ALL,
                    success=False,
                    message="缓存管理器未初始化",
                    duration_seconds=0
                )
            
            # 获取清理前的统计
            stats_before = await self.cache_manager.get_cache_stats()
            entries_before = stats_before.get('stats', {}).get('total_entries', 0)
            
            # 执行清理
            success = await self.cache_manager.backend.clear()
            
            duration = time.time() - start_time
            
            result = CacheOperationResult(
                operation=CacheOperationType.CLEAR_ALL,
                success=success,
                message=f"成功清空所有缓存" if success else "清空缓存失败",
                details={
                    "cleared_entries": entries_before,
                    "backend_type": stats_before.get('backend_type', 'unknown')
                },
                duration_seconds=duration,
                affected_items=entries_before if success else 0
            )
            
            self._add_to_history(result)
            
            logger.info(f"清空所有缓存: success={success}, entries={entries_before}")
            
            return result
            
        except Exception as e:
            duration = time.time() - start_time
            result = CacheOperationResult(
                operation=CacheOperationType.CLEAR_ALL,
                success=False,
                message=f"清空缓存失败: {str(e)}",
                duration_seconds=duration
            )
            
            self._add_to_history(result)
            logger.error(f"清空缓存失败: {e}")
            
            return result
    
    async def clear_cache_pattern(self, pattern: str) -> CacheOperationResult:
        """
        按模式清理缓存。
        
        Args:
            pattern: 匹配模式（支持通配符）
            
        Returns:
            操作结果
        """
        start_time = time.time()
        
        try:
            if not self.cache_manager:
                return CacheOperationResult(
                    operation=CacheOperationType.CLEAR_PATTERN,
                    success=False,
                    message="缓存管理器未初始化",
                    duration_seconds=0
                )
            
            # 执行模式清理
            cleared_count = await self.cache_manager.invalidate_pattern(pattern)
            
            duration = time.time() - start_time
            success = cleared_count >= 0
            
            result = CacheOperationResult(
                operation=CacheOperationType.CLEAR_PATTERN,
                success=success,
                message=f"成功清理匹配模式 '{pattern}' 的 {cleared_count} 个缓存项",
                details={
                    "pattern": pattern,
                    "cleared_count": cleared_count
                },
                duration_seconds=duration,
                affected_items=cleared_count
            )
            
            self._add_to_history(result)
            
            logger.info(f"模式清理缓存: pattern={pattern}, cleared={cleared_count}")
            
            return result
            
        except Exception as e:
            duration = time.time() - start_time
            result = CacheOperationResult(
                operation=CacheOperationType.CLEAR_PATTERN,
                success=False,
                message=f"模式清理失败: {str(e)}",
                details={"pattern": pattern},
                duration_seconds=duration
            )
            
            self._add_to_history(result)
            logger.error(f"模式清理失败: {e}")
            
            return result
    
    async def invalidate_query_cache(self, query_context: QueryContext) -> CacheOperationResult:
        """
        使指定查询的缓存失效。
        
        Args:
            query_context: 查询上下文
            
        Returns:
            操作结果
        """
        start_time = time.time()
        
        try:
            if not self.cache_manager:
                return CacheOperationResult(
                    operation=CacheOperationType.INVALIDATE_KEY,
                    success=False,
                    message="缓存管理器未初始化",
                    duration_seconds=0
                )
            
            # 使缓存失效
            success = await self.cache_manager.invalidate_query(query_context)
            
            duration = time.time() - start_time
            affected_items = 1 if success else 0
            
            result = CacheOperationResult(
                operation=CacheOperationType.INVALIDATE_KEY,
                success=success,
                message=f"查询缓存失效{'成功' if success else '失败'}",
                details={
                    "query_text": query_context.query_text[:100] + "..." if len(query_context.query_text) > 100 else query_context.query_text,
                    "database_type": query_context.database_type,
                    "query_mode": query_context.query_mode
                },
                duration_seconds=duration,
                affected_items=affected_items
            )
            
            self._add_to_history(result)
            
            logger.info(f"查询缓存失效: success={success}")
            
            return result
            
        except Exception as e:
            duration = time.time() - start_time
            result = CacheOperationResult(
                operation=CacheOperationType.INVALIDATE_KEY,
                success=False,
                message=f"缓存失效失败: {str(e)}",
                duration_seconds=duration
            )
            
            self._add_to_history(result)
            logger.error(f"缓存失效失败: {e}")
            
            return result
    
    async def cleanup_expired_cache(self) -> CacheOperationResult:
        """
        清理过期的缓存项。
        
        Returns:
            操作结果
        """
        start_time = time.time()
        
        try:
            if not self.cache_manager:
                return CacheOperationResult(
                    operation=CacheOperationType.CLEANUP_EXPIRED,
                    success=False,
                    message="缓存管理器未初始化",
                    duration_seconds=0
                )
            
            # 执行清理
            cleanup_results = await self.cache_manager.cleanup_cache(aggressive=False)
            
            duration = time.time() - start_time
            expired_cleaned = cleanup_results.get('expired_cleaned', 0)
            
            result = CacheOperationResult(
                operation=CacheOperationType.CLEANUP_EXPIRED,
                success=True,
                message=f"成功清理 {expired_cleaned} 个过期缓存项",
                details=cleanup_results,
                duration_seconds=duration,
                affected_items=expired_cleaned
            )
            
            self._add_to_history(result)
            
            logger.info(f"清理过期缓存: expired={expired_cleaned}")
            
            return result
            
        except Exception as e:
            duration = time.time() - start_time
            result = CacheOperationResult(
                operation=CacheOperationType.CLEANUP_EXPIRED,
                success=False,
                message=f"清理过期缓存失败: {str(e)}",
                duration_seconds=duration
            )
            
            self._add_to_history(result)
            logger.error(f"清理过期缓存失败: {e}")
            
            return result
    
    async def optimize_cache(self) -> CacheOperationResult:
        """
        优化缓存（清理过期项 + 内存整理）。
        
        Returns:
            操作结果
        """
        start_time = time.time()
        
        try:
            if not self.cache_manager:
                return CacheOperationResult(
                    operation=CacheOperationType.OPTIMIZE,
                    success=False,
                    message="缓存管理器未初始化",
                    duration_seconds=0
                )
            
            # 获取优化前的健康状态
            health_before = await self.cache_manager.get_cache_health()
            
            # 执行优化清理
            cleanup_results = await self.cache_manager.cleanup_cache(aggressive=True)
            
            # 获取优化后的健康状态
            health_after = await self.cache_manager.get_cache_health()
            
            duration = time.time() - start_time
            total_cleaned = (cleanup_results.get('expired_cleaned', 0) + 
                           cleanup_results.get('manually_evicted', 0))
            
            result = CacheOperationResult(
                operation=CacheOperationType.OPTIMIZE,
                success=True,
                message=f"缓存优化完成，清理 {total_cleaned} 个项目",
                details={
                    "cleanup_results": cleanup_results,
                    "health_before": health_before,
                    "health_after": health_after,
                    "memory_utilization_improvement": (
                        health_before.get('metrics', {}).get('memory_utilization_percent', 0) -
                        health_after.get('metrics', {}).get('memory_utilization_percent', 0)
                    )
                },
                duration_seconds=duration,
                affected_items=total_cleaned
            )
            
            self._add_to_history(result)
            
            logger.info(f"缓存优化完成: cleaned={total_cleaned}, "
                       f"health_status={health_after.get('status', 'unknown')}")
            
            return result
            
        except Exception as e:
            duration = time.time() - start_time
            result = CacheOperationResult(
                operation=CacheOperationType.OPTIMIZE,
                success=False,
                message=f"缓存优化失败: {str(e)}",
                duration_seconds=duration
            )
            
            self._add_to_history(result)
            logger.error(f"缓存优化失败: {e}")
            
            return result
    
    async def warmup_cache(
        self,
        queries: Optional[List[str]] = None,
        query_contexts: Optional[List[QueryContext]] = None
    ) -> CacheOperationResult:
        """
        预热缓存。
        
        Args:
            queries: 查询SQL列表
            query_contexts: 查询上下文列表
            
        Returns:
            操作结果
        """
        start_time = time.time()
        
        try:
            if not self.cache_manager:
                return CacheOperationResult(
                    operation=CacheOperationType.WARMUP,
                    success=False,
                    message="缓存管理器未初始化",
                    duration_seconds=0
                )
            
            # 准备查询上下文
            warmup_contexts = []
            
            if query_contexts:
                warmup_contexts.extend(query_contexts)
            
            if queries:
                for query in queries:
                    context = QueryContext(
                        query_text=query,
                        query_mode="warmup"
                    )
                    warmup_contexts.append(context)
            
            # 执行预热
            warmup_results = await self.cache_manager.warmup_cache(warmup_contexts)
            
            duration = time.time() - start_time
            success = warmup_results.get('enabled', False)
            total_queries = warmup_results.get('total_queries', 0)
            successful = warmup_results.get('successful', 0)
            failed = warmup_results.get('failed', 0)
            
            message = f"预热完成: {successful}/{total_queries} 成功"
            if failed > 0:
                message += f", {failed} 失败"
            
            result = CacheOperationResult(
                operation=CacheOperationType.WARMUP,
                success=success and failed == 0,
                message=message,
                details=warmup_results,
                duration_seconds=duration,
                affected_items=successful
            )
            
            self._add_to_history(result)
            
            logger.info(f"缓存预热: total={total_queries}, successful={successful}, failed={failed}")
            
            return result
            
        except Exception as e:
            duration = time.time() - start_time
            result = CacheOperationResult(
                operation=CacheOperationType.WARMUP,
                success=False,
                message=f"缓存预热失败: {str(e)}",
                duration_seconds=duration
            )
            
            self._add_to_history(result)
            logger.error(f"缓存预热失败: {e}")
            
            return result
    
    def _add_to_history(self, result: CacheOperationResult) -> None:
        """
        添加操作到历史记录。
        
        Args:
            result: 操作结果
        """
        self._operation_history.append(result)
        
        # 保持历史记录大小限制
        if len(self._operation_history) > self._max_history_size:
            self._operation_history = self._operation_history[-self._max_history_size:]
    
    def get_operation_history(
        self,
        operation_type: Optional[CacheOperationType] = None,
        limit: int = 50
    ) -> List[CacheOperationResult]:
        """
        获取操作历史记录。
        
        Args:
            operation_type: 过滤的操作类型
            limit: 返回记录数量限制
            
        Returns:
            操作历史记录列表
        """
        history = self._operation_history
        
        # 按操作类型过滤
        if operation_type:
            history = [op for op in history if op.operation == operation_type]
        
        # 按时间倒序排列（最新的在前）
        history = history[-limit:] if limit > 0 else history
        history.reverse()
        
        return history
    
    async def get_cache_overview(self) -> Dict[str, Any]:
        """
        获取缓存系统概览。
        
        Returns:
            缓存系统概览信息
        """
        if not self.cache_manager:
            return {"error": "缓存管理器未初始化"}
        
        try:
            # 基础统计
            stats = await self.cache_manager.get_cache_stats()
            health = await self.cache_manager.get_cache_health()
            
            # 操作历史统计
            recent_ops = self.get_operation_history(limit=10)
            operation_stats = {}
            
            for op in self._operation_history:
                op_type = op.operation.value
                if op_type not in operation_stats:
                    operation_stats[op_type] = {"success": 0, "failed": 0, "total": 0}
                
                operation_stats[op_type]["total"] += 1
                if op.success:
                    operation_stats[op_type]["success"] += 1
                else:
                    operation_stats[op_type]["failed"] += 1
            
            return {
                "basic_stats": stats,
                "health_status": health,
                "management_service": {
                    "auto_optimization_enabled": self.enable_auto_optimization,
                    "auto_optimization_running": self._running,
                    "optimization_interval_seconds": self.optimization_interval,
                    "operation_history_count": len(self._operation_history)
                },
                "operation_statistics": operation_stats,
                "recent_operations": [
                    {
                        "operation": op.operation.value,
                        "success": op.success,
                        "message": op.message,
                        "duration_seconds": op.duration_seconds,
                        "affected_items": op.affected_items
                    }
                    for op in recent_ops
                ]
            }
            
        except Exception as e:
            logger.error(f"获取缓存概览失败: {e}")
            return {"error": f"获取概览失败: {str(e)}"}
    
    async def shutdown(self) -> None:
        """关闭管理服务。"""
        await self.stop_auto_optimization()
        logger.info("缓存管理服务已关闭")


# 全局缓存管理服务实例
_global_cache_management_service: Optional[CacheManagementService] = None


def get_cache_management_service() -> Optional[CacheManagementService]:
    """
    获取全局缓存管理服务实例。
    
    Returns:
        全局缓存管理服务，如果未初始化则返回None
    """
    return _global_cache_management_service


def initialize_cache_management_service(
    cache_manager: Optional[CacheManager] = None,
    enable_auto_optimization: bool = True,
    optimization_interval: int = 3600
) -> CacheManagementService:
    """
    初始化全局缓存管理服务。
    
    Args:
        cache_manager: 缓存管理器
        enable_auto_optimization: 是否启用自动优化
        optimization_interval: 自动优化间隔
        
    Returns:
        初始化的缓存管理服务
    """
    global _global_cache_management_service
    
    _global_cache_management_service = CacheManagementService(
        cache_manager=cache_manager,
        enable_auto_optimization=enable_auto_optimization,
        optimization_interval=optimization_interval
    )
    
    logger.info("全局缓存管理服务已初始化")
    
    return _global_cache_management_service


async def shutdown_cache_management_service() -> None:
    """关闭全局缓存管理服务。"""
    global _global_cache_management_service
    
    if _global_cache_management_service:
        await _global_cache_management_service.shutdown()
        _global_cache_management_service = None
        logger.info("全局缓存管理服务已关闭")