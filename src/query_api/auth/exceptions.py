"""
API认证相关的异常定义。

定义认证、授权、速率限制等相关的异常类型。
"""

from typing import Dict, Any, Optional


class AuthException(Exception):
    """认证系统基础异常类。"""
    
    def __init__(
        self, 
        message: str,
        error_code: str = None,
        details: Dict[str, Any] = None,
        status_code: int = 401
    ):
        super().__init__(message)
        self.message = message
        self.error_code = error_code or self.__class__.__name__.upper()
        self.details = details or {}
        self.status_code = status_code


class AuthenticationError(AuthException):
    """认证失败异常。"""
    
    def __init__(
        self, 
        message: str = "Authentication failed", 
        error_code: str = "AUTHENTICATION_FAILED",
        details: Dict[str, Any] = None
    ):
        super().__init__(message, error_code, details, 401)


class InvalidAPIKeyError(AuthenticationError):
    """无效API密钥异常。"""
    
    def __init__(
        self, 
        message: str = "Invalid API key",
        key_prefix: str = None
    ):
        details = {"key_prefix": key_prefix} if key_prefix else {}
        super().__init__(message, "INVALID_API_KEY", details)


class ExpiredAPIKeyError(AuthenticationError):
    """过期API密钥异常。"""
    
    def __init__(
        self, 
        message: str = "API key has expired",
        expires_at: str = None,
        key_prefix: str = None
    ):
        details = {}
        if expires_at:
            details["expires_at"] = expires_at
        if key_prefix:
            details["key_prefix"] = key_prefix
        super().__init__(message, "EXPIRED_API_KEY", details)


class RevokedAPIKeyError(AuthenticationError):
    """已撤销API密钥异常。"""
    
    def __init__(
        self, 
        message: str = "API key has been revoked",
        revoked_at: str = None,
        key_prefix: str = None
    ):
        details = {}
        if revoked_at:
            details["revoked_at"] = revoked_at
        if key_prefix:
            details["key_prefix"] = key_prefix
        super().__init__(message, "REVOKED_API_KEY", details)


class AuthorizationError(AuthException):
    """授权失败异常。"""
    
    def __init__(
        self, 
        message: str = "Access denied", 
        error_code: str = "ACCESS_DENIED",
        required_permission: str = None,
        details: Dict[str, Any] = None
    ):
        if details is None:
            details = {}
        if required_permission:
            details["required_permission"] = required_permission
        super().__init__(message, error_code, details, 403)


class InsufficientPermissionError(AuthorizationError):
    """权限不足异常。"""
    
    def __init__(
        self, 
        required_permission: str,
        message: str = None
    ):
        if message is None:
            message = f"Insufficient permission. Required: {required_permission}"
        super().__init__(
            message, 
            "INSUFFICIENT_PERMISSION",
            required_permission
        )


class IPAddressBlockedError(AuthorizationError):
    """IP地址被阻止异常。"""
    
    def __init__(
        self, 
        client_ip: str,
        message: str = None
    ):
        if message is None:
            message = f"Access denied from IP address: {client_ip}"
        super().__init__(
            message,
            "IP_ADDRESS_BLOCKED",
            None,
            {"client_ip": client_ip}
        )


class RateLimitExceededError(AuthException):
    """速率限制超出异常。"""
    
    def __init__(
        self, 
        limit_type: str,
        limit_value: int,
        current_usage: int,
        reset_time: Optional[str] = None,
        message: str = None
    ):
        if message is None:
            message = f"Rate limit exceeded. {limit_type}: {current_usage}/{limit_value}"
        
        details = {
            "limit_type": limit_type,
            "limit_value": limit_value,
            "current_usage": current_usage
        }
        if reset_time:
            details["reset_time"] = reset_time
            
        super().__init__(message, "RATE_LIMIT_EXCEEDED", details, 429)


class APIKeyError(AuthException):
    """API密钥管理相关异常。"""
    
    def __init__(
        self, 
        message: str = "API key error",
        error_code: str = "API_KEY_ERROR", 
        details: Dict[str, Any] = None,
        status_code: int = 400
    ):
        super().__init__(message, error_code, details, status_code)


class APIKeyNotFoundError(APIKeyError):
    """API密钥不存在异常。"""
    
    def __init__(
        self, 
        key_id: str = None,
        message: str = None
    ):
        if message is None:
            message = f"API key not found: {key_id}" if key_id else "API key not found"
        
        details = {"key_id": key_id} if key_id else {}
        super().__init__(message, "API_KEY_NOT_FOUND", details, 404)


class DuplicateAPIKeyNameError(APIKeyError):
    """重复API密钥名称异常。"""
    
    def __init__(
        self, 
        name: str,
        message: str = None
    ):
        if message is None:
            message = f"API key name already exists: {name}"
        
        super().__init__(
            message, 
            "DUPLICATE_API_KEY_NAME", 
            {"name": name}, 
            409
        )


class APIKeyGenerationError(APIKeyError):
    """API密钥生成异常。"""
    
    def __init__(
        self, 
        message: str = "Failed to generate API key",
        reason: str = None
    ):
        details = {"reason": reason} if reason else {}
        super().__init__(message, "API_KEY_GENERATION_ERROR", details, 500)


class APIKeyStorageError(APIKeyError):
    """API密钥存储异常。"""
    
    def __init__(
        self, 
        message: str = "Failed to store API key",
        operation: str = None
    ):
        details = {"operation": operation} if operation else {}
        super().__init__(message, "API_KEY_STORAGE_ERROR", details, 500)


# 异常映射，用于HTTP状态码和错误代码的统一处理
EXCEPTION_STATUS_MAP = {
    AuthenticationError: 401,
    InvalidAPIKeyError: 401,
    ExpiredAPIKeyError: 401,
    RevokedAPIKeyError: 401,
    AuthorizationError: 403,
    InsufficientPermissionError: 403,
    IPAddressBlockedError: 403,
    RateLimitExceededError: 429,
    APIKeyNotFoundError: 404,
    DuplicateAPIKeyNameError: 409,
    APIKeyGenerationError: 500,
    APIKeyStorageError: 500,
}


def get_exception_status_code(exception: Exception) -> int:
    """获取异常对应的HTTP状态码。"""
    if isinstance(exception, AuthException):
        return exception.status_code
    
    for exc_type, status_code in EXCEPTION_STATUS_MAP.items():
        if isinstance(exception, exc_type):
            return status_code
    
    return 500  # 默认内部服务器错误