"""
Prometheus指标注册中心和管理。

提供统一的指标注册、管理和访问功能。
"""

import time
from typing import Dict, Any, Optional, Set
from prometheus_client import (
    Counter, 
    Histogram, 
    Gauge, 
    CollectorRegistry, 
    generate_latest,
    CONTENT_TYPE_LATEST,
    Info
)
import threading


class MetricsRegistry:
    """Prometheus指标注册中心，管理所有应用指标。"""
    
    def __init__(self, registry: Optional[CollectorRegistry] = None):
        """
        初始化指标注册中心。
        
        Args:
            registry: Prometheus收集器注册表，如果为None则创建新的
        """
        self._registry = registry or CollectorRegistry()
        self._lock = threading.RLock()
        self._metrics: Dict[str, Any] = {}
        
        # 初始化基础指标
        self._init_base_metrics()
    
    def _init_base_metrics(self):
        """初始化基础系统指标。"""
        with self._lock:
            # 应用信息指标
            self._metrics["app_info"] = Info(
                "app_info",
                "应用基本信息",
                registry=self._registry
            )
            self._metrics["app_info"].info({
                "version": "2.0.0",
                "component": "universal_query_api",
                "build_date": str(int(time.time()))
            })
            
            # API请求指标
            self._metrics["http_requests_total"] = Counter(
                "http_requests_total",
                "HTTP请求总数",
                labelnames=["method", "endpoint", "status_code"],
                registry=self._registry
            )
            
            self._metrics["http_request_duration_seconds"] = Histogram(
                "http_request_duration_seconds",
                "HTTP请求响应时间分布（秒）",
                labelnames=["method", "endpoint", "status_code"],
                buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
                registry=self._registry
            )
            
            # 数据库连接池指标
            self._metrics["db_pool_active_connections"] = Gauge(
                "db_pool_active_connections",
                "数据库连接池活跃连接数",
                labelnames=["pool_name", "database_type"],
                registry=self._registry
            )
            
            self._metrics["db_pool_idle_connections"] = Gauge(
                "db_pool_idle_connections", 
                "数据库连接池空闲连接数",
                labelnames=["pool_name", "database_type"],
                registry=self._registry
            )
            
            self._metrics["db_pool_wait_time_seconds"] = Histogram(
                "db_pool_wait_time_seconds",
                "数据库连接获取等待时间分布（秒）",
                labelnames=["pool_name", "database_type"],
                buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.25, 0.5, 1.0],
                registry=self._registry
            )
            
            # 查询执行指标
            self._metrics["query_execution_total"] = Counter(
                "query_execution_total",
                "查询执行总数",
                labelnames=["database_type", "query_type", "status"],
                registry=self._registry
            )
            
            self._metrics["query_execution_duration_seconds"] = Histogram(
                "query_execution_duration_seconds",
                "查询执行时间分布（秒）",
                labelnames=["database_type", "query_type"],
                buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0],
                registry=self._registry
            )
            
            self._metrics["query_result_rows"] = Histogram(
                "query_result_rows",
                "查询结果行数分布",
                labelnames=["database_type", "query_type"],
                buckets=[1, 10, 100, 1000, 10000, 100000, 1000000],
                registry=self._registry
            )
            
            # 错误和异常指标
            self._metrics["errors_total"] = Counter(
                "errors_total",
                "系统错误总数",
                labelnames=["error_type", "component"],
                registry=self._registry
            )
            
            # 系统资源指标
            self._metrics["active_requests"] = Gauge(
                "active_requests",
                "当前活跃请求数",
                registry=self._registry
            )
            
            # 缓存系统指标
            self._metrics["cache_requests_total"] = Counter(
                "cache_requests_total",
                "缓存请求总数",
                labelnames=["cache_backend", "operation", "status"],
                registry=self._registry
            )
            
            self._metrics["cache_hit_ratio"] = Gauge(
                "cache_hit_ratio",
                "缓存命中率（0-1之间）",
                labelnames=["cache_backend"],
                registry=self._registry
            )
            
            self._metrics["cache_entries_total"] = Gauge(
                "cache_entries_total", 
                "当前缓存项总数",
                labelnames=["cache_backend"],
                registry=self._registry
            )
            
            self._metrics["cache_size_bytes"] = Gauge(
                "cache_size_bytes",
                "缓存占用内存大小（字节）",
                labelnames=["cache_backend"],
                registry=self._registry
            )
            
            self._metrics["cache_operation_duration_seconds"] = Histogram(
                "cache_operation_duration_seconds",
                "缓存操作执行时间分布（秒）",
                labelnames=["cache_backend", "operation"],
                buckets=[0.0001, 0.0005, 0.001, 0.005, 0.01, 0.05, 0.1, 0.25, 0.5],
                registry=self._registry
            )
            
            self._metrics["cache_evicted_entries_total"] = Counter(
                "cache_evicted_entries_total",
                "被淘汰的缓存项总数",
                labelnames=["cache_backend", "eviction_reason"],
                registry=self._registry
            )
            
            self._metrics["cache_expired_entries_total"] = Counter(
                "cache_expired_entries_total", 
                "过期缓存项清理总数",
                labelnames=["cache_backend"],
                registry=self._registry
            )
            
            self._metrics["cache_memory_utilization_ratio"] = Gauge(
                "cache_memory_utilization_ratio",
                "缓存内存利用率（0-1之间）",
                labelnames=["cache_backend"],
                registry=self._registry
            )
            
    def get_metric(self, name: str) -> Any:
        """
        获取指定名称的指标。
        
        Args:
            name: 指标名称
            
        Returns:
            指标对象
            
        Raises:
            KeyError: 如果指标不存在
        """
        with self._lock:
            if name not in self._metrics:
                raise KeyError(f"Metric '{name}' not found")
            return self._metrics[name]
    
    def has_metric(self, name: str) -> bool:
        """
        检查指标是否存在。
        
        Args:
            name: 指标名称
            
        Returns:
            如果指标存在返回True，否则返回False
        """
        with self._lock:
            return name in self._metrics
    
    def register_custom_metric(self, name: str, metric: Any) -> None:
        """
        注册自定义指标。
        
        Args:
            name: 指标名称
            metric: 指标对象
            
        Raises:
            ValueError: 如果指标名称已存在
        """
        with self._lock:
            if name in self._metrics:
                raise ValueError(f"Metric '{name}' already exists")
            
            # 确保指标使用正确的注册表
            if hasattr(metric, '_registry') and metric._registry != self._registry:
                raise ValueError(f"Metric '{name}' uses different registry")
            
            self._metrics[name] = metric
    
    def get_metrics_names(self) -> Set[str]:
        """
        获取所有注册的指标名称。
        
        Returns:
            指标名称集合
        """
        with self._lock:
            return set(self._metrics.keys())
    
    def generate_metrics_output(self) -> str:
        """
        生成Prometheus格式的指标输出。
        
        Returns:
            Prometheus格式的指标文本
        """
        return generate_latest(self._registry)
    
    def get_content_type(self) -> str:
        """
        获取指标内容的MIME类型。
        
        Returns:
            Prometheus指标的MIME类型
        """
        return CONTENT_TYPE_LATEST
    
    def record_http_request(
        self, 
        method: str, 
        endpoint: str, 
        status_code: int,
        duration: float
    ) -> None:
        """
        记录HTTP请求指标。
        
        Args:
            method: HTTP方法
            endpoint: API端点
            status_code: HTTP状态码
            duration: 请求处理时间（秒）
        """
        with self._lock:
            # 记录请求计数
            self._metrics["http_requests_total"].labels(
                method=method,
                endpoint=endpoint,
                status_code=str(status_code)
            ).inc()
            
            # 记录响应时间
            self._metrics["http_request_duration_seconds"].labels(
                method=method,
                endpoint=endpoint, 
                status_code=str(status_code)
            ).observe(duration)
    
    def record_query_execution(
        self,
        database_type: str,
        query_type: str,
        status: str,
        duration: float,
        result_rows: Optional[int] = None
    ) -> None:
        """
        记录查询执行指标。
        
        Args:
            database_type: 数据库类型
            query_type: 查询类型
            status: 执行状态
            duration: 执行时间（秒）
            result_rows: 结果行数
        """
        with self._lock:
            # 记录查询计数
            self._metrics["query_execution_total"].labels(
                database_type=database_type,
                query_type=query_type,
                status=status
            ).inc()
            
            # 记录执行时间
            if status == "success":
                self._metrics["query_execution_duration_seconds"].labels(
                    database_type=database_type,
                    query_type=query_type
                ).observe(duration)
                
                # 记录结果行数
                if result_rows is not None:
                    self._metrics["query_result_rows"].labels(
                        database_type=database_type,
                        query_type=query_type
                    ).observe(result_rows)
    
    def update_connection_pool_metrics(
        self,
        pool_name: str,
        database_type: str,
        active_connections: int,
        idle_connections: int
    ) -> None:
        """
        更新连接池指标。
        
        Args:
            pool_name: 连接池名称
            database_type: 数据库类型
            active_connections: 活跃连接数
            idle_connections: 空闲连接数
        """
        with self._lock:
            self._metrics["db_pool_active_connections"].labels(
                pool_name=pool_name,
                database_type=database_type
            ).set(active_connections)
            
            self._metrics["db_pool_idle_connections"].labels(
                pool_name=pool_name,
                database_type=database_type
            ).set(idle_connections)
    
    def record_connection_wait_time(
        self,
        pool_name: str,
        database_type: str,
        wait_time: float
    ) -> None:
        """
        记录连接获取等待时间。
        
        Args:
            pool_name: 连接池名称
            database_type: 数据库类型
            wait_time: 等待时间（秒）
        """
        with self._lock:
            self._metrics["db_pool_wait_time_seconds"].labels(
                pool_name=pool_name,
                database_type=database_type
            ).observe(wait_time)
    
    def record_error(self, error_type: str, component: str) -> None:
        """
        记录系统错误。
        
        Args:
            error_type: 错误类型
            component: 组件名称
        """
        with self._lock:
            self._metrics["errors_total"].labels(
                error_type=error_type,
                component=component
            ).inc()
    
    def set_active_requests(self, count: int) -> None:
        """
        设置当前活跃请求数。
        
        Args:
            count: 请求数量
        """
        with self._lock:
            self._metrics["active_requests"].set(count)
    
    def record_cache_operation(
        self,
        cache_backend: str,
        operation: str,
        status: str,
        duration: Optional[float] = None
    ) -> None:
        """
        记录缓存操作指标。
        
        Args:
            cache_backend: 缓存后端类型 (memory, redis等)
            operation: 操作类型 (get, set, delete, clear等)
            status: 操作状态 (hit, miss, success, error等)
            duration: 操作执行时间（秒）
        """
        with self._lock:
            # 记录缓存请求计数
            self._metrics["cache_requests_total"].labels(
                cache_backend=cache_backend,
                operation=operation,
                status=status
            ).inc()
            
            # 记录操作时间
            if duration is not None:
                self._metrics["cache_operation_duration_seconds"].labels(
                    cache_backend=cache_backend,
                    operation=operation
                ).observe(duration)
    
    def update_cache_metrics(
        self,
        cache_backend: str,
        hit_ratio: float,
        total_entries: int,
        size_bytes: int,
        max_size_bytes: int
    ) -> None:
        """
        更新缓存状态指标。
        
        Args:
            cache_backend: 缓存后端类型
            hit_ratio: 命中率 (0-1之间)
            total_entries: 总缓存项数
            size_bytes: 当前占用字节数
            max_size_bytes: 最大容量字节数
        """
        with self._lock:
            # 更新命中率
            self._metrics["cache_hit_ratio"].labels(
                cache_backend=cache_backend
            ).set(hit_ratio)
            
            # 更新缓存项数量
            self._metrics["cache_entries_total"].labels(
                cache_backend=cache_backend
            ).set(total_entries)
            
            # 更新缓存大小
            self._metrics["cache_size_bytes"].labels(
                cache_backend=cache_backend
            ).set(size_bytes)
            
            # 更新内存利用率
            if max_size_bytes > 0:
                memory_utilization = size_bytes / max_size_bytes
                self._metrics["cache_memory_utilization_ratio"].labels(
                    cache_backend=cache_backend
                ).set(memory_utilization)
    
    def record_cache_eviction(
        self,
        cache_backend: str,
        eviction_reason: str,
        count: int = 1
    ) -> None:
        """
        记录缓存淘汰指标。
        
        Args:
            cache_backend: 缓存后端类型
            eviction_reason: 淘汰原因 (lru, memory_limit, ttl_expired等)
            count: 淘汰的项数
        """
        with self._lock:
            self._metrics["cache_evicted_entries_total"].labels(
                cache_backend=cache_backend,
                eviction_reason=eviction_reason
            ).inc(count)
    
    def record_cache_expiration_cleanup(
        self,
        cache_backend: str,
        expired_count: int
    ) -> None:
        """
        记录缓存过期清理指标。
        
        Args:
            cache_backend: 缓存后端类型
            expired_count: 清理的过期项数量
        """
        with self._lock:
            if expired_count > 0:
                self._metrics["cache_expired_entries_total"].labels(
                    cache_backend=cache_backend
                ).inc(expired_count)


# 全局指标注册中心实例
_global_metrics_registry: Optional[MetricsRegistry] = None
_registry_lock = threading.Lock()


def get_metrics_registry() -> MetricsRegistry:
    """
    获取全局指标注册中心实例。
    
    Returns:
        全局指标注册中心
    """
    global _global_metrics_registry
    
    with _registry_lock:
        if _global_metrics_registry is None:
            _global_metrics_registry = MetricsRegistry()
        return _global_metrics_registry


def initialize_metrics_registry(registry: Optional[MetricsRegistry] = None) -> MetricsRegistry:
    """
    初始化全局指标注册中心。
    
    Args:
        registry: 要设置的注册中心，如果为None则创建新的
        
    Returns:
        设置后的全局指标注册中心
    """
    global _global_metrics_registry
    
    with _registry_lock:
        _global_metrics_registry = registry or MetricsRegistry()
        return _global_metrics_registry