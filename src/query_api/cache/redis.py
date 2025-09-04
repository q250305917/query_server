"""
Redis缓存后端实现。

提供基于Redis的分布式缓存后端，支持持久化、集群部署和高可用。
"""

import json
import time
import pickle
import logging
from typing import Optional, Any, Dict, List
from datetime import datetime

import redis.asyncio as redis
from redis.asyncio import ConnectionPool, Redis
from redis.exceptions import RedisError, ConnectionError, TimeoutError

from .base import CacheBackend, CacheEntry, CacheStats, CacheStatus
from .config import CacheConfig

# 配置日志
logger = logging.getLogger(__name__)


class RedisCache(CacheBackend):
    """基于Redis的缓存后端实现。"""
    
    def __init__(
        self,
        host: str = "localhost",
        port: int = 6379,
        db: int = 0,
        password: Optional[str] = None,
        key_prefix: str = "cache:",
        max_connections: int = 20,
        socket_timeout: float = 2.0,
        socket_connect_timeout: float = 2.0,
        retry_on_timeout: bool = True,
        serializer: str = "pickle",  # 支持 "pickle" 或 "json"
        name: str = "redis_cache"
    ):
        """
        初始化Redis缓存后端。
        
        Args:
            host: Redis服务器主机
            port: Redis服务器端口
            db: Redis数据库编号
            password: Redis密码
            key_prefix: 缓存键前缀
            max_connections: 最大连接数
            socket_timeout: 套接字超时时间
            socket_connect_timeout: 连接超时时间
            retry_on_timeout: 超时时是否重试
            serializer: 序列化方式
            name: 缓存后端名称
        """
        super().__init__(name)
        
        self.host = host
        self.port = port
        self.db = db
        self.password = password
        self.key_prefix = key_prefix
        self.serializer = serializer
        
        # 创建连接池
        self.pool = ConnectionPool(
            host=host,
            port=port,
            db=db,
            password=password,
            max_connections=max_connections,
            socket_timeout=socket_timeout,
            socket_connect_timeout=socket_connect_timeout,
            retry_on_timeout=retry_on_timeout,
            decode_responses=False  # 使用二进制模式支持pickle
        )
        
        # 创建Redis客户端
        self.redis_client: Optional[Redis] = None
        self._connected = False
        
    async def _ensure_connected(self) -> bool:
        """确保Redis连接可用。"""
        if self.redis_client is None:
            try:
                self.redis_client = Redis(connection_pool=self.pool)
                await self.redis_client.ping()
                self._connected = True
                logger.info(f"Redis缓存后端连接成功: {self.host}:{self.port}/{self.db}")
                return True
            except Exception as e:
                logger.error(f"Redis连接失败: {e}")
                self._connected = False
                return False
        
        if not self._connected:
            try:
                await self.redis_client.ping()
                self._connected = True
                return True
            except Exception as e:
                logger.warning(f"Redis连接检查失败: {e}")
                self._connected = False
                return False
        
        return True
    
    def _serialize_value(self, value: Any) -> bytes:
        """序列化缓存值。"""
        if self.serializer == "pickle":
            return pickle.dumps(value)
        elif self.serializer == "json":
            return json.dumps(value).encode('utf-8')
        else:
            raise ValueError(f"不支持的序列化方式: {self.serializer}")
    
    def _deserialize_value(self, data: bytes) -> Any:
        """反序列化缓存值。"""
        try:
            if self.serializer == "pickle":
                return pickle.loads(data)
            elif self.serializer == "json":
                return json.loads(data.decode('utf-8'))
            else:
                raise ValueError(f"不支持的序列化方式: {self.serializer}")
        except Exception as e:
            logger.error(f"缓存值反序列化失败: {e}")
            return None
    
    def _make_key(self, key: str) -> str:
        """生成完整的缓存键名。"""
        return f"{self.key_prefix}{key}"
    
    def _make_entry_key(self, key: str) -> str:
        """生成缓存项元数据键名。"""
        return f"{self.key_prefix}entry:{key}"
    
    async def get(self, key: str) -> Optional[Any]:
        """获取缓存值。"""
        if not self.enabled or not await self._ensure_connected():
            return None
        
        try:
            cache_key = self._make_key(key)
            data = await self.redis_client.get(cache_key)
            
            if data is None:
                return None
            
            return self._deserialize_value(data)
            
        except Exception as e:
            logger.error(f"Redis GET操作失败 key={key}: {e}")
            self.stats.cache_errors += 1
            return None
    
    async def set(
        self,
        key: str,
        value: Any,
        ttl_seconds: Optional[int] = None
    ) -> bool:
        """设置缓存值。"""
        if not self.enabled or not await self._ensure_connected():
            return False
        
        try:
            cache_key = self._make_key(key)
            entry_key = self._make_entry_key(key)
            
            # 序列化缓存值
            serialized_value = self._serialize_value(value)
            
            # 创建缓存项元数据
            current_time = time.time()
            entry = CacheEntry(
                key=key,
                value=value,  # 注意：这里存储原始值，实际存储时会序列化
                created_at=current_time,
                accessed_at=current_time,
                ttl_seconds=ttl_seconds,
                size_bytes=len(serialized_value)
            )
            
            # 使用管道操作保证原子性
            pipe = self.redis_client.pipeline()
            
            # 设置缓存值
            if ttl_seconds:
                pipe.setex(cache_key, ttl_seconds, serialized_value)
                pipe.setex(entry_key, ttl_seconds, self._serialize_value(entry.to_dict()))
            else:
                pipe.set(cache_key, serialized_value)
                pipe.set(entry_key, self._serialize_value(entry.to_dict()))
            
            await pipe.execute()
            
            # 更新统计信息
            self.stats.total_entries += 1
            self.stats.total_size_bytes += entry.size_bytes
            
            return True
            
        except Exception as e:
            logger.error(f"Redis SET操作失败 key={key}: {e}")
            self.stats.cache_errors += 1
            return False
    
    async def delete(self, key: str) -> bool:
        """删除缓存项。"""
        if not self.enabled or not await self._ensure_connected():
            return False
        
        try:
            cache_key = self._make_key(key)
            entry_key = self._make_entry_key(key)
            
            # 获取缓存项大小用于统计更新
            entry_data = await self.redis_client.get(entry_key)
            if entry_data:
                entry_dict = self._deserialize_value(entry_data)
                if entry_dict and isinstance(entry_dict, dict):
                    size_bytes = entry_dict.get('size_bytes', 0)
                    self.stats.total_size_bytes -= size_bytes
            
            # 删除缓存值和元数据
            pipe = self.redis_client.pipeline()
            pipe.delete(cache_key)
            pipe.delete(entry_key)
            result = await pipe.execute()
            
            deleted_count = sum(result)
            if deleted_count > 0:
                self.stats.total_entries -= 1
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Redis DELETE操作失败 key={key}: {e}")
            self.stats.cache_errors += 1
            return False
    
    async def exists(self, key: str) -> bool:
        """检查缓存项是否存在。"""
        if not self.enabled or not await self._ensure_connected():
            return False
        
        try:
            cache_key = self._make_key(key)
            return bool(await self.redis_client.exists(cache_key))
            
        except Exception as e:
            logger.error(f"Redis EXISTS操作失败 key={key}: {e}")
            self.stats.cache_errors += 1
            return False
    
    async def clear(self) -> bool:
        """清空所有缓存。"""
        if not self.enabled or not await self._ensure_connected():
            return False
        
        try:
            # 获取所有匹配前缀的键
            pattern = f"{self.key_prefix}*"
            keys = await self.redis_client.keys(pattern)
            
            if keys:
                await self.redis_client.delete(*keys)
            
            # 重置统计信息
            self.stats.total_entries = 0
            self.stats.total_size_bytes = 0
            
            logger.info(f"Redis缓存清空成功，删除 {len(keys)} 个键")
            return True
            
        except Exception as e:
            logger.error(f"Redis CLEAR操作失败: {e}")
            self.stats.cache_errors += 1
            return False
    
    async def keys(self, pattern: Optional[str] = None) -> List[str]:
        """获取所有缓存键。"""
        if not self.enabled or not await self._ensure_connected():
            return []
        
        try:
            # 构建搜索模式
            if pattern:
                search_pattern = f"{self.key_prefix}{pattern}"
            else:
                search_pattern = f"{self.key_prefix}*"
            
            # 排除元数据键
            search_pattern = search_pattern.replace(f"{self.key_prefix}entry:", "")
            
            redis_keys = await self.redis_client.keys(search_pattern)
            
            # 过滤掉元数据键并移除前缀
            result = []
            entry_prefix = f"{self.key_prefix}entry:"
            
            for redis_key in redis_keys:
                key_str = redis_key.decode('utf-8') if isinstance(redis_key, bytes) else redis_key
                if not key_str.startswith(entry_prefix):
                    # 移除前缀
                    clean_key = key_str[len(self.key_prefix):]
                    result.append(clean_key)
            
            return result
            
        except Exception as e:
            logger.error(f"Redis KEYS操作失败: {e}")
            self.stats.cache_errors += 1
            return []
    
    async def size(self) -> int:
        """获取缓存项数量。"""
        if not self.enabled or not await self._ensure_connected():
            return 0
        
        try:
            # 获取所有非元数据键的数量
            pattern = f"{self.key_prefix}*"
            all_keys = await self.redis_client.keys(pattern)
            
            # 过滤掉元数据键
            entry_prefix = f"{self.key_prefix}entry:"
            count = 0
            
            for key in all_keys:
                key_str = key.decode('utf-8') if isinstance(key, bytes) else key
                if not key_str.startswith(entry_prefix):
                    count += 1
            
            return count
            
        except Exception as e:
            logger.error(f"Redis SIZE操作失败: {e}")
            self.stats.cache_errors += 1
            return 0
    
    async def cleanup_expired(self) -> int:
        """清理过期的缓存项。"""
        if not self.enabled or not await self._ensure_connected():
            return 0
        
        try:
            # Redis自动处理TTL过期，这里主要用于统计
            # 获取当前实际大小并更新统计
            current_size = await self.size()
            cleaned_count = max(0, self.stats.total_entries - current_size)
            
            if cleaned_count > 0:
                self.stats.total_entries = current_size
                self.stats.expired_entries_cleaned += cleaned_count
                logger.debug(f"Redis自动清理了 {cleaned_count} 个过期缓存项")
            
            return cleaned_count
            
        except Exception as e:
            logger.error(f"Redis清理过期项操作失败: {e}")
            self.stats.cache_errors += 1
            return 0
    
    async def get_entry(self, key: str) -> Optional[CacheEntry]:
        """获取完整的缓存项信息。"""
        if not self.enabled or not await self._ensure_connected():
            return None
        
        try:
            entry_key = self._make_entry_key(key)
            entry_data = await self.redis_client.get(entry_key)
            
            if entry_data is None:
                return None
            
            entry_dict = self._deserialize_value(entry_data)
            if not entry_dict or not isinstance(entry_dict, dict):
                return None
            
            # 重构CacheEntry对象
            entry = CacheEntry(
                key=entry_dict['key'],
                value=None,  # 延迟加载值
                created_at=datetime.fromisoformat(entry_dict['created_at']).timestamp(),
                accessed_at=datetime.fromisoformat(entry_dict['accessed_at']).timestamp(),
                hit_count=entry_dict['hit_count'],
                ttl_seconds=entry_dict['ttl_seconds'],
                size_bytes=entry_dict['size_bytes'],
                metadata=entry_dict.get('metadata', {})
            )
            
            return entry
            
        except Exception as e:
            logger.error(f"Redis GET_ENTRY操作失败 key={key}: {e}")
            self.stats.cache_errors += 1
            return None
    
    async def get_stats(self) -> CacheStats:
        """获取缓存统计信息。"""
        # 刷新实时统计
        await self.cleanup_expired()
        return self.stats
    
    async def health_check(self) -> Dict[str, Any]:
        """健康检查。"""
        try:
            connected = await self._ensure_connected()
            
            if not connected:
                return {
                    "status": "unhealthy",
                    "connected": False,
                    "error": "无法连接到Redis服务器"
                }
            
            # 测试基本操作
            test_key = f"_health_check_{int(time.time())}"
            await self.redis_client.set(test_key, "ok", ex=60)
            result = await self.redis_client.get(test_key)
            await self.redis_client.delete(test_key)
            
            if result != b"ok":
                return {
                    "status": "unhealthy",
                    "connected": True,
                    "error": "Redis读写测试失败"
                }
            
            # 获取Redis信息
            redis_info = await self.redis_client.info("server")
            
            return {
                "status": "healthy",
                "connected": True,
                "redis_version": redis_info.get("redis_version"),
                "used_memory": redis_info.get("used_memory_human"),
                "connected_clients": redis_info.get("connected_clients"),
                "ops_per_sec": redis_info.get("instantaneous_ops_per_sec")
            }
            
        except Exception as e:
            return {
                "status": "unhealthy",
                "connected": False,
                "error": str(e)
            }
    
    async def close(self) -> None:
        """关闭Redis连接。"""
        if self.redis_client:
            try:
                await self.redis_client.close()
                logger.info("Redis连接已关闭")
            except Exception as e:
                logger.error(f"关闭Redis连接失败: {e}")
            finally:
                self.redis_client = None
                self._connected = False


def create_redis_cache(config: CacheConfig) -> RedisCache:
    """创建Redis缓存实例的工厂函数。"""
    redis_config = config.redis_config or {}
    
    return RedisCache(
        host=redis_config.get("host", "localhost"),
        port=redis_config.get("port", 6379),
        db=redis_config.get("db", 0),
        password=redis_config.get("password"),
        key_prefix=redis_config.get("key_prefix", "cache:"),
        max_connections=redis_config.get("max_connections", 20),
        socket_timeout=redis_config.get("socket_timeout", 2.0),
        socket_connect_timeout=redis_config.get("socket_connect_timeout", 2.0),
        retry_on_timeout=redis_config.get("retry_on_timeout", True),
        serializer=redis_config.get("serializer", "pickle"),
        name="redis_cache"
    )