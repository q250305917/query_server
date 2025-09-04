"""
熔断器实现

提供熔断器模式，监控服务失败率并自动熔断和恢复。
Epic 2 Story 2.5 实现。
"""

import asyncio
import time
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional, Union
from enum import Enum
from contextlib import asynccontextmanager

from .exceptions import CircuitBreakerError, ServiceError

logger = logging.getLogger(__name__)


class CircuitState(str, Enum):
    """熔断器状态"""
    CLOSED = "closed"      # 关闭状态，正常调用
    OPEN = "open"          # 打开状态，快速失败
    HALF_OPEN = "half_open"  # 半开状态，尝试恢复


@dataclass
class CircuitBreakerConfig:
    """熔断器配置"""
    failure_threshold: int = 5          # 失败次数阈值
    failure_rate_threshold: float = 0.5  # 失败率阈值 (0.0-1.0)
    recovery_timeout: float = 60.0      # 恢复超时时间（秒）
    success_threshold: int = 3          # 半开状态成功次数阈值
    request_volume_threshold: int = 10   # 请求量阈值
    monitoring_period: float = 60.0     # 监控周期（秒）
    slow_call_duration_threshold: float = 5.0  # 慢调用阈值（秒）
    slow_call_rate_threshold: float = 0.5     # 慢调用率阈值
    
    def __post_init__(self):
        """验证配置参数"""
        if self.failure_threshold <= 0:
            raise ValueError("failure_threshold must be positive")
        if not 0 <= self.failure_rate_threshold <= 1:
            raise ValueError("failure_rate_threshold must be between 0 and 1")
        if self.recovery_timeout <= 0:
            raise ValueError("recovery_timeout must be positive")
        if self.success_threshold <= 0:
            raise ValueError("success_threshold must be positive")


class CircuitBreakerStats:
    """熔断器统计信息"""
    
    def __init__(self, monitoring_period: float = 60.0):
        self.monitoring_period = monitoring_period
        self.total_requests = 0
        self.failed_requests = 0
        self.successful_requests = 0
        self.slow_requests = 0
        self.consecutive_failures = 0
        self.consecutive_successes = 0
        self.last_failure_time: Optional[float] = None
        self.last_success_time: Optional[float] = None
        self.state_change_time: float = time.time()
        
        # 滑动窗口数据
        self._request_timestamps: list = []
        self._failure_timestamps: list = []
        self._slow_call_timestamps: list = []
    
    def record_success(self, duration: float) -> None:
        """记录成功请求"""
        now = time.time()
        self.total_requests += 1
        self.successful_requests += 1
        self.consecutive_successes += 1
        self.consecutive_failures = 0
        self.last_success_time = now
        
        # 检查是否为慢调用
        if hasattr(self, '_slow_call_threshold') and duration > self._slow_call_threshold:
            self.slow_requests += 1
            self._slow_call_timestamps.append(now)
        
        self._request_timestamps.append(now)
        self._cleanup_old_data()
    
    def record_failure(self) -> None:
        """记录失败请求"""
        now = time.time()
        self.total_requests += 1
        self.failed_requests += 1
        self.consecutive_failures += 1
        self.consecutive_successes = 0
        self.last_failure_time = now
        
        self._request_timestamps.append(now)
        self._failure_timestamps.append(now)
        self._cleanup_old_data()
    
    def get_failure_rate(self) -> float:
        """获取当前失败率"""
        if self.total_requests == 0:
            return 0.0
        return self.failed_requests / self.total_requests
    
    def get_slow_call_rate(self) -> float:
        """获取慢调用率"""
        if self.total_requests == 0:
            return 0.0
        return self.slow_requests / self.total_requests
    
    def get_recent_request_count(self) -> int:
        """获取最近时间窗口内的请求数"""
        return len(self._request_timestamps)
    
    def reset(self) -> None:
        """重置统计信息"""
        self.total_requests = 0
        self.failed_requests = 0
        self.successful_requests = 0
        self.slow_requests = 0
        self.consecutive_failures = 0
        self.consecutive_successes = 0
        self._request_timestamps.clear()
        self._failure_timestamps.clear()
        self._slow_call_timestamps.clear()
        self.state_change_time = time.time()
    
    def _cleanup_old_data(self) -> None:
        """清理过期数据"""
        now = time.time()
        cutoff = now - self.monitoring_period
        
        self._request_timestamps = [t for t in self._request_timestamps if t > cutoff]
        self._failure_timestamps = [t for t in self._failure_timestamps if t > cutoff]
        self._slow_call_timestamps = [t for t in self._slow_call_timestamps if t > cutoff]
        
        # 重新计算基于滑动窗口的统计
        self.total_requests = len(self._request_timestamps)
        self.failed_requests = len(self._failure_timestamps)
        self.slow_requests = len(self._slow_call_timestamps)
        self.successful_requests = self.total_requests - self.failed_requests
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'total_requests': self.total_requests,
            'failed_requests': self.failed_requests,
            'successful_requests': self.successful_requests,
            'slow_requests': self.slow_requests,
            'consecutive_failures': self.consecutive_failures,
            'consecutive_successes': self.consecutive_successes,
            'failure_rate': self.get_failure_rate(),
            'slow_call_rate': self.get_slow_call_rate(),
            'last_failure_time': self.last_failure_time,
            'last_success_time': self.last_success_time,
            'state_change_time': self.state_change_time,
        }


class CircuitBreaker:
    """熔断器实现"""
    
    def __init__(self, name: str, config: Optional[CircuitBreakerConfig] = None):
        self.name = name
        self.config = config or CircuitBreakerConfig()
        self.state = CircuitState.CLOSED
        self.stats = CircuitBreakerStats(self.config.monitoring_period)
        self.stats._slow_call_threshold = self.config.slow_call_duration_threshold
        
        self._lock = asyncio.Lock()
        self._last_state_change = time.time()
        
        logger.info(f"熔断器初始化: {name}")
    
    async def call(self, func: Callable, *args, **kwargs) -> Any:
        """
        通过熔断器调用函数
        
        Args:
            func: 要调用的函数
            *args: 位置参数
            **kwargs: 关键字参数
            
        Returns:
            函数调用结果
            
        Raises:
            CircuitBreakerError: 熔断器打开时抛出
        """
        async with self._lock:
            # 检查熔断器状态
            if self.state == CircuitState.OPEN:
                if not self._should_attempt_reset():
                    raise CircuitBreakerError(
                        f"熔断器 {self.name} 处于打开状态",
                        circuit_name=self.name,
                        service_name=self.name
                    )
                else:
                    # 尝试半开状态
                    self._transition_to_half_open()
            
            # 执行调用
            start_time = time.time()
            try:
                if asyncio.iscoroutinefunction(func):
                    result = await func(*args, **kwargs)
                else:
                    result = func(*args, **kwargs)
                
                # 记录成功
                duration = time.time() - start_time
                await self._record_success(duration)
                
                return result
                
            except Exception as e:
                # 记录失败
                await self._record_failure(e)
                raise
    
    @asynccontextmanager
    async def protect(self):
        """
        熔断器保护上下文管理器
        
        Usage:
            async with circuit_breaker.protect():
                # 执行可能失败的操作
                result = await some_operation()
        """
        if self.state == CircuitState.OPEN:
            if not self._should_attempt_reset():
                raise CircuitBreakerError(
                    f"熔断器 {self.name} 处于打开状态",
                    circuit_name=self.name
                )
            else:
                self._transition_to_half_open()
        
        start_time = time.time()
        try:
            yield
            # 成功情况
            duration = time.time() - start_time
            await self._record_success(duration)
            
        except Exception as e:
            # 失败情况
            await self._record_failure(e)
            raise
    
    async def _record_success(self, duration: float) -> None:
        """记录成功调用"""
        self.stats.record_success(duration)
        
        if self.state == CircuitState.HALF_OPEN:
            if self.stats.consecutive_successes >= self.config.success_threshold:
                self._transition_to_closed()
        elif self.state == CircuitState.OPEN:
            # 如果熔断器打开状态下有成功调用（半开状态），应该转为关闭
            self._transition_to_closed()
        
        logger.debug(f"熔断器 {self.name} 记录成功调用, 耗时: {duration:.3f}s")
    
    async def _record_failure(self, exception: Exception) -> None:
        """记录失败调用"""
        self.stats.record_failure()
        
        if self._should_open():
            self._transition_to_open()
        
        logger.warning(f"熔断器 {self.name} 记录失败调用: {exception}")
    
    def _should_open(self) -> bool:
        """判断是否应该打开熔断器"""
        # 请求量不足，不熔断
        if self.stats.get_recent_request_count() < self.config.request_volume_threshold:
            return False
        
        # 连续失败次数超过阈值
        if self.stats.consecutive_failures >= self.config.failure_threshold:
            return True
        
        # 失败率超过阈值
        if self.stats.get_failure_rate() >= self.config.failure_rate_threshold:
            return True
        
        # 慢调用率超过阈值
        if self.stats.get_slow_call_rate() >= self.config.slow_call_rate_threshold:
            return True
        
        return False
    
    def _should_attempt_reset(self) -> bool:
        """判断是否应该尝试重置（从Open到Half-Open）"""
        if self.state != CircuitState.OPEN:
            return False
        
        time_since_open = time.time() - self._last_state_change
        return time_since_open >= self.config.recovery_timeout
    
    def _transition_to_closed(self) -> None:
        """转换到关闭状态"""
        self.state = CircuitState.CLOSED
        self._last_state_change = time.time()
        self.stats.state_change_time = self._last_state_change
        
        logger.info(f"熔断器 {self.name} 转换到关闭状态")
    
    def _transition_to_open(self) -> None:
        """转换到打开状态"""
        self.state = CircuitState.OPEN
        self._last_state_change = time.time()
        self.stats.state_change_time = self._last_state_change
        
        logger.warning(f"熔断器 {self.name} 转换到打开状态")
    
    def _transition_to_half_open(self) -> None:
        """转换到半开状态"""
        self.state = CircuitState.HALF_OPEN
        self._last_state_change = time.time()
        self.stats.state_change_time = self._last_state_change
        self.stats.consecutive_successes = 0
        
        logger.info(f"熔断器 {self.name} 转换到半开状态")
    
    def reset(self) -> None:
        """手动重置熔断器"""
        self.state = CircuitState.CLOSED
        self._last_state_change = time.time()
        self.stats.reset()
        
        logger.info(f"熔断器 {self.name} 手动重置")
    
    def get_state(self) -> CircuitState:
        """获取当前状态"""
        return self.state
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            'name': self.name,
            'state': self.state.value,
            'time_since_state_change': time.time() - self._last_state_change,
            **self.stats.to_dict()
        }
    
    def is_open(self) -> bool:
        """判断熔断器是否打开"""
        return self.state == CircuitState.OPEN
    
    def is_half_open(self) -> bool:
        """判断熔断器是否半开"""
        return self.state == CircuitState.HALF_OPEN
    
    def is_closed(self) -> bool:
        """判断熔断器是否关闭"""
        return self.state == CircuitState.CLOSED


class CircuitBreakerRegistry:
    """熔断器注册表"""
    
    def __init__(self):
        self._breakers: Dict[str, CircuitBreaker] = {}
    
    def get_or_create(self, name: str, config: Optional[CircuitBreakerConfig] = None) -> CircuitBreaker:
        """获取或创建熔断器"""
        if name not in self._breakers:
            self._breakers[name] = CircuitBreaker(name, config)
        return self._breakers[name]
    
    def get(self, name: str) -> Optional[CircuitBreaker]:
        """获取熔断器"""
        return self._breakers.get(name)
    
    def register(self, breaker: CircuitBreaker) -> None:
        """注册熔断器"""
        self._breakers[breaker.name] = breaker
    
    def list_breakers(self) -> Dict[str, CircuitBreaker]:
        """列出所有熔断器"""
        return self._breakers.copy()
    
    def get_all_stats(self) -> Dict[str, Dict[str, Any]]:
        """获取所有熔断器统计"""
        return {name: breaker.get_stats() for name, breaker in self._breakers.items()}
    
    def reset_all(self) -> None:
        """重置所有熔断器"""
        for breaker in self._breakers.values():
            breaker.reset()


# 全局熔断器注册表
_global_registry = CircuitBreakerRegistry()


def get_circuit_breaker(name: str, config: Optional[CircuitBreakerConfig] = None) -> CircuitBreaker:
    """获取全局熔断器实例"""
    return _global_registry.get_or_create(name, config)


def get_all_circuit_breakers() -> Dict[str, CircuitBreaker]:
    """获取所有全局熔断器"""
    return _global_registry.list_breakers()