"""
API认证中间件模块。

提供请求级的认证、速率限制、日志记录等中间件功能。
"""

import time
import logging
from typing import Dict, Optional, Tuple
from datetime import datetime, timedelta
from collections import defaultdict, deque
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from .models import AuthContext, RateLimitConfig
from .dependencies import get_client_ip
from .exceptions import RateLimitExceededError

# 设置日志
logger = logging.getLogger(__name__)


class RateLimitStorage:
    """速率限制存储，用于跟踪每个API密钥的请求频率。"""
    
    def __init__(self):
        """初始化存储。"""
        # 存储结构：{api_key_id: {period: deque(timestamps)}}
        self._requests: Dict[str, Dict[str, deque]] = defaultdict(lambda: defaultdict(deque))
        self._lock_time = time.time()  # 用于定期清理过期记录
    
    def add_request(self, api_key_id: str, timestamp: float = None) -> None:
        """
        添加请求记录。
        
        Args:
            api_key_id: API密钥ID
            timestamp: 请求时间戳，默认为当前时间
        """
        if timestamp is None:
            timestamp = time.time()
        
        # 添加到各个时间窗口
        self._requests[api_key_id]['minute'].append(timestamp)
        self._requests[api_key_id]['hour'].append(timestamp)
        self._requests[api_key_id]['day'].append(timestamp)
        
        # 定期清理过期记录
        self._cleanup_expired(api_key_id, timestamp)
    
    def get_request_count(self, api_key_id: str, period: str, window_seconds: int) -> int:
        """
        获取指定时间窗口内的请求数量。
        
        Args:
            api_key_id: API密钥ID
            period: 时间周期（'minute', 'hour', 'day'）
            window_seconds: 时间窗口长度（秒）
            
        Returns:
            int: 请求数量
        """
        current_time = time.time()
        cutoff_time = current_time - window_seconds
        
        requests = self._requests[api_key_id][period]
        
        # 移除过期的请求记录
        while requests and requests[0] < cutoff_time:
            requests.popleft()
        
        return len(requests)
    
    def _cleanup_expired(self, api_key_id: str, current_time: float) -> None:
        """清理过期的请求记录。"""
        # 每5分钟清理一次
        if current_time - self._lock_time < 300:
            return
        
        self._lock_time = current_time
        
        # 清理各个时间窗口的过期记录
        windows = [
            ('minute', 60),
            ('hour', 3600), 
            ('day', 86400)
        ]
        
        for period, window_seconds in windows:
            cutoff_time = current_time - window_seconds
            requests = self._requests[api_key_id][period]
            
            while requests and requests[0] < cutoff_time:
                requests.popleft()
    
    def check_rate_limit(
        self, 
        api_key_id: str, 
        rate_limit: RateLimitConfig
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        检查是否超出速率限制。
        
        Args:
            api_key_id: API密钥ID
            rate_limit: 速率限制配置
            
        Returns:
            Tuple[bool, Optional[str], Optional[str]]: 
            (是否允许请求, 限制类型, 重置时间)
        """
        current_time = time.time()
        
        # 检查各个时间窗口
        limits = [
            ('requests_per_minute', rate_limit.requests_per_minute, 60),
            ('requests_per_hour', rate_limit.requests_per_hour, 3600),
            ('requests_per_day', rate_limit.requests_per_day, 86400)
        ]
        
        for limit_type, limit_value, window_seconds in limits:
            period = limit_type.split('_')[2]  # 提取 'minute', 'hour', 'day'
            current_count = self.get_request_count(api_key_id, period, window_seconds)
            
            if current_count >= limit_value:
                # 计算重置时间
                reset_time = datetime.fromtimestamp(
                    current_time + window_seconds
                ).isoformat()
                
                return False, limit_type, reset_time
        
        return True, None, None


class AuthenticationMiddleware(BaseHTTPMiddleware):
    """
    认证中间件，处理API密钥验证、速率限制、访问日志等。
    
    这个中间件在所有请求处理之前运行，提供：
    1. 访问日志记录
    2. 速率限制检查（如果已认证）
    3. 请求响应时间统计
    """
    
    def __init__(self, app, rate_limit_storage: RateLimitStorage = None):
        """
        初始化认证中间件。
        
        Args:
            app: FastAPI应用
            rate_limit_storage: 速率限制存储
        """
        super().__init__(app)
        self.rate_limit_storage = rate_limit_storage or RateLimitStorage()
        self.excluded_paths = {
            "/", 
            "/docs", 
            "/redoc", 
            "/openapi.json",
            "/favicon.ico",
            "/version"
        }
    
    async def dispatch(self, request: Request, call_next) -> Response:
        """处理请求的主要方法。"""
        start_time = time.time()
        
        # 获取基本请求信息
        client_ip = get_client_ip(request)
        user_agent = request.headers.get("user-agent", "unknown")
        method = request.method
        url = str(request.url)
        path = request.url.path
        
        # 为请求生成唯一ID（如果还没有）
        request_id = getattr(request.state, 'request_id', f"req_{int(time.time() * 1000)}")
        request.state.request_id = request_id
        
        # 记录请求开始
        logger.info(
            f"Request started: {request_id} - {method} {path} from {client_ip}"
        )
        
        # 检查是否为排除的路径
        if path in self.excluded_paths or path.startswith(('/docs', '/redoc')):
            response = await call_next(request)
            duration = time.time() - start_time
            logger.info(
                f"Request completed: {request_id} - {response.status_code} ({duration:.3f}s)"
            )
            return response
        
        # 对于需要认证的端点，进行速率限制检查
        # 注意：实际的认证在依赖注入中进行，这里只做预检查
        response = None
        auth_context = None
        
        try:
            # 调用下一个处理器
            response = await call_next(request)
            
            # 如果请求成功且有认证上下文，记录成功的API调用
            auth_context = getattr(request.state, 'auth_context', None)
            if auth_context:
                self.rate_limit_storage.add_request(auth_context.api_key_id)
                
        except Exception as e:
            # 记录认证失败或其他错误
            logger.error(f"Request error: {request_id} - {str(e)}")
            
            # 如果是速率限制错误，返回适当的响应
            if isinstance(e, RateLimitExceededError):
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": e.error_code,
                        "message": e.message,
                        "details": e.details,
                        "request_id": request_id
                    }
                )
            
            # 重新抛出其他异常
            raise
        
        finally:
            # 记录请求完成
            duration = time.time() - start_time
            status_code = response.status_code if response else 500
            
            # 记录访问日志
            log_level = logging.INFO if status_code < 400 else logging.WARNING
            logger.log(
                log_level,
                f"Request completed: {request_id} - {method} {path} - "
                f"{status_code} - {duration:.3f}s - {client_ip} - {user_agent}"
            )
            
            # 添加响应头
            if response:
                response.headers["X-Request-ID"] = request_id
                response.headers["X-Response-Time"] = f"{duration:.3f}s"
                
                # 如果有认证上下文，添加速率限制头部
                if auth_context:
                    self._add_rate_limit_headers(response, auth_context)
        
        return response
    
    def _add_rate_limit_headers(self, response: Response, auth_context: AuthContext) -> None:
        """
        添加速率限制相关的响应头部。
        
        Args:
            response: 响应对象
            auth_context: 认证上下文
        """
        rate_limit = auth_context.rate_limit
        api_key_id = auth_context.api_key_id
        
        # 获取当前使用量
        minute_count = self.rate_limit_storage.get_request_count(api_key_id, 'minute', 60)
        hour_count = self.rate_limit_storage.get_request_count(api_key_id, 'hour', 3600)
        day_count = self.rate_limit_storage.get_request_count(api_key_id, 'day', 86400)
        
        # 添加速率限制头部
        response.headers["X-RateLimit-Limit-Minute"] = str(rate_limit.requests_per_minute)
        response.headers["X-RateLimit-Limit-Hour"] = str(rate_limit.requests_per_hour)
        response.headers["X-RateLimit-Limit-Day"] = str(rate_limit.requests_per_day)
        
        response.headers["X-RateLimit-Remaining-Minute"] = str(
            max(0, rate_limit.requests_per_minute - minute_count)
        )
        response.headers["X-RateLimit-Remaining-Hour"] = str(
            max(0, rate_limit.requests_per_hour - hour_count)
        )
        response.headers["X-RateLimit-Remaining-Day"] = str(
            max(0, rate_limit.requests_per_day - day_count)
        )
        
        # 计算重置时间
        current_time = datetime.utcnow()
        next_minute = (current_time.replace(second=0, microsecond=0) + timedelta(minutes=1))
        next_hour = (current_time.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1))
        next_day = (current_time.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1))
        
        response.headers["X-RateLimit-Reset-Minute"] = str(int(next_minute.timestamp()))
        response.headers["X-RateLimit-Reset-Hour"] = str(int(next_hour.timestamp()))
        response.headers["X-RateLimit-Reset-Day"] = str(int(next_day.timestamp()))


class AccessLogMiddleware(BaseHTTPMiddleware):
    """访问日志中间件，记录所有API访问。"""
    
    def __init__(self, app, log_file: str = None):
        """
        初始化访问日志中间件。
        
        Args:
            app: FastAPI应用
            log_file: 日志文件路径，None表示使用标准日志
        """
        super().__init__(app)
        self.log_file = log_file
        
        # 如果指定了日志文件，创建专门的日志器
        if log_file:
            self.access_logger = logging.getLogger("access_log")
            handler = logging.FileHandler(log_file)
            formatter = logging.Formatter(
                '%(asctime)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            handler.setFormatter(formatter)
            self.access_logger.addHandler(handler)
            self.access_logger.setLevel(logging.INFO)
        else:
            self.access_logger = logger
    
    async def dispatch(self, request: Request, call_next) -> Response:
        """记录访问日志。"""
        start_time = time.time()
        
        # 获取请求信息
        client_ip = get_client_ip(request)
        method = request.method
        path = request.url.path
        user_agent = request.headers.get("user-agent", "")
        referer = request.headers.get("referer", "")
        
        # 处理请求
        response = await call_next(request)
        
        # 计算处理时间
        duration = time.time() - start_time
        
        # 获取认证信息（如果有）
        auth_context = getattr(request.state, 'auth_context', None)
        api_key_prefix = auth_context.api_key_id[:8] if auth_context else "-"
        
        # 记录访问日志（Apache Combined Log Format风格）
        log_message = (
            f'{client_ip} - {api_key_prefix} [{datetime.utcnow().strftime("%d/%b/%Y:%H:%M:%S +0000")}] '
            f'"{method} {path} HTTP/1.1" {response.status_code} {response.headers.get("content-length", 0)} '
            f'"{referer}" "{user_agent}" {duration:.3f}'
        )
        
        self.access_logger.info(log_message)
        
        return response


# 全局速率限制存储实例
_global_rate_limit_storage = RateLimitStorage()


def get_rate_limit_storage() -> RateLimitStorage:
    """获取全局速率限制存储实例。"""
    return _global_rate_limit_storage


def setup_auth_middleware(app, enable_access_log: bool = True, access_log_file: str = None):
    """
    设置认证相关中间件。
    
    Args:
        app: FastAPI应用
        enable_access_log: 是否启用访问日志
        access_log_file: 访问日志文件路径
    """
    # 添加认证中间件
    app.add_middleware(AuthenticationMiddleware, rate_limit_storage=_global_rate_limit_storage)
    
    # 添加访问日志中间件
    if enable_access_log:
        app.add_middleware(AccessLogMiddleware, log_file=access_log_file)
    
    logger.info("Authentication middleware configured")