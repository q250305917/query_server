"""
Query API模块。

提供RESTful API端点，处理查询请求和响应。
"""

from .routes import router as api_router
from .models import QueryRequest, QueryResponse, ErrorResponse
from .middleware import RequestIDMiddleware, ErrorHandlerMiddleware, LoggingMiddleware
from .dependencies import get_request_id, get_query_service

__version__ = "1.0.0"

__all__ = [
    "api_router",
    "QueryRequest",
    "QueryResponse", 
    "ErrorResponse",
    "RequestIDMiddleware",
    "ErrorHandlerMiddleware",
    "LoggingMiddleware",
    "get_request_id",
    "get_query_service",
    "__version__"
]