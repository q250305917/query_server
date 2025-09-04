"""
系统弹性相关异常

定义统一的异常处理体系，包括错误分类、错误码和异常上下文。
Epic 2 Story 2.5 实现。
"""

import time
from typing import Any, Dict, Optional, List
from enum import Enum

from ..exceptions import QueryAPIException


class ErrorSeverity(str, Enum):
    """错误严重程度"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ErrorCategory(str, Enum):
    """错误类别"""
    SYSTEM = "system"
    SERVICE = "service"
    RESOURCE = "resource"
    VALIDATION = "validation"
    NETWORK = "network"
    SECURITY = "security"
    BUSINESS = "business"


class ErrorCode(str, Enum):
    """标准错误码"""
    # 系统级错误 (1xxx)
    SYSTEM_ERROR = "1000"
    INTERNAL_ERROR = "1001"
    CONFIGURATION_ERROR = "1002"
    INITIALIZATION_ERROR = "1003"
    
    # 服务级错误 (2xxx)
    SERVICE_UNAVAILABLE = "2000"
    SERVICE_TIMEOUT = "2001"
    SERVICE_OVERLOAD = "2002"
    SERVICE_DEGRADED = "2003"
    
    # 资源级错误 (3xxx)
    RESOURCE_EXHAUSTED = "3000"
    RESOURCE_NOT_FOUND = "3001"
    RESOURCE_LOCKED = "3002"
    RESOURCE_CORRUPTED = "3003"
    
    # 验证级错误 (4xxx)
    VALIDATION_ERROR = "4000"
    INVALID_INPUT = "4001"
    MISSING_PARAMETER = "4002"
    INVALID_FORMAT = "4003"
    
    # 网络级错误 (5xxx)
    NETWORK_ERROR = "5000"
    CONNECTION_ERROR = "5001"
    TIMEOUT_ERROR = "5002"
    DNS_ERROR = "5003"
    
    # 安全级错误 (6xxx)
    SECURITY_ERROR = "6000"
    AUTHENTICATION_ERROR = "6001"
    AUTHORIZATION_ERROR = "6002"
    RATE_LIMIT_ERROR = "6003"
    
    # 业务级错误 (7xxx)
    BUSINESS_ERROR = "7000"
    CIRCUIT_BREAKER_ERROR = "7001"
    DEGRADATION_ERROR = "7002"
    RETRY_EXHAUSTED_ERROR = "7003"


class ResilienceException(QueryAPIException):
    """弹性系统基础异常"""
    
    def __init__(self, 
                 message: str,
                 error_code: ErrorCode = ErrorCode.SYSTEM_ERROR,
                 category: ErrorCategory = ErrorCategory.SYSTEM,
                 severity: ErrorSeverity = ErrorSeverity.MEDIUM,
                 service_name: Optional[str] = None,
                 operation_name: Optional[str] = None,
                 context: Optional[Dict[str, Any]] = None,
                 cause: Optional[Exception] = None):
        super().__init__(message)
        
        self.error_code = error_code
        self.category = category
        self.severity = severity
        self.service_name = service_name
        self.operation_name = operation_name
        self.context = context or {}
        self.cause = cause
        self.timestamp = time.time()
        
        # 生成错误ID
        self.error_id = f"{error_code.value}-{int(self.timestamp * 1000)}"
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        result = {
            'error_id': self.error_id,
            'error_code': self.error_code.value,
            'category': self.category.value,
            'severity': self.severity.value,
            'message': str(self),
            'timestamp': self.timestamp,
            'context': self.context
        }
        
        if self.service_name:
            result['service_name'] = self.service_name
        
        if self.operation_name:
            result['operation_name'] = self.operation_name
        
        if self.cause:
            result['cause'] = {
                'type': type(self.cause).__name__,
                'message': str(self.cause)
            }
        
        return result


class SystemError(ResilienceException):
    """系统级错误"""
    
    def __init__(self, message: str, **kwargs):
        kwargs.setdefault('error_code', ErrorCode.SYSTEM_ERROR)
        kwargs.setdefault('category', ErrorCategory.SYSTEM)
        kwargs.setdefault('severity', ErrorSeverity.HIGH)
        super().__init__(message, **kwargs)


class ServiceError(ResilienceException):
    """服务级错误"""
    
    def __init__(self, message: str, **kwargs):
        kwargs.setdefault('error_code', ErrorCode.SERVICE_UNAVAILABLE)
        kwargs.setdefault('category', ErrorCategory.SERVICE)
        kwargs.setdefault('severity', ErrorSeverity.MEDIUM)
        super().__init__(message, **kwargs)


class ResourceError(ResilienceException):
    """资源级错误"""
    
    def __init__(self, message: str, **kwargs):
        kwargs.setdefault('error_code', ErrorCode.RESOURCE_EXHAUSTED)
        kwargs.setdefault('category', ErrorCategory.RESOURCE)
        kwargs.setdefault('severity', ErrorSeverity.MEDIUM)
        super().__init__(message, **kwargs)


class ValidationError(ResilienceException):
    """验证级错误"""
    
    def __init__(self, message: str, field_name: Optional[str] = None, **kwargs):
        kwargs.setdefault('error_code', ErrorCode.VALIDATION_ERROR)
        kwargs.setdefault('category', ErrorCategory.VALIDATION)
        kwargs.setdefault('severity', ErrorSeverity.LOW)
        
        if field_name:
            kwargs.setdefault('context', {})
            kwargs['context']['field_name'] = field_name
        
        super().__init__(message, **kwargs)


class NetworkError(ResilienceException):
    """网络级错误"""
    
    def __init__(self, message: str, **kwargs):
        kwargs.setdefault('error_code', ErrorCode.NETWORK_ERROR)
        kwargs.setdefault('category', ErrorCategory.NETWORK)
        kwargs.setdefault('severity', ErrorSeverity.MEDIUM)
        super().__init__(message, **kwargs)


class SecurityError(ResilienceException):
    """安全级错误"""
    
    def __init__(self, message: str, **kwargs):
        kwargs.setdefault('error_code', ErrorCode.SECURITY_ERROR)
        kwargs.setdefault('category', ErrorCategory.SECURITY)
        kwargs.setdefault('severity', ErrorSeverity.HIGH)
        super().__init__(message, **kwargs)


class CircuitBreakerError(ResilienceException):
    """熔断器错误"""
    
    def __init__(self, message: str, circuit_name: str, **kwargs):
        kwargs.setdefault('error_code', ErrorCode.CIRCUIT_BREAKER_ERROR)
        kwargs.setdefault('category', ErrorCategory.BUSINESS)
        kwargs.setdefault('severity', ErrorSeverity.MEDIUM)
        
        kwargs.setdefault('context', {})
        kwargs['context']['circuit_name'] = circuit_name
        
        super().__init__(message, **kwargs)


class DegradationError(ResilienceException):
    """降级错误"""
    
    def __init__(self, message: str, degradation_type: str, **kwargs):
        kwargs.setdefault('error_code', ErrorCode.DEGRADATION_ERROR)
        kwargs.setdefault('category', ErrorCategory.BUSINESS)
        kwargs.setdefault('severity', ErrorSeverity.LOW)
        
        kwargs.setdefault('context', {})
        kwargs['context']['degradation_type'] = degradation_type
        
        super().__init__(message, **kwargs)


class TimeoutError(ResilienceException):
    """超时错误"""
    
    def __init__(self, message: str, timeout_seconds: float, **kwargs):
        kwargs.setdefault('error_code', ErrorCode.TIMEOUT_ERROR)
        kwargs.setdefault('category', ErrorCategory.NETWORK)
        kwargs.setdefault('severity', ErrorSeverity.MEDIUM)
        
        kwargs.setdefault('context', {})
        kwargs['context']['timeout_seconds'] = timeout_seconds
        
        super().__init__(message, **kwargs)


class RateLimitError(ResilienceException):
    """限流错误"""
    
    def __init__(self, message: str, limit: int, window_seconds: int, **kwargs):
        kwargs.setdefault('error_code', ErrorCode.RATE_LIMIT_ERROR)
        kwargs.setdefault('category', ErrorCategory.SECURITY)
        kwargs.setdefault('severity', ErrorSeverity.LOW)
        
        kwargs.setdefault('context', {})
        kwargs['context'].update({
            'limit': limit,
            'window_seconds': window_seconds
        })
        
        super().__init__(message, **kwargs)


class ExceptionMapper:
    """异常映射器"""
    
    # 内置异常到弹性异常的映射
    _BUILTIN_MAPPINGS = {
        ConnectionError: NetworkError,
        OSError: SystemError,
        ValueError: ValidationError,
        KeyError: ValidationError,
        TypeError: ValidationError,
        PermissionError: SecurityError,
        FileNotFoundError: ResourceError,
        MemoryError: ResourceError,
    }
    
    # 自定义映射
    _custom_mappings: Dict[type, type] = {}
    
    @classmethod
    def map_exception(cls, exception: Exception) -> ResilienceException:
        """
        将标准异常映射为弹性异常
        
        Args:
            exception: 原始异常
            
        Returns:
            映射后的弹性异常
        """
        exc_type = type(exception)
        
        # 如果已经是弹性异常，直接返回
        if isinstance(exception, ResilienceException):
            return exception
        
        # 查找自定义映射
        if exc_type in cls._custom_mappings:
            mapped_class = cls._custom_mappings[exc_type]
            return mapped_class(
                str(exception),
                cause=exception
            )
        
        # 查找内置映射
        if exc_type in cls._BUILTIN_MAPPINGS:
            mapped_class = cls._BUILTIN_MAPPINGS[exc_type]
            return mapped_class(
                str(exception),
                cause=exception
            )
        
        # 默认映射为系统错误
        return SystemError(
            f"未映射的异常: {exc_type.__name__}: {exception}",
            cause=exception
        )
    
    @classmethod
    def register_mapping(cls, exception_type: type, resilience_type: type) -> None:
        """
        注册自定义异常映射
        
        Args:
            exception_type: 原始异常类型
            resilience_type: 弹性异常类型
        """
        if not issubclass(resilience_type, ResilienceException):
            raise ValueError("映射目标必须是ResilienceException的子类")
        
        cls._custom_mappings[exception_type] = resilience_type
    
    @classmethod
    def get_mappings(cls) -> Dict[type, type]:
        """获取所有映射"""
        result = cls._BUILTIN_MAPPINGS.copy()
        result.update(cls._custom_mappings)
        return result