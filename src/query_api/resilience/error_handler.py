"""
错误处理器

提供统一的错误处理、上下文管理和响应格式化。
Epic 2 Story 2.5 实现。
"""

import asyncio
import json
import logging
import traceback
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Callable, Union
from contextlib import asynccontextmanager

from .exceptions import (
    ResilienceException, ExceptionMapper, ErrorSeverity, ErrorCategory
)

logger = logging.getLogger(__name__)


@dataclass
class ErrorContext:
    """错误上下文"""
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    service_name: Optional[str] = None
    operation_name: Optional[str] = None
    trace_id: Optional[str] = None
    span_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = {
            'request_id': self.request_id,
            'timestamp': self.timestamp,
            'metadata': self.metadata
        }
        
        if self.user_id:
            result['user_id'] = self.user_id
        if self.session_id:
            result['session_id'] = self.session_id
        if self.service_name:
            result['service_name'] = self.service_name
        if self.operation_name:
            result['operation_name'] = self.operation_name
        if self.trace_id:
            result['trace_id'] = self.trace_id
        if self.span_id:
            result['span_id'] = self.span_id
        
        return result


@dataclass
class ErrorResponse:
    """错误响应"""
    success: bool = False
    error_id: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    error_details: Optional[Dict[str, Any]] = None
    context: Optional[ErrorContext] = None
    timestamp: float = field(default_factory=time.time)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = {
            'success': self.success,
            'timestamp': self.timestamp
        }
        
        if self.error_id:
            result['error_id'] = self.error_id
        if self.error_code:
            result['error_code'] = self.error_code
        if self.error_message:
            result['error_message'] = self.error_message
        if self.error_details:
            result['error_details'] = self.error_details
        if self.context:
            result['context'] = self.context.to_dict()
        
        return result
    
    def to_json(self) -> str:
        """转换为JSON字符串"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)


class ErrorHandler:
    """错误处理器"""
    
    def __init__(self, 
                 service_name: str,
                 enable_detailed_logging: bool = True,
                 enable_exception_mapping: bool = True):
        self.service_name = service_name
        self.enable_detailed_logging = enable_detailed_logging
        self.enable_exception_mapping = enable_exception_mapping
        
        # 错误统计
        self._error_counts: Dict[str, int] = {}
        self._error_categories: Dict[str, int] = {}
        self._severity_counts: Dict[str, int] = {}
        
        # 错误处理钩子
        self._error_hooks: List[Callable] = []
        
        logger.info(f"错误处理器初始化: {service_name}")
    
    async def handle_error(self, 
                          exception: Exception,
                          context: Optional[ErrorContext] = None,
                          operation_name: Optional[str] = None,
                          include_traceback: bool = False) -> ErrorResponse:
        """
        处理错误
        
        Args:
            exception: 异常
            context: 错误上下文
            operation_name: 操作名称
            include_traceback: 是否包含堆栈跟踪
            
        Returns:
            错误响应
        """
        # 映射异常
        if self.enable_exception_mapping and not isinstance(exception, ResilienceException):
            exception = ExceptionMapper.map_exception(exception)
        
        # 创建上下文
        if not context:
            context = ErrorContext(
                service_name=self.service_name,
                operation_name=operation_name
            )
        
        # 更新统计
        self._update_error_stats(exception)
        
        # 记录日志
        if self.enable_detailed_logging:
            await self._log_error(exception, context, include_traceback)
        
        # 调用钩子
        await self._call_error_hooks(exception, context)
        
        # 创建响应
        response = self._create_error_response(exception, context)
        
        return response
    
    @asynccontextmanager
    async def error_boundary(self, 
                            context: Optional[ErrorContext] = None,
                            operation_name: Optional[str] = None,
                            reraise: bool = False):
        """
        错误边界上下文管理器
        
        Args:
            context: 错误上下文
            operation_name: 操作名称
            reraise: 是否重新抛出异常
        """
        try:
            yield
        except Exception as e:
            error_response = await self.handle_error(e, context, operation_name)
            
            if reraise:
                raise
            
            # 返回错误响应（可以通过上下文变量获取）
            if context:
                context.metadata['error_response'] = error_response
    
    async def safe_execute(self,
                          operation: Callable,
                          *args,
                          context: Optional[ErrorContext] = None,
                          operation_name: Optional[str] = None,
                          default_result: Any = None,
                          **kwargs) -> Union[Any, ErrorResponse]:
        """
        安全执行操作
        
        Args:
            operation: 要执行的操作
            *args: 位置参数
            context: 错误上下文
            operation_name: 操作名称
            default_result: 默认结果
            **kwargs: 关键字参数
            
        Returns:
            操作结果或错误响应
        """
        try:
            if asyncio.iscoroutinefunction(operation):
                return await operation(*args, **kwargs)
            else:
                return operation(*args, **kwargs)
        except Exception as e:
            error_response = await self.handle_error(e, context, operation_name)
            
            # 根据错误严重程度决定返回值
            if isinstance(e, ResilienceException) and e.severity == ErrorSeverity.LOW:
                return default_result
            else:
                return error_response
    
    def add_error_hook(self, hook: Callable) -> None:
        """添加错误处理钩子"""
        self._error_hooks.append(hook)
    
    def remove_error_hook(self, hook: Callable) -> None:
        """移除错误处理钩子"""
        if hook in self._error_hooks:
            self._error_hooks.remove(hook)
    
    async def _log_error(self, 
                        exception: Exception,
                        context: ErrorContext,
                        include_traceback: bool = False) -> None:
        """记录错误日志"""
        log_data = {
            'service': self.service_name,
            'error_type': type(exception).__name__,
            'error_message': str(exception),
            'context': context.to_dict()
        }
        
        if isinstance(exception, ResilienceException):
            log_data.update({
                'error_id': exception.error_id,
                'error_code': exception.error_code.value,
                'category': exception.category.value,
                'severity': exception.severity.value
            })
        
        if include_traceback:
            log_data['traceback'] = traceback.format_exc()
        
        # 根据严重程度选择日志级别
        if isinstance(exception, ResilienceException):
            if exception.severity == ErrorSeverity.CRITICAL:
                logger.critical("Critical error occurred", extra=log_data)
            elif exception.severity == ErrorSeverity.HIGH:
                logger.error("High severity error occurred", extra=log_data)
            elif exception.severity == ErrorSeverity.MEDIUM:
                logger.warning("Medium severity error occurred", extra=log_data)
            else:
                logger.info("Low severity error occurred", extra=log_data)
        else:
            logger.error("Unhandled exception occurred", extra=log_data)
    
    async def _call_error_hooks(self, 
                               exception: Exception,
                               context: ErrorContext) -> None:
        """调用错误处理钩子"""
        for hook in self._error_hooks:
            try:
                if asyncio.iscoroutinefunction(hook):
                    await hook(exception, context)
                else:
                    hook(exception, context)
            except Exception as hook_error:
                logger.error(f"错误钩子执行失败: {hook_error}")
    
    def _create_error_response(self, 
                              exception: Exception,
                              context: ErrorContext) -> ErrorResponse:
        """创建错误响应"""
        if isinstance(exception, ResilienceException):
            return ErrorResponse(
                success=False,
                error_id=exception.error_id,
                error_code=exception.error_code.value,
                error_message=str(exception),
                error_details=exception.to_dict(),
                context=context
            )
        else:
            return ErrorResponse(
                success=False,
                error_code="SYSTEM_ERROR",
                error_message=str(exception),
                error_details={
                    'type': type(exception).__name__,
                    'message': str(exception)
                },
                context=context
            )
    
    def _update_error_stats(self, exception: Exception) -> None:
        """更新错误统计"""
        error_type = type(exception).__name__
        self._error_counts[error_type] = self._error_counts.get(error_type, 0) + 1
        
        if isinstance(exception, ResilienceException):
            category = exception.category.value
            severity = exception.severity.value
            
            self._error_categories[category] = self._error_categories.get(category, 0) + 1
            self._severity_counts[severity] = self._severity_counts.get(severity, 0) + 1
    
    def get_error_stats(self) -> Dict[str, Any]:
        """获取错误统计"""
        total_errors = sum(self._error_counts.values())
        
        return {
            'service_name': self.service_name,
            'total_errors': total_errors,
            'error_counts': self._error_counts.copy(),
            'error_categories': self._error_categories.copy(),
            'severity_counts': self._severity_counts.copy(),
            'hooks_count': len(self._error_hooks)
        }
    
    def reset_stats(self) -> None:
        """重置统计信息"""
        self._error_counts.clear()
        self._error_categories.clear()
        self._severity_counts.clear()


class GlobalErrorHandler:
    """全局错误处理器"""
    
    def __init__(self):
        self._handlers: Dict[str, ErrorHandler] = {}
        self._default_handler = ErrorHandler("global")
    
    def get_handler(self, service_name: str) -> ErrorHandler:
        """获取服务的错误处理器"""
        if service_name not in self._handlers:
            self._handlers[service_name] = ErrorHandler(service_name)
        return self._handlers[service_name]
    
    def register_handler(self, service_name: str, handler: ErrorHandler) -> None:
        """注册错误处理器"""
        self._handlers[service_name] = handler
    
    async def handle_global_error(self, 
                                 exception: Exception,
                                 service_name: Optional[str] = None,
                                 context: Optional[ErrorContext] = None) -> ErrorResponse:
        """处理全局错误"""
        handler = self._handlers.get(service_name, self._default_handler)
        return await handler.handle_error(exception, context)
    
    def get_all_stats(self) -> Dict[str, Dict[str, Any]]:
        """获取所有处理器统计"""
        stats = {}
        for service_name, handler in self._handlers.items():
            stats[service_name] = handler.get_error_stats()
        return stats


# 全局错误处理器实例
_global_error_handler = GlobalErrorHandler()


def get_error_handler(service_name: Optional[str] = None) -> ErrorHandler:
    """获取错误处理器"""
    if service_name:
        return _global_error_handler.get_handler(service_name)
    return _global_error_handler._default_handler


def handle_error(exception: Exception,
                service_name: Optional[str] = None,
                context: Optional[ErrorContext] = None) -> ErrorResponse:
    """处理错误（同步版本）"""
    handler = get_error_handler(service_name)
    loop = asyncio.get_event_loop()
    return loop.run_until_complete(handler.handle_error(exception, context))


async def handle_error_async(exception: Exception,
                           service_name: Optional[str] = None,
                           context: Optional[ErrorContext] = None) -> ErrorResponse:
    """处理错误（异步版本）"""
    handler = get_error_handler(service_name)
    return await handler.handle_error(exception, context)