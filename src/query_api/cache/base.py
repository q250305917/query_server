"""
缓存系统基础抽象接口。

定义缓存后端的通用接口和数据结构。
"""

import time
from abc import ABC, abstractmethod
from typing import Optional, Any, Dict, List, Set
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class CacheStatus(str, Enum):
    """缓存状态枚举。"""
    MISS = "miss"          # 缓存未命中
    HIT = "hit"            # 缓存命中
    EXPIRED = "expired"    # 缓存过期
    ERROR = "error"        # 缓存错误


@dataclass
class CacheEntry:
    """缓存项数据结构。"""
    key: str                           # 缓存键
    value: Any                         # 缓存值
    created_at: float                  # 创建时间戳
    accessed_at: float                 # 最后访问时间戳
    hit_count: int = 0                 # 命中次数
    ttl_seconds: Optional[int] = None  # TTL过期时间（秒）
    size_bytes: int = 0                # 数据大小（字节）
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据
    
    @property
    def is_expired(self) -> bool:
        """检查缓存项是否过期。"""
        if self.ttl_seconds is None:
            return False
        
        age_seconds = time.time() - self.created_at
        return age_seconds > self.ttl_seconds
    
    @property
    def age_seconds(self) -> float:
        """获取缓存项年龄（秒）。"""
        return time.time() - self.created_at
    
    @property
    def last_access_seconds_ago(self) -> float:
        """获取最后访问时间距现在的秒数。"""
        return time.time() - self.accessed_at
    
    def touch(self) -> None:
        """更新最后访问时间并增加命中计数。"""
        self.accessed_at = time.time()
        self.hit_count += 1
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。"""
        return {
            "key": self.key,
            "created_at": datetime.fromtimestamp(self.created_at).isoformat(),
            "accessed_at": datetime.fromtimestamp(self.accessed_at).isoformat(),
            "hit_count": self.hit_count,
            "ttl_seconds": self.ttl_seconds,
            "size_bytes": self.size_bytes,
            "age_seconds": self.age_seconds,
            "is_expired": self.is_expired,
            "metadata": self.metadata
        }


@dataclass
class CacheStats:
    """缓存统计信息。"""
    total_requests: int = 0            # 总请求数
    cache_hits: int = 0                # 缓存命中数
    cache_misses: int = 0              # 缓存未命中数
    cache_errors: int = 0              # 缓存错误数
    total_entries: int = 0             # 总缓存项数
    total_size_bytes: int = 0          # 总缓存大小
    expired_entries_cleaned: int = 0   # 已清理的过期项数
    evicted_entries: int = 0           # 被淘汰的缓存项数
    
    @property
    def hit_rate(self) -> float:
        """缓存命中率。"""
        if self.total_requests == 0:
            return 0.0
        return self.cache_hits / self.total_requests
    
    @property
    def miss_rate(self) -> float:
        """缓存未命中率。"""
        return 1.0 - self.hit_rate
    
    @property
    def error_rate(self) -> float:
        """缓存错误率。"""
        if self.total_requests == 0:
            return 0.0
        return self.cache_errors / self.total_requests
    
    @property
    def average_entry_size_bytes(self) -> float:
        """平均缓存项大小。"""
        if self.total_entries == 0:
            return 0.0
        return self.total_size_bytes / self.total_entries
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。"""
        return {
            "total_requests": self.total_requests,
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
            "cache_errors": self.cache_errors,
            "total_entries": self.total_entries,
            "total_size_bytes": self.total_size_bytes,
            "expired_entries_cleaned": self.expired_entries_cleaned,
            "evicted_entries": self.evicted_entries,
            "hit_rate": self.hit_rate,
            "miss_rate": self.miss_rate,
            "error_rate": self.error_rate,
            "average_entry_size_bytes": self.average_entry_size_bytes
        }


class CacheBackend(ABC):
    """缓存后端抽象基类。"""
    
    def __init__(self, name: str = "cache"):
        """
        初始化缓存后端。
        
        Args:
            name: 缓存后端名称
        """
        self.name = name
        self.stats = CacheStats()
        self.enabled = True
    
    @abstractmethod
    async def get(self, key: str) -> Optional[Any]:
        """
        获取缓存值。
        
        Args:
            key: 缓存键
            
        Returns:
            缓存值，如果不存在或过期则返回None
        """
        pass
    
    @abstractmethod
    async def set(
        self, 
        key: str, 
        value: Any, 
        ttl_seconds: Optional[int] = None
    ) -> bool:
        """
        设置缓存值。
        
        Args:
            key: 缓存键
            value: 缓存值
            ttl_seconds: TTL过期时间（秒）
            
        Returns:
            是否设置成功
        """
        pass
    
    @abstractmethod
    async def delete(self, key: str) -> bool:
        """
        删除缓存项。
        
        Args:
            key: 缓存键
            
        Returns:
            是否删除成功
        """
        pass
    
    @abstractmethod
    async def exists(self, key: str) -> bool:
        """
        检查缓存项是否存在。
        
        Args:
            key: 缓存键
            
        Returns:
            是否存在
        """
        pass
    
    @abstractmethod
    async def clear(self) -> bool:
        """
        清空所有缓存。
        
        Returns:
            是否清空成功
        """
        pass
    
    @abstractmethod
    async def keys(self, pattern: Optional[str] = None) -> List[str]:
        """
        获取所有缓存键。
        
        Args:
            pattern: 键名模式（可选）
            
        Returns:
            缓存键列表
        """
        pass
    
    @abstractmethod
    async def size(self) -> int:
        """
        获取缓存项数量。
        
        Returns:
            缓存项数量
        """
        pass
    
    @abstractmethod
    async def cleanup_expired(self) -> int:
        """
        清理过期的缓存项。
        
        Returns:
            清理的缓存项数量
        """
        pass
    
    @abstractmethod
    async def get_entry(self, key: str) -> Optional[CacheEntry]:
        """
        获取完整的缓存项信息。
        
        Args:
            key: 缓存键
            
        Returns:
            缓存项，如果不存在则返回None
        """
        pass
    
    @abstractmethod 
    async def get_stats(self) -> CacheStats:
        """
        获取缓存统计信息。
        
        Returns:
            缓存统计信息
        """
        pass
    
    async def get_info(self) -> Dict[str, Any]:
        """
        获取缓存后端信息。
        
        Returns:
            缓存后端信息字典
        """
        stats = await self.get_stats()
        return {
            "name": self.name,
            "enabled": self.enabled,
            "backend_type": self.__class__.__name__,
            "stats": stats.to_dict()
        }
    
    def enable(self) -> None:
        """启用缓存。"""
        self.enabled = True
    
    def disable(self) -> None:
        """禁用缓存。"""
        self.enabled = False
    
    async def get_with_status(self, key: str) -> tuple[Optional[Any], CacheStatus]:
        """
        获取缓存值并返回状态。
        
        Args:
            key: 缓存键
            
        Returns:
            (缓存值, 缓存状态)
        """
        if not self.enabled:
            return None, CacheStatus.MISS
        
        try:
            self.stats.total_requests += 1
            
            entry = await self.get_entry(key)
            if entry is None:
                self.stats.cache_misses += 1
                return None, CacheStatus.MISS
            
            if entry.is_expired:
                # 删除过期项
                await self.delete(key)
                self.stats.cache_misses += 1
                return None, CacheStatus.EXPIRED
            
            # 更新访问统计
            entry.touch()
            self.stats.cache_hits += 1
            return entry.value, CacheStatus.HIT
            
        except Exception:
            self.stats.cache_errors += 1
            return None, CacheStatus.ERROR
    
    async def set_with_metadata(
        self, 
        key: str, 
        value: Any, 
        ttl_seconds: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        设置缓存值并包含元数据。
        
        Args:
            key: 缓存键
            value: 缓存值
            ttl_seconds: TTL过期时间（秒）
            metadata: 元数据
            
        Returns:
            是否设置成功
        """
        if not self.enabled:
            return False
        
        try:
            success = await self.set(key, value, ttl_seconds)
            if success and metadata:
                # 如果支持元数据，更新元数据
                entry = await self.get_entry(key)
                if entry:
                    entry.metadata.update(metadata)
            return success
        except Exception:
            return False