"""
API中间件。

提供请求ID生成、错误处理、日志记录等中间件功能。
"""

import time
import uuid
import json
import logging
from typing import Callable, Dict, Any, Optional
from fastapi import Request, Response, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp

from .models import ErrorResponse, ErrorDetail


logger = logging.getLogger(__name__)


class RequestIDMiddleware(BaseHTTPMiddleware):
    """请求ID中间件，为每个请求生成或提取唯一标识符。"""
    
    def __init__(
        self,
        app: ASGIApp,
        header_name: str = "X-Request-ID",
        generate_if_missing: bool = True
    ):
        """
        初始化请求ID中间件。
        
        Args:
            app: ASGI应用
            header_name: 请求ID头部名称
            generate_if_missing: 如果缺失是否生成新ID
        """
        super().__init__(app)
        self.header_name = header_name
        self.generate_if_missing = generate_if_missing
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """处理请求并添加请求ID。"""
        # 获取或生成请求ID
        request_id = request.headers.get(self.header_name)
        
        if not request_id and self.generate_if_missing:
            request_id = f"req_{uuid.uuid4().hex[:12]}"
        
        # 将请求ID存储在request.state中
        if request_id:
            request.state.request_id = request_id
        
        # 处理请求
        response = await call_next(request)
        
        # 添加请求ID到响应头
        if request_id:
            response.headers[self.header_name] = request_id
        
        return response


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """错误处理中间件，统一处理未捕获的异常。"""
    
    def __init__(self, app: ASGIApp, include_details: bool = True):
        """
        初始化错误处理中间件。
        
        Args:
            app: ASGI应用
            include_details: 是否包含详细错误信息
        """
        super().__init__(app)
        self.include_details = include_details
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """处理请求并捕获未处理的异常。"""
        start_time = time.time()
        request_id = getattr(request.state, 'request_id', 'unknown')
        
        try:
            response = await call_next(request)
            return response
            
        except HTTPException:
            # HTTPException已经被FastAPI处理，重新抛出
            raise
            
        except Exception as e:
            # 捕获未处理的异常
            processing_time = time.time() - start_time
            
            logger.error(
                f"Unhandled exception in request {request_id}: {e}",
                exc_info=True
            )
            
            # 构建错误响应
            error_detail = ErrorDetail(
                code="INTERNAL_SERVER_ERROR",
                message="An unexpected error occurred",
                details={"exception_type": type(e).__name__} if self.include_details else None
            )
            
            if self.include_details:
                error_detail.details["exception_message"] = str(e)
            
            error_response = ErrorResponse(
                request_id=request_id,
                status="error",
                error=error_detail,
                processing_time=processing_time,
                metadata={
                    "api_version": "1.0.0",
                    "error_handled_by": "ErrorHandlerMiddleware"
                }
            )
            
            # 使用Response类直接返回JSON字符串，避免重复序列化
            from starlette.responses import Response
            return Response(
                status_code=500,
                content=error_response.json(),
                media_type="application/json"
            )


class LoggingMiddleware(BaseHTTPMiddleware):
    """请求日志中间件，记录请求和响应信息。"""
    
    def __init__(
        self,
        app: ASGIApp,
        log_request_body: bool = True,
        log_response_body: bool = False,
        max_body_size: int = 1024 * 10  # 10KB
    ):
        """
        初始化日志中间件。
        
        Args:
            app: ASGI应用
            log_request_body: 是否记录请求体
            log_response_body: 是否记录响应体
            max_body_size: 最大记录的请求/响应体大小
        """
        super().__init__(app)
        self.log_request_body = log_request_body
        self.log_response_body = log_response_body
        self.max_body_size = max_body_size
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """记录请求和响应日志。"""
        start_time = time.time()
        request_id = getattr(request.state, 'request_id', 'unknown')
        
        # 记录请求信息
        request_info = {
            "request_id": request_id,
            "method": request.method,
            "url": str(request.url),
            "headers": dict(request.headers),
            "client": request.client.host if request.client else None
        }
        
        # 记录请求体（如果启用）
        if self.log_request_body and request.method in ["POST", "PUT", "PATCH"]:
            try:
                body = await request.body()
                if len(body) <= self.max_body_size:
                    # 尝试解析JSON
                    try:
                        request_info["body"] = json.loads(body.decode())
                    except:
                        request_info["body"] = body.decode()[:self.max_body_size]
                else:
                    request_info["body"] = f"<body too large: {len(body)} bytes>"
                
                # 重新构建request以便后续处理
                async def receive():
                    return {"type": "http.request", "body": body}
                
                request._receive = receive
                
            except Exception as e:
                logger.warning(f"Failed to read request body: {e}")
        
        logger.info(f"Request started: {json.dumps(request_info, default=str)}")
        
        # 处理请求
        try:
            response = await call_next(request)
        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(
                f"Request {request_id} failed after {processing_time:.3f}s: {e}"
            )
            raise
        
        # 记录响应信息
        processing_time = time.time() - start_time
        response_info = {
            "request_id": request_id,
            "status_code": response.status_code,
            "processing_time": round(processing_time, 3),
            "response_headers": dict(response.headers)
        }
        
        # 记录响应体（如果启用且是JSON响应）
        if (self.log_response_body and 
            hasattr(response, 'body') and 
            response.headers.get('content-type', '').startswith('application/json')):
            
            try:
                if len(response.body) <= self.max_body_size:
                    response_info["body"] = json.loads(response.body.decode())
                else:
                    response_info["body"] = f"<body too large: {len(response.body)} bytes>"
            except Exception as e:
                logger.warning(f"Failed to read response body: {e}")
        
        # 根据状态码选择日志级别
        if response.status_code >= 500:
            log_level = logging.ERROR
        elif response.status_code >= 400:
            log_level = logging.WARNING
        else:
            log_level = logging.INFO
        
        logger.log(
            log_level,
            f"Request completed: {json.dumps(response_info, default=str)}"
        )
        
        return response


class CORSConfig:
    """CORS配置类。"""
    
    def __init__(
        self,
        allow_origins: list = None,
        allow_credentials: bool = True,
        allow_methods: list = None,
        allow_headers: list = None,
        expose_headers: list = None,
        max_age: int = 86400  # 24 hours
    ):
        """
        初始化CORS配置。
        
        Args:
            allow_origins: 允许的源列表
            allow_credentials: 是否允许凭证
            allow_methods: 允许的HTTP方法
            allow_headers: 允许的请求头
            expose_headers: 暴露的响应头
            max_age: 预检请求缓存时间
        """
        self.allow_origins = allow_origins or ["*"]
        self.allow_credentials = allow_credentials
        self.allow_methods = allow_methods or ["GET", "POST", "PUT", "DELETE", "OPTIONS"]
        self.allow_headers = allow_headers or [
            "Authorization",
            "Content-Type",
            "X-Request-ID",
            "X-API-Key"
        ]
        self.expose_headers = expose_headers or ["X-Request-ID"]
        self.max_age = max_age
    
    def to_middleware_kwargs(self) -> Dict[str, Any]:
        """转换为CORSMiddleware参数。"""
        return {
            "allow_origins": self.allow_origins,
            "allow_credentials": self.allow_credentials,
            "allow_methods": self.allow_methods,
            "allow_headers": self.allow_headers,
            "expose_headers": self.expose_headers,
            "max_age": self.max_age
        }


def create_cors_middleware(config: Optional[CORSConfig] = None) -> CORSMiddleware:
    """
    创建CORS中间件。
    
    Args:
        config: CORS配置，如果为None则使用默认配置
        
    Returns:
        配置好的CORS中间件类
    """
    if config is None:
        config = CORSConfig()
    
    return CORSMiddleware(**config.to_middleware_kwargs())


# 预定义的中间件配置
class MiddlewareConfig:
    """中间件配置类。"""
    
    @staticmethod
    def development() -> Dict[str, Any]:
        """开发环境中间件配置。"""
        return {
            "request_id": {
                "header_name": "X-Request-ID",
                "generate_if_missing": True
            },
            "error_handler": {
                "include_details": True
            },
            "logging": {
                "log_request_body": True,
                "log_response_body": False,
                "max_body_size": 1024 * 10
            },
            "cors": CORSConfig(
                allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
                allow_credentials=True
            )
        }
    
    @staticmethod
    def production() -> Dict[str, Any]:
        """生产环境中间件配置。"""
        return {
            "request_id": {
                "header_name": "X-Request-ID",
                "generate_if_missing": True
            },
            "error_handler": {
                "include_details": False
            },
            "logging": {
                "log_request_body": False,
                "log_response_body": False,
                "max_body_size": 1024
            },
            "cors": CORSConfig(
                allow_origins=["https://your-frontend-domain.com"],
                allow_credentials=True
            )
        }


def setup_middleware(app: ASGIApp, config_type: str = "development") -> ASGIApp:
    """
    为应用设置所有中间件。
    
    Args:
        app: ASGI应用
        config_type: 配置类型 ("development" 或 "production")
        
    Returns:
        配置了中间件的应用
    """
    if config_type == "development":
        config = MiddlewareConfig.development()
    elif config_type == "production":
        config = MiddlewareConfig.production()
    else:
        raise ValueError(f"Unknown config type: {config_type}")
    
    # 注意：中间件的添加顺序很重要，后添加的先执行
    
    # 1. CORS中间件（最外层）
    app.add_middleware(CORSMiddleware, **config["cors"].to_middleware_kwargs())
    
    # 2. 请求ID中间件
    app.add_middleware(RequestIDMiddleware, **config["request_id"])
    
    # 3. 日志中间件
    app.add_middleware(LoggingMiddleware, **config["logging"])
    
    # 4. 错误处理中间件（最内层，最后执行）
    app.add_middleware(ErrorHandlerMiddleware, **config["error_handler"])
    
    logger.info(f"Middleware setup completed with {config_type} configuration")
    
    return app