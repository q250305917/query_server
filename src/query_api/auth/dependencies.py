"""
API认证依赖注入器。

提供FastAPI依赖注入，用于API端点的认证和授权。
"""

import logging
from typing import Optional, Annotated
from fastapi import Depends, HTTPException, Request, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from .models import APIKey, AuthContext, Permission
from .manager import APIKeyManager
from .exceptions import (
    AuthenticationError, AuthorizationError, InvalidAPIKeyError,
    ExpiredAPIKeyError, RevokedAPIKeyError, IPAddressBlockedError,
    InsufficientPermissionError
)

# 设置日志
logger = logging.getLogger(__name__)

# 全局API密钥管理器实例（将在应用启动时初始化）
_api_key_manager: Optional[APIKeyManager] = None


def initialize_auth_manager(manager: APIKeyManager) -> None:
    """
    初始化全局认证管理器。
    
    Args:
        manager: API密钥管理器实例
    """
    global _api_key_manager
    _api_key_manager = manager
    logger.info("API authentication manager initialized")


def get_api_key_manager() -> Optional[APIKeyManager]:
    """
    获取API密钥管理器依赖。
    
    Returns:
        Optional[APIKeyManager]: 管理器实例，如果未初始化则返回None
    """
    if _api_key_manager is None:
        logger.warning("API key manager not initialized - authentication disabled")
        return None
    return _api_key_manager


# HTTP Bearer token 安全方案
bearer_scheme = HTTPBearer(
    scheme_name="API Key",
    description="Provide your API key in the Authorization header as 'Bearer <your-api-key>' or in the X-API-Key header",
    auto_error=False  # 我们手动处理错误
)


async def get_api_key_from_header(
    request: Request,
    x_api_key: Annotated[Optional[str], Header(alias="X-API-Key")] = None,
    authorization: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme)
) -> Optional[str]:
    """
    从请求头中提取API密钥。
    
    支持两种方式：
    1. X-API-Key 头部
    2. Authorization: Bearer <api-key> 头部
    
    Args:
        request: FastAPI请求对象
        x_api_key: X-API-Key头部值
        authorization: Authorization头部值
        
    Returns:
        Optional[str]: API密钥，如果未提供则返回None
    """
    api_key = None
    
    # 优先使用X-API-Key头部
    if x_api_key:
        api_key = x_api_key.strip()
        logger.debug(f"API key provided via X-API-Key header for {request.url}")
    
    # 其次使用Authorization Bearer头部
    elif authorization and authorization.credentials:
        api_key = authorization.credentials.strip()
        logger.debug(f"API key provided via Authorization header for {request.url}")
    
    if not api_key:
        logger.debug(f"No API key provided for request to {request.url}")
        return None
    
    return api_key


async def authenticate_api_key(
    request: Request,
    api_key: Optional[str] = Depends(get_api_key_from_header),
    manager: Optional[APIKeyManager] = Depends(get_api_key_manager)
) -> Optional[APIKey]:
    """
    验证API密钥并返回密钥对象。
    
    Args:
        request: FastAPI请求对象
        api_key: 从头部提取的API密钥
        manager: API密钥管理器
        
    Returns:
        Optional[APIKey]: 验证成功的密钥对象，如果认证系统未启用或认证失败则返回None
    """
    # 如果认证系统未启用，返回None
    if not manager:
        logger.debug("Authentication system disabled")
        return None
        
    # 如果没有提供API密钥，返回None
    if not api_key:
        logger.debug("No API key provided")
        return None
        
    try:
        # 获取客户端IP
        client_ip = get_client_ip(request)
        
        # 验证API密钥
        key_obj = await manager.verify_api_key(api_key)
        if not key_obj:
            logger.warning(f"Invalid API key attempt from {client_ip}")
            raise InvalidAPIKeyError()
        
        # 检查IP访问限制
        if not key_obj.can_access_from_ip(client_ip):
            logger.warning(f"IP access denied for key {key_obj.key_prefix} from {client_ip}")
            raise IPAddressBlockedError(client_ip)
        
        # 更新使用统计 - 传递当前使用计数以避免重复获取锁
        user_agent = request.headers.get("user-agent")
        await manager.update_usage_with_count(
            key_obj.id,
            key_obj.usage_count,
            ip=client_ip,
            user_agent=user_agent,
            success=True
        )
        
        logger.info(f"API key authenticated: {key_obj.key_prefix} from {client_ip}")
        return key_obj
        
    except (InvalidAPIKeyError, ExpiredAPIKeyError, RevokedAPIKeyError, IPAddressBlockedError) as e:
        # 记录认证失败
        if 'key_obj' in locals() and key_obj:
            await manager.update_usage_with_count(
                key_obj.id,
                key_obj.usage_count,
                ip=get_client_ip(request),
                success=False
            )
        
        raise HTTPException(
            status_code=e.status_code,
            detail={
                "error": e.error_code,
                "message": e.message,
                "details": e.details
            }
        )
    except Exception as e:
        logger.error(f"Authentication error: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Authentication system error"
        )


async def create_auth_context(
    request: Request,
    api_key: Optional[APIKey] = Depends(authenticate_api_key)
) -> Optional[AuthContext]:
    """
    创建认证上下文。
    
    Args:
        request: FastAPI请求对象
        api_key: 已验证的API密钥
        
    Returns:
        Optional[AuthContext]: 认证上下文对象，如果未认证则返回None
    """
    if not api_key:
        return None
        
    return AuthContext(
        api_key_id=api_key.id,
        permissions=api_key.permissions,
        client_ip=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        rate_limit=api_key.rate_limit
    )


def require_permission(permission: Permission, optional: bool = False):
    """
    创建需要特定权限的依赖注入器。
    
    Args:
        permission: 需要的权限
        optional: 是否为可选权限检查
        
    Returns:
        Callable: 依赖注入函数
    """
    async def check_permission(
        auth_context: Optional[AuthContext] = Depends(create_auth_context)
    ) -> Optional[AuthContext]:
        """检查权限的内部函数。"""
        # 如果认证上下文为空
        if not auth_context:
            if optional:
                logger.debug(f"Permission check skipped - authentication disabled")
                return None
            else:
                logger.warning(f"Permission denied: {permission} - API key required")
                raise HTTPException(
                    status_code=401,
                    detail={
                        "error": "API_KEY_REQUIRED",
                        "message": "API key is required for this operation",
                        "required_permission": permission.value
                    }
                )
        
        # 检查权限
        if not auth_context.has_permission(permission):
            logger.warning(
                f"Permission denied: {permission} for key {auth_context.api_key_id}"
            )
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "INSUFFICIENT_PERMISSION", 
                    "message": f"This operation requires '{permission}' permission",
                    "required_permission": permission.value
                }
            )
        
        return auth_context
    
    return check_permission


# 常用的权限依赖注入器 - 可选模式（认证系统未启用时允许访问）
require_query_read_optional = require_permission(Permission.QUERY_READ, optional=True)
require_query_execute_optional = require_permission(Permission.QUERY_EXECUTE, optional=True) 
require_config_read_optional = require_permission(Permission.CONFIG_READ, optional=True)

# 严格模式的权限依赖注入器（始终需要认证）
require_query_read = require_permission(Permission.QUERY_READ)
require_query_execute = require_permission(Permission.QUERY_EXECUTE) 
require_config_read = require_permission(Permission.CONFIG_READ)
require_config_write = require_permission(Permission.CONFIG_WRITE)
require_admin = require_permission(Permission.ADMIN)


def require_auth(
    auth_context: Optional[AuthContext] = Depends(create_auth_context)
) -> Optional[AuthContext]:
    """
    基本认证依赖注入器（只需要有效的API密钥）。
    
    Args:
        auth_context: 认证上下文
        
    Returns:
        Optional[AuthContext]: 认证上下文对象，如果认证系统未启用则返回None
    """
    return auth_context


def get_client_ip(request: Request) -> str:
    """
    获取客户端真实IP地址。
    
    考虑代理和负载均衡器的情况。
    
    Args:
        request: FastAPI请求对象
        
    Returns:
        str: 客户端IP地址
    """
    # 检查常见的代理头部
    forwarded_ips = [
        request.headers.get("x-forwarded-for"),
        request.headers.get("x-real-ip"),  
        request.headers.get("forwarded"),
        request.headers.get("x-client-ip")
    ]
    
    for ip_header in forwarded_ips:
        if ip_header:
            # X-Forwarded-For 可能包含多个IP，取第一个
            ip = ip_header.split(",")[0].strip()
            if ip and ip.lower() != "unknown":
                return ip
    
    # 回退到连接的远程地址
    return request.client.host if request.client else "unknown"


# 可选的认证依赖（用于某些端点可能需要可选认证）
async def optional_auth(
    request: Request,
    x_api_key: Annotated[Optional[str], Header(alias="X-API-Key")] = None,
    authorization: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    manager: APIKeyManager = Depends(get_api_key_manager)
) -> Optional[AuthContext]:
    """
    可选的认证依赖注入器。
    
    如果提供了API密钥则验证，否则返回None。
    
    Args:
        request: FastAPI请求对象
        x_api_key: 可选的X-API-Key头部
        authorization: 可选的Authorization头部
        manager: API密钥管理器
        
    Returns:
        Optional[AuthContext]: 认证上下文或None
    """
    # 检查是否提供了API密钥
    api_key = None
    if x_api_key:
        api_key = x_api_key.strip()
    elif authorization and authorization.credentials:
        api_key = authorization.credentials.strip()
    
    if not api_key:
        return None
    
    try:
        # 验证API密钥
        key_obj = await manager.verify_api_key(api_key)
        if not key_obj:
            return None
        
        # 检查IP访问限制
        client_ip = get_client_ip(request)
        if not key_obj.can_access_from_ip(client_ip):
            return None
        
        # 创建认证上下文
        return AuthContext(
            api_key_id=key_obj.id,
            permissions=key_obj.permissions,
            client_ip=client_ip,
            user_agent=request.headers.get("user-agent"),
            rate_limit=key_obj.rate_limit
        )
        
    except Exception:
        # 静默失败，返回None
        return None