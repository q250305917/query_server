"""
Prometheus监控中间件。

提供自动化的HTTP请求指标收集和性能监控。
"""

import time
import logging
from typing import Callable, Optional
from starlette.applications import Starlette
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from fastapi import FastAPI

from .metrics import get_metrics_registry, MetricsRegistry


logger = logging.getLogger(__name__)


class PrometheusMiddleware(BaseHTTPMiddleware):
    """Prometheus监控中间件，自动收集HTTP请求指标。"""
    
    def __init__(
        self, 
        app: Starlette,
        metrics_registry: Optional[MetricsRegistry] = None,
        enable_detailed_metrics: bool = True,
        track_active_requests: bool = True
    ):
        """
        初始化Prometheus中间件。
        
        Args:
            app: FastAPI应用实例
            metrics_registry: 指标注册中心，如果为None则使用全局实例
            enable_detailed_metrics: 是否启用详细指标收集
            track_active_requests: 是否跟踪活跃请求数
        """
        super().__init__(app)
        self.metrics_registry = metrics_registry or get_metrics_registry()
        self.enable_detailed_metrics = enable_detailed_metrics
        self.track_active_requests = track_active_requests
        self._active_requests = 0
        
        logger.info("Prometheus监控中间件已初始化")
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        处理HTTP请求并收集指标。
        
        Args:
            request: HTTP请求
            call_next: 下一个中间件或处理器
            
        Returns:
            HTTP响应
        """
        # 记录请求开始时间
        start_time = time.time()
        
        # 增加活跃请求计数
        if self.track_active_requests:
            self._active_requests += 1
            self.metrics_registry.set_active_requests(self._active_requests)
        
        # 获取请求基本信息
        method = request.method
        path = request.url.path
        
        # 简化路径用于指标标签（避免高基数问题）
        endpoint = self._normalize_endpoint(path)
        
        response = None
        status_code = 500  # 默认错误状态
        
        try:
            # 执行请求处理
            response = await call_next(request)
            status_code = response.status_code
            
        except Exception as e:
            # 记录异常
            logger.error(f"Request processing error: {e}")
            self.metrics_registry.record_error(
                error_type="middleware_exception",
                component="prometheus_middleware"
            )
            # 重新抛出异常，让框架处理
            raise
            
        finally:
            # 计算处理时间
            duration = time.time() - start_time
            
            # 减少活跃请求计数
            if self.track_active_requests:
                self._active_requests = max(0, self._active_requests - 1)
                self.metrics_registry.set_active_requests(self._active_requests)
            
            # 记录请求指标
            try:
                self.metrics_registry.record_http_request(
                    method=method,
                    endpoint=endpoint,
                    status_code=status_code,
                    duration=duration
                )
                
                # 记录详细日志（仅开发模式）
                if self.enable_detailed_metrics and logger.isEnabledFor(logging.DEBUG):
                    logger.debug(
                        f"HTTP {method} {endpoint} -> {status_code} "
                        f"({duration:.3f}s, active: {self._active_requests})"
                    )
                    
            except Exception as e:
                logger.warning(f"Failed to record metrics: {e}")
        
        return response
    
    def _normalize_endpoint(self, path: str) -> str:
        """
        标准化API端点路径，避免高基数问题。
        
        Args:
            path: 原始请求路径
            
        Returns:
            标准化后的端点路径
        """
        # 移除查询参数
        if '?' in path:
            path = path.split('?')[0]
        
        # 常见API端点映射
        endpoint_patterns = {
            '/': 'root',
            '/docs': 'docs',
            '/redoc': 'redoc',
            '/openapi.json': 'openapi_spec',
            '/metrics': 'metrics',
            '/health': 'health',
            '/version': 'version',
        }
        
        # 精确匹配
        if path in endpoint_patterns:
            return endpoint_patterns[path]
        
        # API路由模式匹配
        if path.startswith('/api/v1/'):
            api_path = path[8:]  # 移除 '/api/v1/'
            
            if api_path == 'query':
                return 'api_query'
            elif api_path == 'health':
                return 'api_health'
            elif api_path == 'stats':
                return 'api_stats'
            elif api_path.startswith('config'):
                return 'api_config'
            elif api_path.startswith('auth'):
                return 'api_auth'
            else:
                return 'api_other'
        
        # 静态文件或其他
        if path.startswith('/static/'):
            return 'static'
        elif path.startswith('/favicon'):
            return 'favicon'
        else:
            return 'other'


def setup_monitoring_middleware(
    app: FastAPI,
    enable_detailed_metrics: bool = True,
    track_active_requests: bool = True
) -> None:
    """
    为FastAPI应用设置监控中间件。
    
    Args:
        app: FastAPI应用实例
        enable_detailed_metrics: 是否启用详细指标收集
        track_active_requests: 是否跟踪活跃请求数
    """
    # 添加Prometheus监控中间件
    app.add_middleware(
        PrometheusMiddleware,
        enable_detailed_metrics=enable_detailed_metrics,
        track_active_requests=track_active_requests
    )
    
    logger.info("监控中间件已添加到应用")


def setup_metrics_endpoint(app: FastAPI) -> None:
    """
    为FastAPI应用添加/metrics端点。
    
    Args:
        app: FastAPI应用实例
    """
    @app.get(
        "/metrics",
        summary="Prometheus指标端点",
        description="返回Prometheus格式的应用指标",
        include_in_schema=False  # 不在OpenAPI文档中显示
    )
    async def metrics_endpoint():
        """返回Prometheus格式的指标数据。"""
        try:
            metrics_registry = get_metrics_registry()
            metrics_output = metrics_registry.generate_metrics_output()
            content_type = metrics_registry.get_content_type()
            
            return Response(
                content=metrics_output,
                media_type=content_type
            )
            
        except Exception as e:
            logger.error(f"Failed to generate metrics: {e}")
            return Response(
                content="# Failed to generate metrics\n",
                status_code=500,
                media_type="text/plain"
            )
    
    logger.info("/metrics端点已添加到应用")