"""
API认证与授权模块。

提供API密钥管理、认证、授权和访问控制功能。
"""

from .models import APIKey, APIKeyCreate, APIKeyResponse, AuthContext, RateLimitConfig
from .dependencies import require_auth
from .manager import APIKeyManager
from .middleware import AuthenticationMiddleware
from .exceptions import AuthenticationError, AuthorizationError, APIKeyError

__version__ = "1.0.0"

__all__ = [
    "APIKey",
    "APIKeyCreate", 
    "APIKeyResponse",
    "AuthContext",
    "RateLimitConfig",
    "require_auth",
    "APIKeyManager",
    "AuthenticationMiddleware",
    "AuthenticationError",
    "AuthorizationError", 
    "APIKeyError",
    "__version__"
]