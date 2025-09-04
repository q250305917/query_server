"""
系统弹性和容错模块

提供错误处理、熔断器、降级策略等系统弹性功能。
Epic 2 Story 2.5 实现。
"""

from .exceptions import (
    SystemError, ServiceError, ResourceError, ValidationError,
    CircuitBreakerError, DegradationError, TimeoutError, RateLimitError
)
from .circuit_breaker import CircuitBreaker, CircuitState, CircuitBreakerConfig
from .degradation import DegradationStrategy, CacheDegradation, DefaultValueDegradation
from .error_handler import ErrorHandler, ErrorContext, ErrorResponse
from .monitoring import ErrorMonitor, ErrorStats, AlertManager, AlertRule, AlertLevel
from .recovery import RecoveryStrategy, ExponentialBackoffRecovery, LinearRecovery, RetryConfig
from .manager import ResilienceManager, ResilienceConfig, ResilienceMode, get_resilience_manager

__all__ = [
    # 异常类
    'SystemError',
    'ServiceError', 
    'ResourceError',
    'ValidationError',
    'CircuitBreakerError',
    'DegradationError',
    'TimeoutError',
    'RateLimitError',
    
    # 熔断器
    'CircuitBreaker',
    'CircuitState',
    'CircuitBreakerConfig',
    
    # 降级策略
    'DegradationStrategy',
    'CacheDegradation',
    'DefaultValueDegradation',
    
    # 错误处理
    'ErrorHandler',
    'ErrorContext',
    'ErrorResponse',
    
    # 监控和统计
    'ErrorMonitor',
    'ErrorStats',
    'AlertManager',
    'AlertRule',
    'AlertLevel',
    
    # 恢复策略
    'RecoveryStrategy',
    'ExponentialBackoffRecovery',
    'LinearRecovery',
    'RetryConfig',
    
    # 管理器
    'ResilienceManager',
    'ResilienceConfig',
    'ResilienceMode',
    'get_resilience_manager',
]

__version__ = "2.5.0"