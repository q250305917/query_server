"""
混合缓存管理器实现。

提供L1(内存) + L2(Redis)双层缓存架构，实现分布式缓存一致性。
"""

import asyncio
import logging
import time
from typing import Optional, Any, Dict, List, Set, Callable
from dataclasses import dataclass
import json

from .base import CacheBackend, CacheEntry, CacheStats, CacheStatus
from .memory import LRUMemoryCache
from .redis import RedisCache
from .config import CacheConfig

# 配置日志
logger = logging.getLogger(__name__)


@dataclass
class CacheStrategyConfig:
    """缓存策略配置。"""
    l1_enabled: bool = True                    # 是否启用L1缓存
    l2_enabled: bool = True                    # 是否启用L2缓存
    write_through: bool = True                 # 写穿透模式
    read_through: bool = True                  # 读穿透模式
    l1_max_entries: int = 1000                # L1最大缓存项数
    l2_fallback_on_l1_miss: bool = True       # L1未命中时是否查询L2
    invalidation_enabled: bool = True          # 是否启用缓存失效
    consistency_check_interval: int = 300      # 一致性检查间隔（秒）


class CacheInvalidationNotifier:
    """缓存失效通知器，基于Redis发布订阅实现。"""
    
    def __init__(self, redis_client, channel_prefix: str = "cache_invalidation"):
        self.redis_client = redis_client
        self.channel_prefix = channel_prefix
        self.subscribers: Dict[str, Set[Callable]] = {}
        self._pubsub = None
        self._running = False
    
    async def start(self):
        """启动订阅监听。"""
        if self._running:
            return
        
        try:
            self._pubsub = self.redis_client.pubsub()
            pattern = f"{self.channel_prefix}:*"
            await self._pubsub.psubscribe(pattern)
            
            self._running = True
            # 在后台运行监听任务
            asyncio.create_task(self._listen_for_messages())
            
            logger.info(f"缓存失效通知器启动成功，监听模式: {pattern}")
            
        except Exception as e:
            logger.error(f"启动缓存失效通知器失败: {e}")
            self._running = False
    
    async def stop(self):
        """停止订阅监听。"""
        self._running = False
        if self._pubsub:
            try:
                await self._pubsub.unsubscribe()
                await self._pubsub.close()
            except Exception as e:
                logger.error(f"关闭缓存失效通知器失败: {e}")
            finally:
                self._pubsub = None
    
    async def _listen_for_messages(self):
        """监听Redis发布订阅消息。"""
        try:
            while self._running and self._pubsub:
                message = await self._pubsub.get_message(timeout=1.0)
                if message and message['type'] == 'pmessage':
                    await self._handle_invalidation_message(message)
                    
        except Exception as e:
            logger.error(f"监听缓存失效消息时出错: {e}")
        finally:
            logger.info("缓存失效消息监听已停止")
    
    async def _handle_invalidation_message(self, message):
        """处理缓存失效消息。"""
        try:
            channel = message['channel'].decode('utf-8')
            data_str = message['data'].decode('utf-8')
            data = json.loads(data_str)
            
            event_type = data.get('type')
            keys = data.get('keys', [])
            
            # 通知所有订阅者
            for callback_set in self.subscribers.values():
                for callback in callback_set:
                    try:
                        if asyncio.iscoroutinefunction(callback):
                            await callback(event_type, keys)
                        else:
                            callback(event_type, keys)
                    except Exception as e:
                        logger.error(f"执行缓存失效回调失败: {e}")
                        
        except Exception as e:
            logger.error(f"处理缓存失效消息失败: {e}")
    
    async def publish_invalidation(self, event_type: str, keys: List[str]):
        """发布缓存失效消息。"""
        try:
            channel = f"{self.channel_prefix}:invalidate"
            message_data = {
                'type': event_type,
                'keys': keys,
                'timestamp': time.time()
            }
            
            await self.redis_client.publish(channel, json.dumps(message_data))
            logger.debug(f"发布缓存失效消息: {event_type}, keys: {keys}")
            
        except Exception as e:
            logger.error(f"发布缓存失效消息失败: {e}")
    
    def subscribe(self, subscriber_id: str, callback: Callable):
        """订阅缓存失效事件。"""
        if subscriber_id not in self.subscribers:
            self.subscribers[subscriber_id] = set()
        self.subscribers[subscriber_id].add(callback)
    
    def unsubscribe(self, subscriber_id: str, callback: Optional[Callable] = None):
        """取消订阅缓存失效事件。"""
        if subscriber_id in self.subscribers:
            if callback:
                self.subscribers[subscriber_id].discard(callback)
            else:
                self.subscribers.pop(subscriber_id, None)


class HybridCache(CacheBackend):
    """混合缓存管理器，支持L1(内存) + L2(Redis)双层架构。"""
    
    def __init__(
        self,
        l1_cache: LRUMemoryCache,
        l2_cache: RedisCache,
        strategy_config: CacheStrategyConfig,
        name: str = "hybrid_cache"
    ):
        """
        初始化混合缓存。
        
        Args:
            l1_cache: L1内存缓存实例
            l2_cache: L2 Redis缓存实例
            strategy_config: 缓存策略配置
            name: 缓存名称
        """
        super().__init__(name)
        
        self.l1_cache = l1_cache if strategy_config.l1_enabled else None
        self.l2_cache = l2_cache if strategy_config.l2_enabled else None
        self.strategy = strategy_config
        
        # 缓存失效通知器
        self.invalidation_notifier: Optional[CacheInvalidationNotifier] = None
        if self.l2_cache and strategy_config.invalidation_enabled:
            self.invalidation_notifier = CacheInvalidationNotifier(
                self.l2_cache.redis_client
            )
        
        # 性能统计
        self.l1_hits = 0
        self.l2_hits = 0
        self.total_requests = 0
        
        logger.info(f"混合缓存初始化完成: L1={bool(self.l1_cache)}, L2={bool(self.l2_cache)}")
    
    async def start(self):
        """启动混合缓存服务。"""
        if self.invalidation_notifier:
            await self.invalidation_notifier.start()
            # 订阅失效事件
            self.invalidation_notifier.subscribe(
                "hybrid_cache", 
                self._handle_cache_invalidation
            )
        
        # 启动一致性检查任务
        if self.strategy.consistency_check_interval > 0:
            asyncio.create_task(self._consistency_check_loop())
    
    async def stop(self):
        """停止混合缓存服务。"""
        if self.invalidation_notifier:
            await self.invalidation_notifier.stop()
        
        if self.l2_cache:
            await self.l2_cache.close()
    
    async def _handle_cache_invalidation(self, event_type: str, keys: List[str]):
        """处理缓存失效事件。"""
        if event_type == "delete" and self.l1_cache:
            # 从L1缓存中删除失效的键
            for key in keys:
                try:
                    await self.l1_cache.delete(key)
                    logger.debug(f"从L1缓存删除失效键: {key}")
                except Exception as e:
                    logger.warning(f"删除L1缓存键失败 {key}: {e}")
    
    async def _consistency_check_loop(self):
        """定期一致性检查循环。"""
        while True:
            try:
                await asyncio.sleep(self.strategy.consistency_check_interval)
                await self._check_cache_consistency()
            except Exception as e:
                logger.error(f"缓存一致性检查失败: {e}")
    
    async def _check_cache_consistency(self):
        """检查L1和L2缓存的一致性。"""
        if not (self.l1_cache and self.l2_cache):
            return
        
        try:
            # 随机抽样检查一些键的一致性
            l1_keys = await self.l1_cache.keys()
            if not l1_keys:
                return
            
            # 抽样检查最多10个键
            sample_keys = l1_keys[:min(10, len(l1_keys))]
            inconsistent_keys = []
            
            for key in sample_keys:
                l1_entry = await self.l1_cache.get_entry(key)
                l2_entry = await self.l2_cache.get_entry(key)
                
                # 检查一致性
                if l1_entry and l2_entry:
                    # 比较创建时间，允许小的时间差
                    time_diff = abs(l1_entry.created_at - l2_entry.created_at)
                    if time_diff > 5.0:  # 5秒容忍度
                        inconsistent_keys.append(key)
                elif l1_entry and not l2_entry:
                    # L1有但L2没有，可能L2已过期
                    inconsistent_keys.append(key)
            
            if inconsistent_keys:
                logger.warning(f"发现缓存不一致的键: {inconsistent_keys}")
                # 删除不一致的L1缓存项，强制从L2重新加载
                for key in inconsistent_keys:
                    await self.l1_cache.delete(key)
                    
        except Exception as e:
            logger.error(f"缓存一致性检查过程出错: {e}")
    
    async def get(self, key: str) -> Optional[Any]:
        """获取缓存值，实现L1->L2->数据源的查询链。"""
        self.total_requests += 1
        
        # 尝试从L1缓存获取
        if self.l1_cache:
            l1_value = await self.l1_cache.get(key)
            if l1_value is not None:
                self.l1_hits += 1
                self.stats.cache_hits += 1
                return l1_value
        
        # L1未命中，尝试从L2缓存获取
        if self.l2_cache and self.strategy.l2_fallback_on_l1_miss:
            l2_value = await self.l2_cache.get(key)
            if l2_value is not None:
                self.l2_hits += 1
                self.stats.cache_hits += 1
                
                # 回写到L1缓存（如果启用）
                if self.l1_cache:
                    # 获取L2的TTL信息
                    l2_entry = await self.l2_cache.get_entry(key)
                    ttl = None
                    if l2_entry and l2_entry.ttl_seconds:
                        remaining_ttl = l2_entry.ttl_seconds - l2_entry.age_seconds
                        ttl = int(max(1, remaining_ttl))  # 至少保留1秒
                    
                    await self.l1_cache.set(key, l2_value, ttl)
                
                return l2_value
        
        # 缓存完全未命中
        self.stats.cache_misses += 1
        return None
    
    async def set(
        self,
        key: str,
        value: Any,
        ttl_seconds: Optional[int] = None
    ) -> bool:
        """设置缓存值，实现写穿透或写回策略。"""
        success = True
        
        if self.strategy.write_through:
            # 写穿透模式：同时写入L1和L2
            l1_success = True
            l2_success = True
            
            if self.l1_cache:
                l1_success = await self.l1_cache.set(key, value, ttl_seconds)
            
            if self.l2_cache:
                l2_success = await self.l2_cache.set(key, value, ttl_seconds)
            
            success = l1_success or l2_success  # 至少一个成功
        else:
            # 写回模式：优先写入L1，后台异步写入L2
            if self.l1_cache:
                success = await self.l1_cache.set(key, value, ttl_seconds)
            
            # 异步写入L2
            if self.l2_cache and success:
                asyncio.create_task(
                    self.l2_cache.set(key, value, ttl_seconds)
                )
        
        return success
    
    async def delete(self, key: str) -> bool:
        """删除缓存项，同时从L1和L2删除并发送失效通知。"""
        l1_success = True
        l2_success = True
        
        if self.l1_cache:
            l1_success = await self.l1_cache.delete(key)
        
        if self.l2_cache:
            l2_success = await self.l2_cache.delete(key)
            
            # 发送失效通知
            if self.invalidation_notifier and l2_success:
                await self.invalidation_notifier.publish_invalidation("delete", [key])
        
        return l1_success or l2_success
    
    async def exists(self, key: str) -> bool:
        """检查缓存项是否存在。"""
        # 优先检查L1
        if self.l1_cache and await self.l1_cache.exists(key):
            return True
        
        # 然后检查L2
        if self.l2_cache and await self.l2_cache.exists(key):
            return True
        
        return False
    
    async def clear(self) -> bool:
        """清空所有缓存。"""
        l1_success = True
        l2_success = True
        
        if self.l1_cache:
            l1_success = await self.l1_cache.clear()
        
        if self.l2_cache:
            l2_success = await self.l2_cache.clear()
            
            # 发送批量失效通知
            if self.invalidation_notifier:
                await self.invalidation_notifier.publish_invalidation("clear_all", [])
        
        # 重置统计信息
        self.l1_hits = 0
        self.l2_hits = 0
        self.total_requests = 0
        
        return l1_success and l2_success
    
    async def keys(self, pattern: Optional[str] = None) -> List[str]:
        """获取所有缓存键，合并L1和L2的结果。"""
        all_keys = set()
        
        if self.l1_cache:
            l1_keys = await self.l1_cache.keys(pattern)
            all_keys.update(l1_keys)
        
        if self.l2_cache:
            l2_keys = await self.l2_cache.keys(pattern)
            all_keys.update(l2_keys)
        
        return list(all_keys)
    
    async def size(self) -> int:
        """获取缓存项数量，以L2为准。"""
        if self.l2_cache:
            return await self.l2_cache.size()
        elif self.l1_cache:
            return await self.l1_cache.size()
        else:
            return 0
    
    async def cleanup_expired(self) -> int:
        """清理过期的缓存项。"""
        total_cleaned = 0
        
        if self.l1_cache:
            l1_cleaned = await self.l1_cache.cleanup_expired()
            total_cleaned += l1_cleaned
        
        if self.l2_cache:
            l2_cleaned = await self.l2_cache.cleanup_expired()
            total_cleaned += l2_cleaned
        
        return total_cleaned
    
    async def get_entry(self, key: str) -> Optional[CacheEntry]:
        """获取完整的缓存项信息，优先从L2获取。"""
        # 优先从L2获取更完整的信息
        if self.l2_cache:
            entry = await self.l2_cache.get_entry(key)
            if entry:
                return entry
        
        # 回退到L1
        if self.l1_cache:
            return await self.l1_cache.get_entry(key)
        
        return None
    
    async def get_stats(self) -> CacheStats:
        """获取混合缓存统计信息。"""
        # 合并L1和L2的统计信息
        combined_stats = CacheStats()
        
        if self.l1_cache:
            l1_stats = await self.l1_cache.get_stats()
            combined_stats.total_entries += l1_stats.total_entries
            combined_stats.total_size_bytes += l1_stats.total_size_bytes
            combined_stats.expired_entries_cleaned += l1_stats.expired_entries_cleaned
            combined_stats.evicted_entries += l1_stats.evicted_entries
        
        if self.l2_cache:
            l2_stats = await self.l2_cache.get_stats()
            combined_stats.total_entries += l2_stats.total_entries
            combined_stats.total_size_bytes += l2_stats.total_size_bytes
            combined_stats.expired_entries_cleaned += l2_stats.expired_entries_cleaned
        
        # 使用混合缓存自己的请求统计
        combined_stats.total_requests = self.total_requests
        combined_stats.cache_hits = self.l1_hits + self.l2_hits
        combined_stats.cache_misses = self.total_requests - combined_stats.cache_hits
        
        return combined_stats
    
    async def get_detailed_info(self) -> Dict[str, Any]:
        """获取详细的混合缓存信息。"""
        info = await self.get_info()
        
        # 添加混合缓存特有的信息
        info.update({
            "cache_type": "hybrid",
            "l1_enabled": bool(self.l1_cache),
            "l2_enabled": bool(self.l2_cache),
            "l1_hits": self.l1_hits,
            "l2_hits": self.l2_hits,
            "total_requests": self.total_requests,
            "l1_hit_rate": self.l1_hits / max(1, self.total_requests),
            "l2_hit_rate": self.l2_hits / max(1, self.total_requests),
            "strategy": {
                "write_through": self.strategy.write_through,
                "read_through": self.strategy.read_through,
                "invalidation_enabled": self.strategy.invalidation_enabled
            }
        })
        
        # 添加L1缓存信息
        if self.l1_cache:
            l1_info = await self.l1_cache.get_info()
            info["l1_cache"] = l1_info
        
        # 添加L2缓存信息
        if self.l2_cache:
            l2_info = await self.l2_cache.get_info()
            info["l2_cache"] = l2_info
        
        return info


def create_hybrid_cache(config: CacheConfig) -> HybridCache:
    """创建混合缓存实例的工厂函数。"""
    from .memory import create_lru_memory_cache
    from .redis import create_redis_cache
    
    # 创建L1内存缓存（小容量，高性能）
    l1_config = CacheConfig(
        enabled=True,
        max_entries=min(1000, config.max_entries // 10),  # L1容量是总容量的1/10
        max_size_bytes=min(10 * 1024 * 1024, config.max_size_bytes // 10),
        default_ttl_seconds=config.default_ttl_seconds,
        cleanup_interval_seconds=60  # 更频繁的清理
    )
    l1_cache = create_lru_memory_cache(l1_config)
    
    # 创建L2 Redis缓存
    l2_cache = create_redis_cache(config)
    
    # 创建策略配置
    strategy_config = CacheStrategyConfig(
        l1_enabled=True,
        l2_enabled=True,
        write_through=True,
        read_through=True,
        l1_max_entries=l1_config.max_entries,
        l2_fallback_on_l1_miss=True,
        invalidation_enabled=True,
        consistency_check_interval=300
    )
    
    return HybridCache(l1_cache, l2_cache, strategy_config)