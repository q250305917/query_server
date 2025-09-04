"""
缓存配置模型。

定义缓存系统的配置参数和选项。
"""

from typing import Optional, Dict, Any
from dataclasses import dataclass, field
from enum import Enum


class CacheBackendType(str, Enum):
    """缓存后端类型枚举。"""
    MEMORY = "memory"      # 内存缓存
    REDIS = "redis"        # Redis缓存
    MEMCACHED = "memcached"  # Memcached缓存
    HYBRID = "hybrid"      # 混合缓存


class EvictionPolicy(str, Enum):
    """缓存淘汰策略枚举。"""
    LRU = "lru"           # 最近最少使用
    LFU = "lfu"           # 最少使用频率
    FIFO = "fifo"         # 先进先出
    RANDOM = "random"     # 随机淘汰


@dataclass
class CacheConfig:
    """缓存配置类。"""
    
    # 基本配置
    enabled: bool = True                           # 是否启用缓存
    backend_type: CacheBackendType = CacheBackendType.MEMORY  # 后端类型
    default_ttl_seconds: Optional[int] = 3600     # 默认TTL（秒）
    
    # 内存缓存配置
    max_entries: int = 10000                       # 最大缓存项数
    max_size_bytes: int = 100 * 1024 * 1024       # 最大缓存大小（100MB）
    eviction_policy: EvictionPolicy = EvictionPolicy.LRU  # 淘汰策略
    
    # TTL和清理配置
    cleanup_interval_seconds: int = 300           # 清理间隔（秒）
    expire_check_probability: float = 0.1        # 过期检查概率
    
    # 性能配置
    enable_stats: bool = True                     # 是否启用统计
    enable_monitoring: bool = True                # 是否启用监控
    
    # 预热配置
    enable_warmup: bool = False                   # 是否启用预热
    warmup_queries: list[str] = field(default_factory=list)  # 预热查询列表
    
    # Redis配置（当backend_type为REDIS时使用）
    redis_config: Optional[Dict[str, Any]] = None # Redis详细配置
    
    # 高级配置
    compression_enabled: bool = False             # 是否启用压缩
    compression_threshold_bytes: int = 1024       # 压缩阈值
    serialization_format: str = "pickle"         # 序列化格式
    
    # 调试配置
    debug_mode: bool = False                      # 调试模式
    log_cache_operations: bool = False            # 是否记录缓存操作日志
    
    @classmethod
    def create_development_config(cls) -> 'CacheConfig':
        """创建开发环境配置。"""
        return cls(
            enabled=True,
            backend_type=CacheBackendType.MEMORY,
            default_ttl_seconds=600,  # 10分钟
            max_entries=1000,
            max_size_bytes=10 * 1024 * 1024,  # 10MB
            cleanup_interval_seconds=60,
            debug_mode=True,
            log_cache_operations=True
        )
    
    @classmethod
    def create_production_config(cls) -> 'CacheConfig':
        """创建生产环境配置。"""
        return cls(
            enabled=True,
            backend_type=CacheBackendType.MEMORY,
            default_ttl_seconds=3600,  # 1小时
            max_entries=50000,
            max_size_bytes=500 * 1024 * 1024,  # 500MB
            cleanup_interval_seconds=300,
            enable_warmup=True,
            compression_enabled=True,
            compression_threshold_bytes=2048,
            debug_mode=False,
            log_cache_operations=False
        )
    
    @classmethod
    def create_redis_config(
        cls,
        host: str = "localhost",
        port: int = 6379,
        db: int = 0,
        password: Optional[str] = None,
        max_connections: int = 20,
        socket_timeout: float = 2.0,
        key_prefix: str = "uqa_cache:",
        serializer: str = "pickle"
    ) -> 'CacheConfig':
        """创建Redis缓存配置。"""
        redis_config = {
            "host": host,
            "port": port,
            "db": db,
            "password": password,
            "key_prefix": key_prefix,
            "max_connections": max_connections,
            "socket_timeout": socket_timeout,
            "socket_connect_timeout": socket_timeout,
            "retry_on_timeout": True,
            "serializer": serializer,
            "health_check_interval": 30.0
        }
        
        return cls(
            enabled=True,
            backend_type=CacheBackendType.REDIS,
            redis_config=redis_config,
            default_ttl_seconds=3600,
            compression_enabled=False,  # Redis序列化已处理
            serialization_format=serializer
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。"""
        return {
            "enabled": self.enabled,
            "backend_type": self.backend_type.value,
            "default_ttl_seconds": self.default_ttl_seconds,
            "max_entries": self.max_entries,
            "max_size_bytes": self.max_size_bytes,
            "eviction_policy": self.eviction_policy.value,
            "cleanup_interval_seconds": self.cleanup_interval_seconds,
            "expire_check_probability": self.expire_check_probability,
            "enable_stats": self.enable_stats,
            "enable_monitoring": self.enable_monitoring,
            "enable_warmup": self.enable_warmup,
            "warmup_queries": self.warmup_queries,
            "redis_config": self.redis_config,
            "compression_enabled": self.compression_enabled,
            "compression_threshold_bytes": self.compression_threshold_bytes,
            "serialization_format": self.serialization_format,
            "debug_mode": self.debug_mode,
            "log_cache_operations": self.log_cache_operations
        }
    
    def validate(self) -> list[str]:
        """
        验证配置的有效性。
        
        Returns:
            验证错误列表，空列表表示配置有效
        """
        errors = []
        
        # 验证基本配置
        if self.max_entries <= 0:
            errors.append("max_entries必须大于0")
        
        if self.max_size_bytes <= 0:
            errors.append("max_size_bytes必须大于0")
        
        if self.default_ttl_seconds is not None and self.default_ttl_seconds <= 0:
            errors.append("default_ttl_seconds必须大于0或为None")
        
        if self.cleanup_interval_seconds <= 0:
            errors.append("cleanup_interval_seconds必须大于0")
        
        if not (0.0 <= self.expire_check_probability <= 1.0):
            errors.append("expire_check_probability必须在0.0到1.0之间")
        
        # 验证Redis配置
        if self.backend_type == CacheBackendType.REDIS:
            if not self.redis_config:
                errors.append("Redis后端需要配置redis_config")
            else:
                redis_cfg = self.redis_config
                if not redis_cfg.get("host"):
                    errors.append("Redis配置需要host参数")
                
                port = redis_cfg.get("port", 6379)
                if not (1 <= port <= 65535):
                    errors.append("Redis端口必须在1到65535之间")
                
                db = redis_cfg.get("db", 0)
                if not (0 <= db <= 15):
                    errors.append("Redis数据库编号必须在0到15之间")
                
                max_connections = redis_cfg.get("max_connections", 20)
                if max_connections <= 0:
                    errors.append("Redis最大连接数必须大于0")
                
                socket_timeout = redis_cfg.get("socket_timeout", 2.0)
                if socket_timeout <= 0:
                    errors.append("Redis套接字超时时间必须大于0")
        
        # 验证压缩配置
        if self.compression_threshold_bytes <= 0:
            errors.append("compression_threshold_bytes必须大于0")
        
        # 验证序列化格式
        supported_formats = ["pickle", "json", "msgpack"]
        if self.serialization_format not in supported_formats:
            errors.append(f"serialization_format必须是{supported_formats}之一")
        
        return errors
    
    def is_valid(self) -> bool:
        """
        检查配置是否有效。
        
        Returns:
            配置是否有效
        """
        return len(self.validate()) == 0