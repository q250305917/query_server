"""
查询结果缓存模块。

提供查询结果的缓存功能，支持LRU、TTL、监控等特性。
"""

from .base import CacheBackend, CacheEntry, CacheStats, CacheStatus
from .memory import LRUMemoryCache
from .manager import CacheManager, get_cache_manager, initialize_cache_manager

# 有选择地导入Redis模块（避免复杂依赖）
try:
    from .redis import RedisCache, create_redis_cache
    _REDIS_AVAILABLE = True
except ImportError:
    _REDIS_AVAILABLE = False
    RedisCache = None
    create_redis_cache = None

# 有选择地导入混合缓存模块（需要Redis支持）
try:
    from .hybrid import HybridCache, create_hybrid_cache, CacheStrategyConfig
    _HYBRID_AVAILABLE = _REDIS_AVAILABLE
except ImportError:
    _HYBRID_AVAILABLE = False
    HybridCache = None
    create_hybrid_cache = None
    CacheStrategyConfig = None
from .fingerprint import QueryFingerprint, QueryContext
from .config import CacheConfig, CacheBackendType, EvictionPolicy
from .management import (
    CacheManagementService,
    CacheOperationType,
    CacheOperationResult,
    get_cache_management_service,
    initialize_cache_management_service,
    shutdown_cache_management_service
)

# 有选择地导入集成模块（避免复杂依赖）
try:
    from .integration import CachedQueryExecutor, QueryCacheMiddleware, create_cached_executor
    _INTEGRATION_AVAILABLE = True
except ImportError:
    _INTEGRATION_AVAILABLE = False
    # 创建占位符以保持API兼容性
    CachedQueryExecutor = None
    QueryCacheMiddleware = None
    create_cached_executor = None

__all__ = [
    # 核心接口
    "CacheBackend",
    "CacheEntry", 
    "CacheStats",
    "CacheStatus",
    
    # 缓存实现
    "LRUMemoryCache",
    "RedisCache",
    "HybridCache",
    "create_redis_cache", 
    "create_hybrid_cache",
    "CacheStrategyConfig",
    
    # 管理器
    "CacheManager",
    "get_cache_manager",
    "initialize_cache_manager",
    
    # 工具
    "QueryFingerprint",
    "QueryContext",
    "CacheConfig",
    "CacheBackendType",
    "EvictionPolicy",
    
    # 集成组件
    "CachedQueryExecutor",
    "QueryCacheMiddleware",
    "create_cached_executor",
    
    # 高级管理
    "CacheManagementService",
    "CacheOperationType", 
    "CacheOperationResult",
    "get_cache_management_service",
    "initialize_cache_management_service",
    "shutdown_cache_management_service"
]