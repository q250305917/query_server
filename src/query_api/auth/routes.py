"""
API认证相关的路由端点。

提供API密钥管理的RESTful接口。
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer

from .models import (
    APIKeyCreate, APIKeyCreateResponse, APIKeyResponse,
    APIKeyStatus, Permission, UsageStats
)
from .manager import APIKeyManager
from .dependencies import (
    get_api_key_manager, require_admin, require_auth,
    AuthContext
)
from .exceptions import (
    APIKeyNotFoundError, DuplicateAPIKeyNameError,
    APIKeyStorageError
)

# 创建路由器
router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Insufficient permissions"},
        404: {"description": "API key not found"},
        409: {"description": "Duplicate API key name"},
        500: {"description": "Internal server error"}
    }
)

# HTTP Bearer 安全方案（用于OpenAPI文档）
security = HTTPBearer()


@router.post(
    "/keys",
    response_model=APIKeyCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="创建API密钥",
    description="创建新的API密钥。需要管理员权限。",
    dependencies=[Depends(security)]
)
async def create_api_key(
    request: APIKeyCreate,
    auth_context: AuthContext = Depends(require_admin),
    manager: APIKeyManager = Depends(get_api_key_manager)
) -> APIKeyCreateResponse:
    """
    创建新的API密钥。
    
    - **name**: 密钥名称，必须唯一
    - **description**: 密钥描述（可选）
    - **expires_in_days**: 有效期天数，None表示永不过期
    - **permissions**: 权限列表
    - **allowed_ips**: 允许的IP地址列表（可选）
    - **allowed_origins**: 允许的来源域名列表（可选）
    - **rate_limit**: 自定义速率限制（可选）
    - **metadata**: 附加元数据（可选）
    
    返回包含原始API密钥的响应。**注意：原始密钥只在创建时显示一次，请妥善保存。**
    """
    try:
        return await manager.create_api_key(request)
    except DuplicateAPIKeyNameError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": e.error_code,
                "message": e.message,
                "details": e.details
            }
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "API_KEY_CREATION_FAILED",
                "message": "Failed to create API key",
                "details": {"reason": str(e)}
            }
        )


@router.get(
    "/keys",
    response_model=List[APIKeyResponse],
    summary="列出API密钥",
    description="列出所有API密钥。需要管理员权限。",
    dependencies=[Depends(security)]
)
async def list_api_keys(
    status_filter: Optional[APIKeyStatus] = None,
    auth_context: AuthContext = Depends(require_admin),
    manager: APIKeyManager = Depends(get_api_key_manager)
) -> List[APIKeyResponse]:
    """
    列出API密钥。
    
    - **status**: 可选的状态过滤器（active, expired, revoked, suspended）
    
    返回API密钥列表（不包含敏感信息）。
    """
    try:
        return await manager.list_api_keys(status_filter)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "API_KEY_LIST_FAILED",
                "message": "Failed to list API keys",
                "details": {"reason": str(e)}
            }
        )


@router.get(
    "/keys/{key_id}",
    response_model=APIKeyResponse,
    summary="获取API密钥详情",
    description="获取指定API密钥的详细信息。需要管理员权限。",
    dependencies=[Depends(security)]
)
async def get_api_key(
    key_id: str,
    auth_context: AuthContext = Depends(require_admin),
    manager: APIKeyManager = Depends(get_api_key_manager)
) -> APIKeyResponse:
    """
    获取API密钥详情。
    
    - **key_id**: API密钥的唯一标识符
    
    返回API密钥的详细信息（不包含敏感数据）。
    """
    try:
        key = await manager.get_api_key(key_id)
        if not key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "error": "API_KEY_NOT_FOUND",
                    "message": f"API key not found: {key_id}",
                    "details": {"key_id": key_id}
                }
            )
        return key
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "API_KEY_GET_FAILED", 
                "message": "Failed to get API key",
                "details": {"reason": str(e)}
            }
        )


@router.delete(
    "/keys/{key_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="撤销API密钥",
    description="撤销指定的API密钥。需要管理员权限。",
    dependencies=[Depends(security)]
)
async def revoke_api_key(
    key_id: str,
    auth_context: AuthContext = Depends(require_admin),
    manager: APIKeyManager = Depends(get_api_key_manager)
):
    """
    撤销API密钥。
    
    - **key_id**: 要撤销的API密钥ID
    
    撤销后的密钥将无法再用于认证。
    """
    try:
        await manager.revoke_api_key(key_id)
    except APIKeyNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": "API_KEY_NOT_FOUND",
                "message": f"API key not found: {key_id}",
                "details": {"key_id": key_id}
            }
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "API_KEY_REVOKE_FAILED",
                "message": "Failed to revoke API key",
                "details": {"reason": str(e)}
            }
        )


@router.get(
    "/keys/{key_id}/stats",
    response_model=UsageStats,
    summary="获取API密钥使用统计",
    description="获取指定API密钥的使用统计信息。需要管理员权限。",
    dependencies=[Depends(security)]
)
async def get_api_key_stats(
    key_id: str,
    auth_context: AuthContext = Depends(require_admin),
    manager: APIKeyManager = Depends(get_api_key_manager)
) -> UsageStats:
    """
    获取API密钥使用统计。
    
    - **key_id**: API密钥ID
    
    返回详细的使用统计信息。
    """
    try:
        stats = await manager.get_usage_stats(key_id)
        if not stats:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "error": "STATS_NOT_FOUND",
                    "message": f"Usage stats not found for API key: {key_id}",
                    "details": {"key_id": key_id}
                }
            )
        return stats
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "STATS_GET_FAILED",
                "message": "Failed to get usage stats",
                "details": {"reason": str(e)}
            }
        )


@router.get(
    "/me",
    response_model=APIKeyResponse,
    summary="获取当前API密钥信息",
    description="获取当前使用的API密钥信息。",
    dependencies=[Depends(security)]
)
async def get_current_api_key(
    auth_context: AuthContext = Depends(require_auth),
    manager: APIKeyManager = Depends(get_api_key_manager)
) -> APIKeyResponse:
    """
    获取当前API密钥信息。
    
    返回当前认证使用的API密钥详细信息。
    """
    try:
        key = await manager.get_api_key(auth_context.api_key_id)
        if not key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "error": "API_KEY_NOT_FOUND",
                    "message": "Current API key not found",
                    "details": {"key_id": auth_context.api_key_id}
                }
            )
        return key
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "CURRENT_KEY_GET_FAILED",
                "message": "Failed to get current API key info",
                "details": {"reason": str(e)}
            }
        )


@router.get(
    "/me/stats", 
    response_model=UsageStats,
    summary="获取当前API密钥使用统计",
    description="获取当前API密钥的使用统计信息。",
    dependencies=[Depends(security)]
)
async def get_current_key_stats(
    auth_context: AuthContext = Depends(require_auth),
    manager: APIKeyManager = Depends(get_api_key_manager)
) -> UsageStats:
    """
    获取当前API密钥使用统计。
    
    返回当前API密钥的详细使用统计信息。
    """
    try:
        stats = await manager.get_usage_stats(auth_context.api_key_id)
        if not stats:
            # 如果没有统计数据，创建一个空的统计对象
            stats = UsageStats(api_key_id=auth_context.api_key_id)
        return stats
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "CURRENT_STATS_GET_FAILED",
                "message": "Failed to get current key stats",
                "details": {"reason": str(e)}
            }
        )


@router.post(
    "/cleanup",
    summary="清理过期密钥",
    description="清理已过期的API密钥。需要管理员权限。",
    dependencies=[Depends(security)]
)
async def cleanup_expired_keys(
    auth_context: AuthContext = Depends(require_admin),
    manager: APIKeyManager = Depends(get_api_key_manager)
):
    """
    清理过期的API密钥。
    
    将过期的密钥状态更新为EXPIRED。
    """
    try:
        cleaned_count = await manager.cleanup_expired_keys()
        return {
            "message": f"Cleaned up {cleaned_count} expired API keys",
            "cleaned_count": cleaned_count
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "CLEANUP_FAILED",
                "message": "Failed to cleanup expired keys",
                "details": {"reason": str(e)}
            }
        )


@router.get(
    "/permissions",
    response_model=List[str],
    summary="获取可用权限列表",
    description="获取系统中所有可用的权限类型。"
)
async def get_available_permissions() -> List[str]:
    """
    获取可用权限列表。
    
    返回系统中所有可用的权限类型。
    """
    return [permission.value for permission in Permission]


@router.get(
    "/health",
    summary="认证系统健康检查",
    description="检查认证系统的健康状态。"
)
async def auth_health_check(
    manager: APIKeyManager = Depends(get_api_key_manager)
):
    """
    认证系统健康检查。
    
    返回认证系统的基本状态信息。
    """
    try:
        # 简单的健康检查：尝试列出密钥
        keys = await manager.list_api_keys()
        
        return {
            "status": "healthy",
            "message": "Authentication system is operational",
            "stats": {
                "total_keys": len(keys),
                "active_keys": len([k for k in keys if k.status == APIKeyStatus.ACTIVE])
            }
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "message": "Authentication system error",
            "error": str(e)
        }