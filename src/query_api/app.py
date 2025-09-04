"""
FastAPI应用程序主文件。

创建和配置FastAPI应用实例，集成所有API路由和中间件。
"""

import os
import json
import logging
from typing import Dict, Any
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError, HTTPException
from contextlib import asynccontextmanager

from .api import api_router
from .api.routes import config_router
from .api.middleware import setup_middleware
from .auth.routes import router as auth_router
from .auth.middleware import setup_auth_middleware
from .auth.manager import APIKeyManager, FileAPIKeyStorage
from .auth.generator import APIKeyGenerator
from .auth.dependencies import initialize_auth_manager
from .auth.scheduler import initialize_scheduler, start_scheduler, stop_scheduler
from .api.models import ErrorResponse, ErrorDetail
from .api.dependencies import initialize_connection_pools, shutdown_connection_pools
from .monitoring.middleware import setup_monitoring_middleware, setup_metrics_endpoint
from .docs import setup_openapi_docs, OpenAPIConfig, APIDocumentationConfig
from .core.graceful_shutdown import lifespan_context, register_cleanup


# 配置日志 - 支持环境变量控制
log_level = os.getenv('LOG_LEVEL', 'INFO').upper()
log_level_mapping = {
    'DEBUG': logging.DEBUG,
    'INFO': logging.INFO,
    'WARNING': logging.WARNING,
    'ERROR': logging.ERROR,
    'CRITICAL': logging.CRITICAL
}

logging.basicConfig(
    level=log_level_mapping.get(log_level, logging.INFO),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理，支持优雅关闭。"""
    # 启动时执行
    logger.info("Universal Query API starting up...")
    
    # 初始化连接池
    try:
        await initialize_connection_pools()
        logger.info("Connection pools initialized")
        
        # 注册连接池清理任务
        @register_cleanup
        async def cleanup_pools():
            """清理数据库连接池"""
            logger.info("Closing database connection pools...")
            await shutdown_connection_pools()
            
    except Exception as e:
        logger.warning(f"Failed to initialize connection pools: {e}")
    
    # 初始化认证系统
    try:
        config_type = os.getenv("CONFIG_TYPE", "development")
        auth_manager = APIKeyManager(
            storage=FileAPIKeyStorage(),
            generator=APIKeyGenerator.create_development_generator() if config_type == "development" else APIKeyGenerator()
        )
        initialize_auth_manager(auth_manager)
        
        # 初始化和启动认证调度器
        scheduler = initialize_scheduler(auth_manager)
        await start_scheduler()
        
        # 注册认证系统清理任务
        @register_cleanup
        async def cleanup_auth():
            """清理认证系统"""
            logger.info("Stopping authentication scheduler...")
            await stop_scheduler()
        
        logger.info("Authentication system initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize authentication system: {e}")
        # 在认证系统初始化失败时，仍然允许应用启动，但记录错误
        logger.warning("Application will continue without authentication system")
    
    # 使用优雅关闭上下文管理器
    async with lifespan_context(app):
        yield
    
    logger.info("Universal Query API shutdown completed")


def create_app(config_type: str = None) -> FastAPI:
    """
    创建FastAPI应用实例。
    
    Args:
        config_type: 配置类型，可以是 "development" 或 "production"
        
    Returns:
        配置好的FastAPI应用实例
    """
    # 从环境变量获取配置类型
    if config_type is None:
        config_type = os.getenv("CONFIG_TYPE", "development")
    
    # 创建FastAPI应用（先不设置docs_url和redoc_url，后面用自定义版本）
    app = FastAPI(
        title="Universal Query API",
        version="2.0.0",
        lifespan=lifespan,
        docs_url=None,  # 禁用默认文档，使用自定义版本
        redoc_url=None  # 禁用默认文档，使用自定义版本
    )
    
    # 设置中间件
    setup_middleware(app, config_type)
    
    # 设置监控中间件
    setup_monitoring_middleware(
        app, 
        enable_detailed_metrics=(config_type == "development"),
        track_active_requests=True
    )
    
    # 设置认证中间件
    setup_auth_middleware(app, enable_access_log=True)
    
    # 注册路由
    app.include_router(api_router)
    app.include_router(config_router)  # 配置管理路由
    app.include_router(auth_router)    # 认证管理路由
    
    # 添加监控端点
    setup_metrics_endpoint(app)
    
    # 设置OpenAPI文档
    openapi_config = OpenAPIConfig(
        title="Universal Query API",
        version="2.0.0",
        terms_of_service="https://universalqueryapi.com/terms"
    )
    docs_config = APIDocumentationConfig()
    setup_openapi_docs(app, openapi_config, docs_config)
    
    # 自定义异常处理器 - 暂时禁用以解决JSON序列化问题
    # setup_exception_handlers(app)
    
    # 添加根端点
    setup_root_endpoints(app)
    
    logger.info(f"FastAPI app created with {config_type} configuration")
    
    return app


def setup_exception_handlers(app: FastAPI):
    """设置自定义异常处理器。"""
    
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        """处理请求验证错误。"""
        request_id = getattr(request.state, 'request_id', 'unknown')
        
        # 构建详细的验证错误信息
        errors = []
        for error in exc.errors():
            errors.append(ErrorDetail(
                code="VALIDATION_ERROR",
                message=error.get("msg", "Validation failed"),
                field=".".join(str(loc) for loc in error.get("loc", [])),
                details={
                    "type": error.get("type"),
                    "input": error.get("input")
                }
            ))
        
        error_response = ErrorResponse(
            request_id=request_id,
            status="validation_error",
            error=errors[0] if errors else ErrorDetail(
                code="VALIDATION_ERROR",
                message="Request validation failed"
            ),
            errors=errors if len(errors) > 1 else None,
            metadata={
                "api_version": "2.0.0",
                "validation_errors_count": len(errors)
            }
        )
        
        logger.warning(f"Validation error in request {request_id}: {exc}")
        
        # 使用Response类直接返回JSON字符串，避免重复序列化
        from starlette.responses import Response
        return Response(
            status_code=422,
            content=error_response.json(),
            media_type="application/json"
        )
    
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        """处理HTTP异常。"""
        request_id = getattr(request.state, 'request_id', 'unknown')
        
        # 映射HTTP状态码到错误代码
        status_code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            409: "CONFLICT",
            422: "UNPROCESSABLE_ENTITY",
            429: "TOO_MANY_REQUESTS",
            500: "INTERNAL_SERVER_ERROR",
            501: "NOT_IMPLEMENTED",
            502: "BAD_GATEWAY",
            503: "SERVICE_UNAVAILABLE"
        }
        
        error_code = status_code_map.get(exc.status_code, "HTTP_ERROR")
        
        error_response = ErrorResponse(
            request_id=request_id,
            status="error",
            error=ErrorDetail(
                code=error_code,
                message=exc.detail if isinstance(exc.detail, str) else str(exc.detail),
                details={"status_code": exc.status_code}
            ),
            metadata={
                "api_version": "2.0.0",
                "http_status": exc.status_code
            }
        )
        
        # 根据状态码选择日志级别
        if exc.status_code >= 500:
            logger.error(f"HTTP {exc.status_code} error in request {request_id}: {exc.detail}")
        else:
            logger.warning(f"HTTP {exc.status_code} error in request {request_id}: {exc.detail}")
        
        # 使用Response类直接返回JSON字符串，避免重复序列化
        from starlette.responses import Response
        return Response(
            status_code=exc.status_code,
            content=error_response.json(),
            media_type="application/json"
        )


def setup_root_endpoints(app: FastAPI):
    """设置根端点。"""
    
    @app.get(
        "/",
        summary="API根端点",
        description="返回API基本信息和状态",
        response_model=Dict[str, Any],
        tags=["root"]
    )
    async def root():
        """API根端点，返回基本信息。"""
        return {
            "name": "Universal Query API",
            "version": "2.0.0",
            "description": "统一查询接口，支持多种数据库方言转换",
            "status": "operational",
            "endpoints": {
                "query": "/api/v1/query",
                "health": "/api/v1/health",
                "stats": "/api/v1/stats",
                "docs": "/docs",
                "redoc": "/redoc"
            },
            "supported_features": [
                "Query Building",
                "SQL Dialect Translation",
                "DryRun Mode", 
                "Query Validation",
                "Request Tracking"
            ],
            "supported_dialects": [
                "mysql",
                "clickhouse", 
                "postgresql",
                "sqlite",
                "standard"
            ]
        }
    
    @app.get(
        "/version",
        summary="API版本信息",
        description="返回详细的版本和组件信息",
        response_model=Dict[str, Any],
        tags=["root"]
    )
    async def version():
        """返回详细的版本信息。"""
        return {
            "api_version": "2.0.0",
            "build_date": "2024-01-23",
            "components": {
                "fastapi": "0.104.0+",
                "pydantic": "2.0.0+",
                "sqlglot": "19.0.0+",
                "query_builder": "1.3.0",
                "dialect_translator": "1.4.0"
            },
            "features": {
                "query_building": "1.3.0",
                "dialect_translation": "1.4.0",
                "api_endpoints": "1.5.0"
            },
            "epic_status": "Epic 1 Complete - Core Query Engine Foundation"
        }


# 创建应用实例
app = create_app()


# 如果直接运行此文件
if __name__ == "__main__":
    import uvicorn
    
    # 从环境变量读取配置
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", 8000))
    reload = os.getenv("RELOAD", "true").lower() == "true"
    
    logger.info(f"Starting Universal Query API on {host}:{port}")
    
    uvicorn.run(
        "query_api.app:app",
        host=host,
        port=port,
        reload=reload,
        access_log=True
    )