"""
LRU内存缓存实现。

提供基于内存的LRU（最近最少使用）缓存后端。
"""

import sys
import time
import threading
import asyncio
from typing import Optional, Any, Dict, List, OrderedDict
from collections import OrderedDict as OrderedDictType
import pickle
import logging

from .base import CacheBackend, CacheEntry, CacheStats
from .config import CacheConfig


logger = logging.getLogger(__name__)


class LRUMemoryCache(CacheBackend):
    """LRU内存缓存实现。"""
    
    def __init__(self, config: CacheConfig):
        """
        初始化LRU内存缓存。
        
        Args:
            config: 缓存配置
        """
        super().__init__(f"memory_lru")
        
        self.config = config
        
        # 缓存存储 - 使用OrderedDict实现LRU
        self._cache: OrderedDictType[str, CacheEntry] = OrderedDict()
        
        # 线程锁确保线程安全
        self._lock = threading.RLock()
        
        # 统计信息
        self.stats = CacheStats()
        
        # TTL清理相关
        self._cleanup_task: Optional[asyncio.Task] = None
        self._cleanup_interval = config.cleanup_interval_seconds
        
        # 监控集成（延迟导入避免循环依赖）
        self._metrics_collector = None
        self._enable_monitoring = True
        
        # 启动后台清理任务
        if config.enabled:
            self._start_cleanup_task()
        
        logger.info(f"LRU内存缓存初始化: max_entries={config.max_entries}, "
                   f"max_size={config.max_size_bytes // 1024}KB")
    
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
    
    def _record_cache_hit(self) -> None:
        """记录缓存命中指标。"""
        collector = self._get_metrics_collector()
        if collector:
            collector.record_cache_hit("memory")
        
        # 更新内部统计
        self.stats.cache_hits += 1
        self.stats.total_requests += 1
    
    def _record_cache_miss(self) -> None:
        """记录缓存未命中指标。"""
        collector = self._get_metrics_collector()
        if collector:
            collector.record_cache_miss("memory")
        
        # 更新内部统计
        self.stats.cache_misses += 1  
        self.stats.total_requests += 1
    
    def _record_cache_set(self, success: bool = True) -> None:
        """记录缓存设置指标。"""
        collector = self._get_metrics_collector()
        if collector:
            collector.record_cache_set("memory", success)
    
    def _record_cache_eviction(self, reason: str = "lru", count: int = 1) -> None:
        """记录缓存淘汰指标。"""
        collector = self._get_metrics_collector()
        if collector:
            collector.record_cache_eviction("memory", reason, count)
    
    def _record_cache_cleanup(self, expired_count: int = 0) -> None:
        """记录缓存清理指标。"""
        collector = self._get_metrics_collector()
        if collector:
            collector.record_cache_cleanup("memory", expired_count)
    
    def _start_cleanup_task(self) -> None:
        """启动后台TTL清理任务。"""
        try:
            loop = asyncio.get_event_loop()
            if not loop.is_closed():
                self._cleanup_task = loop.create_task(self._cleanup_loop())
        except RuntimeError:
            # 如果没有运行的事件循环，稍后启动
            logger.debug("暂时无法启动清理任务，将在有事件循环时启动")
    
    async def _cleanup_loop(self) -> None:
        """后台清理循环。"""
        while True:
            try:
                await asyncio.sleep(self._cleanup_interval)
                if self.enabled:
                    cleaned = await self.cleanup_expired()
                    if cleaned > 0:
                        logger.debug(f"清理了{cleaned}个过期缓存项")
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"缓存清理任务出错: {e}")
    
    def _estimate_size(self, value: Any) -> int:
        """
        估算值的内存大小。
        
        Args:
            value: 要估算的值
            
        Returns:
            估算的字节大小
        """
        try:
            # 使用pickle序列化来估算大小
            return len(pickle.dumps(value))
        except Exception:
            # 如果序列化失败，使用sys.getsizeof
            try:
                return sys.getsizeof(value)
            except Exception:
                # 最后的备选方案
                return len(str(value).encode('utf-8'))
    
    def _evict_if_needed(self) -> int:
        """
        如果需要，执行缓存淘汰。
        
        Returns:
            被淘汰的缓存项数量
        """
        evicted_count = 0
        
        # 检查是否超过最大项数限制
        while len(self._cache) >= self.config.max_entries:
            if len(self._cache) == 0:
                break
                
            # 移除最少使用的项（OrderedDict的第一项）
            key, entry = self._cache.popitem(last=False)
            evicted_count += 1
            self.stats.evicted_entries += 1
            
            # 记录LRU淘汰
            self._record_cache_eviction("lru", 1)
            
            logger.debug(f"淘汰缓存项: {key} (LRU)")
        
        # 检查是否超过最大内存限制
        current_size = sum(entry.size_bytes for entry in self._cache.values())
        
        while current_size > self.config.max_size_bytes and len(self._cache) > 0:
            # 移除最少使用的项
            key, entry = self._cache.popitem(last=False)
            current_size -= entry.size_bytes
            evicted_count += 1
            self.stats.evicted_entries += 1
            
            # 记录内存限制淘汰
            self._record_cache_eviction("memory_limit", 1)
            
            logger.debug(f"淘汰缓存项: {key} (内存限制)")
        
        if evicted_count > 0:
            # 更新统计中的总大小
            self.stats.total_size_bytes = current_size
            self.stats.total_entries = len(self._cache)
        
        return evicted_count
    
    async def get(self, key: str) -> Optional[Any]:
        """获取缓存值。"""
        if not self.enabled:
            return None
        
        with self._lock:
            entry = self._cache.get(key)
            
            if entry is None:
                # 记录缓存未命中
                self._record_cache_miss()
                return None
            
            if entry.is_expired:
                # 删除过期项
                del self._cache[key]
                self.stats.total_entries -= 1
                self.stats.total_size_bytes -= entry.size_bytes
                # 记录缓存未命中（过期视为未命中）
                self._record_cache_miss()
                return None
            
            # 更新LRU顺序 - 移到末尾
            self._cache.move_to_end(key)
            
            # 更新访问统计
            entry.touch()
            
            # 记录缓存命中
            self._record_cache_hit()
            
            return entry.value
    
    async def set(
        self, 
        key: str, 
        value: Any, 
        ttl_seconds: Optional[int] = None
    ) -> bool:
        """设置缓存值。"""
        if not self.enabled:
            return False
        
        with self._lock:
            try:
                # 估算值的大小
                value_size = self._estimate_size(value)
                
                # 如果单个值超过最大缓存大小，直接拒绝
                if value_size > self.config.max_size_bytes:
                    logger.warning(f"缓存值过大被拒绝: {key}, size={value_size}")
                    return False
                
                # 获取TTL
                effective_ttl = ttl_seconds or self.config.default_ttl_seconds
                
                current_time = time.time()
                
                # 检查是否已存在
                existing_entry = self._cache.get(key)
                if existing_entry:
                    # 更新现有项
                    old_size = existing_entry.size_bytes
                    existing_entry.value = value
                    existing_entry.created_at = current_time
                    existing_entry.accessed_at = current_time
                    existing_entry.ttl_seconds = effective_ttl
                    existing_entry.size_bytes = value_size
                    existing_entry.hit_count = 0
                    
                    # 更新大小统计
                    self.stats.total_size_bytes += (value_size - old_size)
                    
                    # 移到末尾（最近使用）
                    self._cache.move_to_end(key)
                else:
                    # 创建新项
                    entry = CacheEntry(
                        key=key,
                        value=value,
                        created_at=current_time,
                        accessed_at=current_time,
                        ttl_seconds=effective_ttl,
                        size_bytes=value_size
                    )
                    
                    # 先执行淘汰检查
                    self._evict_if_needed()
                    
                    # 添加新项
                    self._cache[key] = entry
                    
                    # 更新统计
                    self.stats.total_entries += 1
                    self.stats.total_size_bytes += value_size
                
                if self.config.log_cache_operations:
                    logger.debug(f"缓存设置: {key}, TTL={effective_ttl}s, size={value_size}")
                
                # 记录成功的缓存设置
                self._record_cache_set(True)
                
                return True
                
            except Exception as e:
                logger.error(f"设置缓存项失败: {key}, error={e}")
                # 记录失败的缓存设置
                self._record_cache_set(False)
                return False
    
    async def delete(self, key: str) -> bool:
        """删除缓存项。"""
        if not self.enabled:
            return False
        
        with self._lock:
            entry = self._cache.pop(key, None)
            if entry:
                self.stats.total_entries -= 1
                self.stats.total_size_bytes -= entry.size_bytes
                
                if self.config.log_cache_operations:
                    logger.debug(f"缓存删除: {key}")
                
                return True
            return False
    
    async def exists(self, key: str) -> bool:
        """检查缓存项是否存在。"""
        if not self.enabled:
            return False
        
        with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return False
            
            if entry.is_expired:
                # 删除过期项
                del self._cache[key]
                self.stats.total_entries -= 1
                self.stats.total_size_bytes -= entry.size_bytes
                return False
            
            return True
    
    async def clear(self) -> bool:
        """清空所有缓存。"""
        with self._lock:
            old_count = len(self._cache)
            self._cache.clear()
            
            # 重置统计
            self.stats.total_entries = 0
            self.stats.total_size_bytes = 0
            
            logger.info(f"清空缓存: 删除了{old_count}个项")
            return True
    
    async def keys(self, pattern: Optional[str] = None) -> List[str]:
        """获取所有缓存键。"""
        with self._lock:
            all_keys = list(self._cache.keys())
            
            if pattern is None:
                return all_keys
            
            # 简单的通配符匹配
            import fnmatch
            return [key for key in all_keys if fnmatch.fnmatch(key, pattern)]
    
    async def size(self) -> int:
        """获取缓存项数量。"""
        with self._lock:
            return len(self._cache)
    
    async def cleanup_expired(self) -> int:
        """清理过期的缓存项。"""
        if not self.enabled:
            return 0
        
        with self._lock:
            expired_keys = []
            current_time = time.time()
            
            # 找到过期的键
            for key, entry in self._cache.items():
                if entry.is_expired:
                    expired_keys.append(key)
            
            # 删除过期项
            for key in expired_keys:
                entry = self._cache.pop(key, None)
                if entry:
                    self.stats.total_entries -= 1
                    self.stats.total_size_bytes -= entry.size_bytes
                    self.stats.expired_entries_cleaned += 1
            
            if expired_keys and self.config.log_cache_operations:
                logger.debug(f"清理过期缓存项: {len(expired_keys)}个")
            
            # 记录过期清理指标
            if len(expired_keys) > 0:
                self._record_cache_cleanup(len(expired_keys))
            
            return len(expired_keys)
    
    async def get_entry(self, key: str) -> Optional[CacheEntry]:
        """获取完整的缓存项信息。"""
        if not self.enabled:
            return None
        
        with self._lock:
            entry = self._cache.get(key)
            
            if entry is None:
                return None
            
            if entry.is_expired:
                # 删除过期项
                del self._cache[key]
                self.stats.total_entries -= 1
                self.stats.total_size_bytes -= entry.size_bytes
                return None
            
            # 更新LRU顺序
            self._cache.move_to_end(key)
            
            return entry
    
    async def get_stats(self) -> CacheStats:
        """获取缓存统计信息。"""
        with self._lock:
            # 确保统计信息是最新的
            self.stats.total_entries = len(self._cache)
            self.stats.total_size_bytes = sum(
                entry.size_bytes for entry in self._cache.values()
            )
            
            return self.stats
    
    async def get_detailed_info(self) -> Dict[str, Any]:
        """获取详细的缓存信息。"""
        with self._lock:
            current_time = time.time()
            
            # 按访问时间分组统计
            age_distribution = {"0-1min": 0, "1-10min": 0, "10-60min": 0, "1h+": 0}
            hit_count_distribution = {"0": 0, "1-10": 0, "11-100": 0, "100+": 0}
            size_distribution = {"<1KB": 0, "1-10KB": 0, "10-100KB": 0, "100KB+": 0}
            
            total_age = 0
            total_hits = 0
            
            for entry in self._cache.values():
                # 年龄分布
                age_minutes = (current_time - entry.created_at) / 60
                if age_minutes < 1:
                    age_distribution["0-1min"] += 1
                elif age_minutes < 10:
                    age_distribution["1-10min"] += 1
                elif age_minutes < 60:
                    age_distribution["10-60min"] += 1
                else:
                    age_distribution["1h+"] += 1
                
                # 命中次数分布
                if entry.hit_count == 0:
                    hit_count_distribution["0"] += 1
                elif entry.hit_count <= 10:
                    hit_count_distribution["1-10"] += 1
                elif entry.hit_count <= 100:
                    hit_count_distribution["11-100"] += 1
                else:
                    hit_count_distribution["100+"] += 1
                
                # 大小分布
                size_kb = entry.size_bytes / 1024
                if size_kb < 1:
                    size_distribution["<1KB"] += 1
                elif size_kb < 10:
                    size_distribution["1-10KB"] += 1
                elif size_kb < 100:
                    size_distribution["10-100KB"] += 1
                else:
                    size_distribution["100KB+"] += 1
                
                total_age += age_minutes
                total_hits += entry.hit_count
            
            entry_count = len(self._cache)
            
            return {
                "config": self.config.to_dict(),
                "stats": self.stats.to_dict(),
                "memory_usage": {
                    "current_entries": entry_count,
                    "max_entries": self.config.max_entries,
                    "utilization_percent": (entry_count / self.config.max_entries) * 100,
                    "current_size_bytes": self.stats.total_size_bytes,
                    "current_size_mb": self.stats.total_size_bytes / (1024 * 1024),
                    "max_size_bytes": self.config.max_size_bytes,
                    "size_utilization_percent": (self.stats.total_size_bytes / self.config.max_size_bytes) * 100
                },
                "distributions": {
                    "age": age_distribution,
                    "hit_count": hit_count_distribution,
                    "size": size_distribution
                },
                "averages": {
                    "age_minutes": total_age / entry_count if entry_count > 0 else 0,
                    "hits_per_entry": total_hits / entry_count if entry_count > 0 else 0,
                    "size_per_entry_bytes": self.stats.average_entry_size_bytes
                }
            }
    
    async def get_top_entries(
        self, 
        limit: int = 10, 
        sort_by: str = "hit_count"
    ) -> List[Dict[str, Any]]:
        """
        获取热门缓存项。
        
        Args:
            limit: 返回项目数量限制
            sort_by: 排序方式（hit_count, age_seconds, size_bytes）
            
        Returns:
            热门缓存项列表
        """
        with self._lock:
            entries = list(self._cache.values())
            
            if sort_by == "hit_count":
                entries.sort(key=lambda e: e.hit_count, reverse=True)
            elif sort_by == "age_seconds":
                entries.sort(key=lambda e: e.age_seconds, reverse=True)
            elif sort_by == "size_bytes":
                entries.sort(key=lambda e: e.size_bytes, reverse=True)
            
            return [
                {
                    "key": entry.key,
                    "hit_count": entry.hit_count,
                    "age_seconds": entry.age_seconds,
                    "size_bytes": entry.size_bytes,
                    "created_at": entry.created_at,
                    "is_expired": entry.is_expired
                }
                for entry in entries[:limit]
            ]
    
    async def shutdown(self) -> None:
        """关闭缓存并清理资源。"""
        # 取消清理任务
        if self._cleanup_task and not self._cleanup_task.done():
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
        
        # 清空缓存
        await self.clear()
        
        logger.info("LRU内存缓存已关闭")