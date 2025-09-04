"""
监控和指标收集模块。

提供Prometheus指标收集、性能监控和系统状态跟踪功能。
"""

from .metrics import MetricsRegistry, get_metrics_registry
from .middleware import PrometheusMiddleware, setup_monitoring_middleware
from .collector import (
    ConnectionPoolCollector,
    QueryPerformanceCollector,
    APIMetricsCollector
)
from .cache_collector import (
    CacheMetricsCollector,
    get_cache_collector,
    initialize_cache_collector,
    shutdown_cache_collector
)

__all__ = [
    # 核心组件
    "MetricsRegistry",
    "get_metrics_registry",
    
    # 中间件
    "PrometheusMiddleware", 
    "setup_monitoring_middleware",
    
    # 收集器
    "ConnectionPoolCollector",
    "QueryPerformanceCollector", 
    "APIMetricsCollector",
    "CacheMetricsCollector",
    "get_cache_collector",
    "initialize_cache_collector",
    "shutdown_cache_collector"
]