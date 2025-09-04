"""
弹性系统管理器

统一管理错误处理、熔断器、降级策略、监控等弹性组件。
Epic 2 Story 2.5 实现。
"""

import asyncio
import time
import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Callable, Union
from enum import Enum

from .exceptions import ResilienceException, SystemError
from .error_handler import ErrorHandler, ErrorContext, ErrorResponse
from .circuit_breaker import CircuitBreaker, CircuitBreakerConfig, get_circuit_breaker
from .degradation import DegradationStrategy, DegradationManager, get_degradation_manager
from .monitoring import ErrorMonitor, AlertRule, AlertLevel, AlertType, get_alert_manager
from .recovery import RecoveryStrategy, RecoveryManager, get_recovery_manager, RetryConfig

logger = logging.getLogger(__name__)


class ResilienceMode(str, Enum):
    """弹性模式"""
    NORMAL = "normal"        # 正常模式
    DEGRADED = "degraded"    # 降级模式
    EMERGENCY = "emergency"  # 紧急模式
    MAINTENANCE = "maintenance"  # 维护模式


@dataclass
class ResilienceConfig:
    """弹性配置"""
    service_name: str
    enable_circuit_breaker: bool = True
    enable_degradation: bool = True
    enable_recovery: bool = True
    enable_monitoring: bool = True
    
    # 熔断器配置
    circuit_breaker_config: Optional[CircuitBreakerConfig] = None
    
    # 重试配置
    retry_config: Optional[RetryConfig] = None
    
    # 监控配置
    error_rate_threshold: float = 0.05
    performance_threshold: float = 5.0
    
    # 降级配置
    auto_degradation: bool = True
    degradation_threshold: float = 0.3
    
    def __post_init__(self):
        """初始化默认配置"""
        if not self.circuit_breaker_config:
            self.circuit_breaker_config = CircuitBreakerConfig()
        
        if not self.retry_config:
            self.retry_config = RetryConfig()


class ResilienceManager:
    """弹性系统管理器"""
    
    def __init__(self, config: ResilienceConfig):
        self.config = config
        self.service_name = config.service_name
        self.mode = ResilienceMode.NORMAL
        
        # 核心组件
        self.error_handler = ErrorHandler(
            service_name=config.service_name,
            enable_detailed_logging=True,
            enable_exception_mapping=True
        )
        
        # 熔断器
        self.circuit_breaker: Optional[CircuitBreaker] = None
        if config.enable_circuit_breaker:
            self.circuit_breaker = get_circuit_breaker(
                config.service_name,
                config.circuit_breaker_config
            )
        
        # 降级管理器
        self.degradation_manager = get_degradation_manager()
        
        # 恢复管理器
        self.recovery_manager = get_recovery_manager()
        
        # 监控器
        self.monitor: Optional[ErrorMonitor] = None
        if config.enable_monitoring:
            self.monitor = get_alert_manager().get_or_create_monitor(config.service_name)
            self._setup_default_alert_rules()
        
        # 状态跟踪
        self._last_health_check = time.time()
        self._health_score = 1.0
        self._performance_metrics = {
            'avg_response_time': 0.0,
            'error_rate': 0.0,
            'success_rate': 1.0
        }
        
        logger.info(f"弹性管理器初始化完成: {self.service_name}")
    
    @asynccontextmanager
    async def resilient_call(self, 
                           operation_name: str,
                           context: Optional[ErrorContext] = None,
                           enable_circuit_breaker: bool = True,
                           enable_retry: bool = True,
                           enable_degradation: bool = True,
                           fallback_data: Optional[Any] = None):
        """
        弹性调用上下文管理器
        
        提供完整的弹性能力：错误处理、熔断器、重试、降级等
        """
        start_time = time.time()
        
        # 创建执行上下文
        if not context:
            context = ErrorContext(
                service_name=self.service_name,
                operation_name=operation_name
            )
        
        try:
            # 检查系统健康状态
            if self.mode == ResilienceMode.MAINTENANCE:
                raise SystemError("系统维护中", service_name=self.service_name)
            
            # 熔断器检查
            if enable_circuit_breaker and self.circuit_breaker:
                if self.circuit_breaker.is_open():
                    # 熔断器打开，尝试降级
                    if enable_degradation:
                        logger.warning(f"熔断器打开，尝试降级: {operation_name}")
                        yield fallback_data
                        return
                    else:
                        raise SystemError(
                            f"服务 {self.service_name} 熔断器打开",
                            service_name=self.service_name
                        )
            
            yield
            
            # 记录成功
            duration = time.time() - start_time
            self._record_success(duration)
            
        except Exception as e:
            duration = time.time() - start_time
            
            try:
                # 错误处理
                error_response = await self.error_handler.handle_error(
                    e, context, operation_name
                )
                
                # 记录错误
                self._record_error(e, operation_name, context)
                
                # 判断是否需要重试
                if enable_retry and self._should_retry(e):
                    logger.info(f"准备重试操作: {operation_name}")
                    # 这里可以集成重试逻辑，但为了避免复杂的嵌套，
                    # 建议在调用方使用 execute_with_retry 方法
                
                raise e
                
            except Exception as handler_error:
                logger.error(f"错误处理器异常: {handler_error}")
                raise e
    
    async def execute_with_resilience(self,
                                    operation: Callable,
                                    operation_name: str,
                                    *args,
                                    context: Optional[ErrorContext] = None,
                                    enable_circuit_breaker: bool = True,
                                    enable_retry: bool = True,
                                    enable_degradation: bool = True,
                                    fallback_data: Optional[Any] = None,
                                    **kwargs) -> Any:
        """
        执行带完整弹性能力的操作
        
        Args:
            operation: 要执行的操作
            operation_name: 操作名称
            *args: 位置参数
            context: 执行上下文
            enable_circuit_breaker: 是否启用熔断器
            enable_retry: 是否启用重试
            enable_degradation: 是否启用降级
            fallback_data: 降级数据
            **kwargs: 关键字参数
            
        Returns:
            操作结果或降级结果
        """
        start_time = time.time()
        
        # 创建上下文
        if not context:
            context = ErrorContext(
                service_name=self.service_name,
                operation_name=operation_name
            )
        
        try:
            # 熔断器保护
            if enable_circuit_breaker and self.circuit_breaker:
                return await self.circuit_breaker.call(
                    self._execute_with_retry_and_degradation,
                    operation, operation_name, args, kwargs, context,
                    enable_retry, enable_degradation, fallback_data
                )
            else:
                return await self._execute_with_retry_and_degradation(
                    operation, operation_name, args, kwargs, context,
                    enable_retry, enable_degradation, fallback_data
                )
                
        except Exception as e:
            # 最终错误处理
            error_response = await self.error_handler.handle_error(
                e, context, operation_name
            )
            
            # 记录错误
            self._record_error(e, operation_name, context)
            
            # 如果启用了降级且有降级数据，返回降级结果
            if enable_degradation and fallback_data is not None:
                logger.warning(f"使用最终降级数据: {operation_name}")
                return fallback_data
            
            raise e
    
    async def _execute_with_retry_and_degradation(self,
                                                 operation: Callable,
                                                 operation_name: str,
                                                 args: tuple,
                                                 kwargs: dict,
                                                 context: ErrorContext,
                                                 enable_retry: bool,
                                                 enable_degradation: bool,
                                                 fallback_data: Optional[Any]) -> Any:
        """执行带重试和降级的操作"""
        if enable_retry:
            # 使用重试策略
            recovery_strategy = self.recovery_manager.get_strategy(f"{self.service_name}_retry")
            if not recovery_strategy:
                # 创建默认重试策略
                recovery_strategy = self.recovery_manager.create_exponential_recovery(
                    f"{self.service_name}_retry",
                    self.config.retry_config
                )
            
            result = await recovery_strategy.execute(operation, *args, **kwargs)
            
            if result.success:
                return result.result
            else:
                # 重试失败，尝试降级
                if enable_degradation and fallback_data is not None:
                    logger.warning(f"重试失败，使用降级数据: {operation_name}")
                    return fallback_data
                
                raise result.exception or Exception("操作失败")
        else:
            # 直接执行
            try:
                if asyncio.iscoroutinefunction(operation):
                    return await operation(*args, **kwargs)
                else:
                    return operation(*args, **kwargs)
            except Exception as e:
                # 执行失败，尝试降级
                if enable_degradation and fallback_data is not None:
                    logger.warning(f"执行失败，使用降级数据: {operation_name}")
                    return fallback_data
                
                raise e
    
    def _record_success(self, duration: float) -> None:
        """记录成功操作"""
        if self.monitor:
            self.monitor.record_success(duration)
        
        # 更新性能指标
        self._update_performance_metrics(True, duration)
    
    def _record_error(self, exception: Exception, 
                     operation_name: str,
                     context: ErrorContext) -> None:
        """记录错误"""
        if self.monitor:
            self.monitor.record_error(exception, self.service_name, operation_name, context.to_dict())
        
        # 更新性能指标
        self._update_performance_metrics(False, 0.0)
    
    def _should_retry(self, exception: Exception) -> bool:
        """判断是否应该重试"""
        # 基于异常类型判断
        if isinstance(exception, ResilienceException):
            # 系统错误和网络错误可以重试
            return exception.category.value in ['system', 'network', 'service']
        
        # 默认不重试
        return False
    
    def _update_performance_metrics(self, success: bool, duration: float) -> None:
        """更新性能指标"""
        # 简化的性能指标更新
        if self.monitor:
            stats = self.monitor.get_stats()
            self._performance_metrics['error_rate'] = stats.get('error_rate', 0.0)
            self._performance_metrics['avg_response_time'] = stats.get('avg_response_time', 0.0)
            self._performance_metrics['success_rate'] = 1.0 - self._performance_metrics['error_rate']
        
        # 更新健康分数
        self._update_health_score()
    
    def _update_health_score(self) -> None:
        """更新健康分数"""
        error_rate = self._performance_metrics['error_rate']
        avg_response_time = self._performance_metrics['avg_response_time']
        
        # 基于错误率和响应时间计算健康分数
        error_penalty = min(error_rate * 2, 0.5)  # 错误率的影响
        performance_penalty = min(avg_response_time / 10.0, 0.3)  # 响应时间的影响
        
        self._health_score = max(0.0, 1.0 - error_penalty - performance_penalty)
        
        # 根据健康分数调整模式
        if self._health_score < 0.3:
            self.mode = ResilienceMode.EMERGENCY
        elif self._health_score < 0.6:
            self.mode = ResilienceMode.DEGRADED
        else:
            self.mode = ResilienceMode.NORMAL
    
    def _setup_default_alert_rules(self) -> None:
        """设置默认告警规则"""
        if not self.monitor:
            return
        
        # 高错误率告警
        self.monitor.add_alert_rule(AlertRule(
            name=f"{self.service_name}_high_error_rate",
            alert_type=AlertType.ERROR_RATE,
            level=AlertLevel.WARNING,
            threshold=self.config.error_rate_threshold,
            window_seconds=300
        ))
        
        # 性能告警
        self.monitor.add_alert_rule(AlertRule(
            name=f"{self.service_name}_slow_response",
            alert_type=AlertType.PERFORMANCE,
            level=AlertLevel.WARNING,
            threshold=self.config.performance_threshold,
            window_seconds=300
        ))
    
    async def start_monitoring(self) -> None:
        """启动监控"""
        if self.monitor:
            await self.monitor.start_monitoring()
    
    async def stop_monitoring(self) -> None:
        """停止监控"""
        if self.monitor:
            await self.monitor.stop_monitoring()
    
    def set_mode(self, mode: ResilienceMode) -> None:
        """设置弹性模式"""
        old_mode = self.mode
        self.mode = mode
        logger.info(f"弹性模式从 {old_mode.value} 切换到 {mode.value}")
    
    def get_health_status(self) -> Dict[str, Any]:
        """获取健康状态"""
        return {
            'service_name': self.service_name,
            'mode': self.mode.value,
            'health_score': self._health_score,
            'performance_metrics': self._performance_metrics.copy(),
            'circuit_breaker_status': {
                'enabled': self.circuit_breaker is not None,
                'state': self.circuit_breaker.get_state().value if self.circuit_breaker else None,
                'stats': self.circuit_breaker.get_stats() if self.circuit_breaker else None
            },
            'monitoring_stats': self.monitor.get_stats() if self.monitor else None,
            'last_health_check': self._last_health_check
        }
    
    def get_resilience_stats(self) -> Dict[str, Any]:
        """获取弹性统计信息"""
        stats = {
            'service_name': self.service_name,
            'mode': self.mode.value,
            'health_score': self._health_score,
            'config': {
                'circuit_breaker_enabled': self.config.enable_circuit_breaker,
                'degradation_enabled': self.config.enable_degradation,
                'recovery_enabled': self.config.enable_recovery,
                'monitoring_enabled': self.config.enable_monitoring
            }
        }
        
        # 熔断器统计
        if self.circuit_breaker:
            stats['circuit_breaker'] = self.circuit_breaker.get_stats()
        
        # 监控统计
        if self.monitor:
            stats['monitoring'] = self.monitor.get_stats()
        
        # 恢复策略统计
        stats['recovery'] = self.recovery_manager.get_all_stats()
        
        # 降级策略统计
        stats['degradation'] = self.degradation_manager.get_all_stats()
        
        return stats


class GlobalResilienceManager:
    """全局弹性管理器"""
    
    def __init__(self):
        self._managers: Dict[str, ResilienceManager] = {}
    
    def create_manager(self, config: ResilienceConfig) -> ResilienceManager:
        """创建弹性管理器"""
        manager = ResilienceManager(config)
        self._managers[config.service_name] = manager
        return manager
    
    def get_manager(self, service_name: str) -> Optional[ResilienceManager]:
        """获取弹性管理器"""
        return self._managers.get(service_name)
    
    def get_or_create_manager(self, service_name: str, 
                             config: Optional[ResilienceConfig] = None) -> ResilienceManager:
        """获取或创建弹性管理器"""
        if service_name not in self._managers:
            if not config:
                config = ResilienceConfig(service_name=service_name)
            self._managers[service_name] = ResilienceManager(config)
        
        return self._managers[service_name]
    
    async def start_all_monitoring(self) -> None:
        """启动所有监控"""
        for manager in self._managers.values():
            await manager.start_monitoring()
    
    async def stop_all_monitoring(self) -> None:
        """停止所有监控"""
        for manager in self._managers.values():
            await manager.stop_monitoring()
    
    def get_all_health_status(self) -> Dict[str, Dict[str, Any]]:
        """获取所有服务健康状态"""
        return {name: manager.get_health_status() for name, manager in self._managers.items()}
    
    def get_all_resilience_stats(self) -> Dict[str, Dict[str, Any]]:
        """获取所有弹性统计"""
        return {name: manager.get_resilience_stats() for name, manager in self._managers.items()}


# 全局实例
_global_resilience_manager = GlobalResilienceManager()


def get_resilience_manager(service_name: str,
                         config: Optional[ResilienceConfig] = None) -> ResilienceManager:
    """获取弹性管理器"""
    return _global_resilience_manager.get_or_create_manager(service_name, config)


def create_resilience_config(service_name: str,
                           enable_circuit_breaker: bool = True,
                           enable_degradation: bool = True,
                           enable_recovery: bool = True,
                           enable_monitoring: bool = True) -> ResilienceConfig:
    """创建弹性配置的便捷函数"""
    return ResilienceConfig(
        service_name=service_name,
        enable_circuit_breaker=enable_circuit_breaker,
        enable_degradation=enable_degradation,
        enable_recovery=enable_recovery,
        enable_monitoring=enable_monitoring
    )


# 便捷装饰器
def resilient(service_name: str, 
             operation_name: Optional[str] = None,
             fallback_data: Optional[Any] = None,
             config: Optional[ResilienceConfig] = None):
    """弹性装饰器"""
    def decorator(func: Callable) -> Callable:
        async def wrapper(*args, **kwargs):
            manager = get_resilience_manager(service_name, config)
            op_name = operation_name or func.__name__
            
            return await manager.execute_with_resilience(
                func, op_name, *args, fallback_data=fallback_data, **kwargs
            )
        
        return wrapper
    return decorator