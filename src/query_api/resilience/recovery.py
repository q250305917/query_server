"""
恢复策略实现

提供自动恢复、重试机制和故障恢复策略。
Epic 2 Story 2.5 实现。
"""

import asyncio
import time
import random
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Union
from enum import Enum

from .exceptions import TimeoutError, ServiceError

logger = logging.getLogger(__name__)


class RecoveryType(str, Enum):
    """恢复类型"""
    IMMEDIATE = "immediate"
    LINEAR_BACKOFF = "linear_backoff"
    EXPONENTIAL_BACKOFF = "exponential_backoff"
    JITTERED_BACKOFF = "jittered_backoff"
    CUSTOM = "custom"


@dataclass
class RetryConfig:
    """重试配置"""
    max_attempts: int = 3
    base_delay: float = 1.0
    max_delay: float = 60.0
    backoff_multiplier: float = 2.0
    jitter_factor: float = 0.1
    timeout: Optional[float] = None
    retry_on: List[type] = field(default_factory=lambda: [Exception])
    stop_on: List[type] = field(default_factory=list)
    
    def __post_init__(self):
        """验证配置"""
        if self.max_attempts <= 0:
            raise ValueError("max_attempts must be positive")
        if self.base_delay < 0:
            raise ValueError("base_delay must be non-negative")
        if self.max_delay < self.base_delay:
            raise ValueError("max_delay must be >= base_delay")


@dataclass
class RetryResult:
    """重试结果"""
    success: bool = False
    result: Any = None
    exception: Optional[Exception] = None
    attempts: int = 0
    total_time: float = 0.0
    attempt_details: List[Dict[str, Any]] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'success': self.success,
            'result': self.result if self.success else None,
            'error': str(self.exception) if self.exception else None,
            'attempts': self.attempts,
            'total_time': self.total_time,
            'attempt_details': self.attempt_details
        }


class RecoveryStrategy(ABC):
    """恢复策略抽象基类"""
    
    def __init__(self, name: str, config: Optional[RetryConfig] = None):
        self.name = name
        self.config = config or RetryConfig()
        self._stats = {
            'total_attempts': 0,
            'successful_recoveries': 0,
            'failed_recoveries': 0,
            'avg_attempts': 0.0,
            'avg_recovery_time': 0.0
        }
    
    @abstractmethod
    async def execute(self, operation: Callable, *args, **kwargs) -> RetryResult:
        """执行带恢复策略的操作"""
        pass
    
    @abstractmethod
    def calculate_delay(self, attempt: int) -> float:
        """计算延迟时间"""
        pass
    
    def should_retry(self, exception: Exception, attempt: int) -> bool:
        """判断是否应该重试"""
        # 超过最大重试次数
        if attempt >= self.config.max_attempts:
            return False
        
        # 检查停止条件
        for stop_exc in self.config.stop_on:
            if isinstance(exception, stop_exc):
                return False
        
        # 检查重试条件
        for retry_exc in self.config.retry_on:
            if isinstance(exception, retry_exc):
                return True
        
        return False
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            'name': self.name,
            'type': self.__class__.__name__,
            'config': {
                'max_attempts': self.config.max_attempts,
                'base_delay': self.config.base_delay,
                'max_delay': self.config.max_delay,
            },
            'stats': self._stats.copy()
        }
    
    def _update_stats(self, retry_result: RetryResult) -> None:
        """更新统计信息"""
        self._stats['total_attempts'] += retry_result.attempts
        
        if retry_result.success:
            self._stats['successful_recoveries'] += 1
        else:
            self._stats['failed_recoveries'] += 1
        
        # 计算平均值
        total_ops = self._stats['successful_recoveries'] + self._stats['failed_recoveries']
        if total_ops > 0:
            self._stats['avg_attempts'] = self._stats['total_attempts'] / total_ops
        
        # 更新平均恢复时间（简化计算）
        if retry_result.success:
            current_avg = self._stats['avg_recovery_time']
            new_avg = (current_avg * (self._stats['successful_recoveries'] - 1) + 
                      retry_result.total_time) / self._stats['successful_recoveries']
            self._stats['avg_recovery_time'] = new_avg


class LinearRecovery(RecoveryStrategy):
    """线性延迟恢复策略"""
    
    def calculate_delay(self, attempt: int) -> float:
        """线性增长延迟"""
        delay = self.config.base_delay * attempt
        return min(delay, self.config.max_delay)
    
    async def execute(self, operation: Callable, *args, **kwargs) -> RetryResult:
        """执行线性恢复"""
        start_time = time.time()
        result = RetryResult()
        
        for attempt in range(1, self.config.max_attempts + 1):
            attempt_start = time.time()
            
            try:
                if asyncio.iscoroutinefunction(operation):
                    if self.config.timeout:
                        operation_result = await asyncio.wait_for(
                            operation(*args, **kwargs),
                            timeout=self.config.timeout
                        )
                    else:
                        operation_result = await operation(*args, **kwargs)
                else:
                    operation_result = operation(*args, **kwargs)
                
                # 成功
                result.success = True
                result.result = operation_result
                result.attempts = attempt
                result.total_time = time.time() - start_time
                
                result.attempt_details.append({
                    'attempt': attempt,
                    'success': True,
                    'duration': time.time() - attempt_start,
                    'error': None
                })
                
                self._update_stats(result)
                logger.info(f"线性恢复成功，尝试次数: {attempt}")
                return result
                
            except Exception as e:
                attempt_duration = time.time() - attempt_start
                
                result.attempt_details.append({
                    'attempt': attempt,
                    'success': False,
                    'duration': attempt_duration,
                    'error': str(e)
                })
                
                if not self.should_retry(e, attempt):
                    result.exception = e
                    result.attempts = attempt
                    result.total_time = time.time() - start_time
                    self._update_stats(result)
                    logger.warning(f"线性恢复失败，最终异常: {e}")
                    return result
                
                # 计算延迟并等待
                if attempt < self.config.max_attempts:
                    delay = self.calculate_delay(attempt)
                    logger.info(f"线性恢复第{attempt}次失败，等待{delay}秒后重试: {e}")
                    await asyncio.sleep(delay)
        
        # 所有尝试都失败了
        result.attempts = self.config.max_attempts
        result.total_time = time.time() - start_time
        self._update_stats(result)
        
        return result


class ExponentialBackoffRecovery(RecoveryStrategy):
    """指数退避恢复策略"""
    
    def calculate_delay(self, attempt: int) -> float:
        """指数增长延迟"""
        delay = self.config.base_delay * (self.config.backoff_multiplier ** (attempt - 1))
        return min(delay, self.config.max_delay)
    
    async def execute(self, operation: Callable, *args, **kwargs) -> RetryResult:
        """执行指数退避恢复"""
        start_time = time.time()
        result = RetryResult()
        
        for attempt in range(1, self.config.max_attempts + 1):
            attempt_start = time.time()
            
            try:
                if asyncio.iscoroutinefunction(operation):
                    if self.config.timeout:
                        operation_result = await asyncio.wait_for(
                            operation(*args, **kwargs),
                            timeout=self.config.timeout
                        )
                    else:
                        operation_result = await operation(*args, **kwargs)
                else:
                    operation_result = operation(*args, **kwargs)
                
                result.success = True
                result.result = operation_result
                result.attempts = attempt
                result.total_time = time.time() - start_time
                
                result.attempt_details.append({
                    'attempt': attempt,
                    'success': True,
                    'duration': time.time() - attempt_start,
                    'error': None
                })
                
                self._update_stats(result)
                logger.info(f"指数退避恢复成功，尝试次数: {attempt}")
                return result
                
            except Exception as e:
                attempt_duration = time.time() - attempt_start
                
                result.attempt_details.append({
                    'attempt': attempt,
                    'success': False,
                    'duration': attempt_duration,
                    'error': str(e)
                })
                
                if not self.should_retry(e, attempt):
                    result.exception = e
                    result.attempts = attempt
                    result.total_time = time.time() - start_time
                    self._update_stats(result)
                    logger.warning(f"指数退避恢复失败，最终异常: {e}")
                    return result
                
                if attempt < self.config.max_attempts:
                    delay = self.calculate_delay(attempt)
                    logger.info(f"指数退避恢复第{attempt}次失败，等待{delay}秒后重试: {e}")
                    await asyncio.sleep(delay)
        
        result.attempts = self.config.max_attempts
        result.total_time = time.time() - start_time
        self._update_stats(result)
        
        return result


class JitteredBackoffRecovery(ExponentialBackoffRecovery):
    """带抖动的指数退避恢复策略"""
    
    def calculate_delay(self, attempt: int) -> float:
        """带抖动的指数延迟"""
        base_delay = super().calculate_delay(attempt)
        
        # 添加随机抖动
        jitter_range = base_delay * self.config.jitter_factor
        jitter = random.uniform(-jitter_range, jitter_range)
        
        delay = base_delay + jitter
        return max(0, min(delay, self.config.max_delay))


class ImmediateRecovery(RecoveryStrategy):
    """立即重试策略"""
    
    def calculate_delay(self, attempt: int) -> float:
        """无延迟"""
        return 0.0
    
    async def execute(self, operation: Callable, *args, **kwargs) -> RetryResult:
        """立即重试执行"""
        start_time = time.time()
        result = RetryResult()
        
        for attempt in range(1, self.config.max_attempts + 1):
            attempt_start = time.time()
            
            try:
                if asyncio.iscoroutinefunction(operation):
                    operation_result = await operation(*args, **kwargs)
                else:
                    operation_result = operation(*args, **kwargs)
                
                result.success = True
                result.result = operation_result
                result.attempts = attempt
                result.total_time = time.time() - start_time
                
                result.attempt_details.append({
                    'attempt': attempt,
                    'success': True,
                    'duration': time.time() - attempt_start,
                    'error': None
                })
                
                self._update_stats(result)
                return result
                
            except Exception as e:
                result.attempt_details.append({
                    'attempt': attempt,
                    'success': False,
                    'duration': time.time() - attempt_start,
                    'error': str(e)
                })
                
                if not self.should_retry(e, attempt):
                    result.exception = e
                    result.attempts = attempt
                    result.total_time = time.time() - start_time
                    self._update_stats(result)
                    return result
        
        result.attempts = self.config.max_attempts
        result.total_time = time.time() - start_time
        self._update_stats(result)
        
        return result


class CustomRecovery(RecoveryStrategy):
    """自定义恢复策略"""
    
    def __init__(self, name: str, 
                 delay_calculator: Callable[[int], float],
                 config: Optional[RetryConfig] = None):
        super().__init__(name, config)
        self._delay_calculator = delay_calculator
    
    def calculate_delay(self, attempt: int) -> float:
        """使用自定义延迟计算器"""
        try:
            delay = self._delay_calculator(attempt)
            return min(delay, self.config.max_delay)
        except Exception as e:
            logger.error(f"自定义延迟计算器错误: {e}")
            return self.config.base_delay
    
    async def execute(self, operation: Callable, *args, **kwargs) -> RetryResult:
        """执行自定义恢复策略"""
        # 复用指数退避的执行逻辑，只是延迟计算不同
        recovery_strategy = ExponentialBackoffRecovery(self.name, self.config)
        recovery_strategy.calculate_delay = self.calculate_delay
        return await recovery_strategy.execute(operation, *args, **kwargs)


class RecoveryManager:
    """恢复管理器"""
    
    def __init__(self):
        self._strategies: Dict[str, RecoveryStrategy] = {}
        self._default_config = RetryConfig()
    
    def register_strategy(self, strategy: RecoveryStrategy) -> None:
        """注册恢复策略"""
        self._strategies[strategy.name] = strategy
        logger.info(f"注册恢复策略: {strategy.name}")
    
    def get_strategy(self, name: str) -> Optional[RecoveryStrategy]:
        """获取恢复策略"""
        return self._strategies.get(name)
    
    def create_linear_recovery(self, name: str, config: Optional[RetryConfig] = None) -> LinearRecovery:
        """创建线性恢复策略"""
        strategy = LinearRecovery(name, config or self._default_config)
        self.register_strategy(strategy)
        return strategy
    
    def create_exponential_recovery(self, name: str, config: Optional[RetryConfig] = None) -> ExponentialBackoffRecovery:
        """创建指数退避恢复策略"""
        strategy = ExponentialBackoffRecovery(name, config or self._default_config)
        self.register_strategy(strategy)
        return strategy
    
    def create_jittered_recovery(self, name: str, config: Optional[RetryConfig] = None) -> JitteredBackoffRecovery:
        """创建带抖动恢复策略"""
        strategy = JitteredBackoffRecovery(name, config or self._default_config)
        self.register_strategy(strategy)
        return strategy
    
    def create_immediate_recovery(self, name: str, config: Optional[RetryConfig] = None) -> ImmediateRecovery:
        """创建立即重试策略"""
        strategy = ImmediateRecovery(name, config or self._default_config)
        self.register_strategy(strategy)
        return strategy
    
    def create_custom_recovery(self, name: str, 
                             delay_calculator: Callable[[int], float],
                             config: Optional[RetryConfig] = None) -> CustomRecovery:
        """创建自定义恢复策略"""
        strategy = CustomRecovery(name, delay_calculator, config or self._default_config)
        self.register_strategy(strategy)
        return strategy
    
    def get_all_stats(self) -> Dict[str, Dict[str, Any]]:
        """获取所有策略统计"""
        return {name: strategy.get_stats() for name, strategy in self._strategies.items()}
    
    def set_default_config(self, config: RetryConfig) -> None:
        """设置默认配置"""
        self._default_config = config


# 全局恢复管理器
_global_recovery_manager = RecoveryManager()


def get_recovery_manager() -> RecoveryManager:
    """获取全局恢复管理器"""
    return _global_recovery_manager


def create_retry_config(max_attempts: int = 3, 
                       base_delay: float = 1.0,
                       max_delay: float = 60.0,
                       backoff_multiplier: float = 2.0,
                       timeout: Optional[float] = None) -> RetryConfig:
    """创建重试配置的便捷函数"""
    return RetryConfig(
        max_attempts=max_attempts,
        base_delay=base_delay,
        max_delay=max_delay,
        backoff_multiplier=backoff_multiplier,
        timeout=timeout
    )


# 便捷函数
async def retry_with_exponential_backoff(operation: Callable, 
                                       max_attempts: int = 3,
                                       base_delay: float = 1.0,
                                       max_delay: float = 60.0,
                                       *args, **kwargs) -> Any:
    """使用指数退避重试操作的便捷函数"""
    config = create_retry_config(max_attempts, base_delay, max_delay)
    strategy = ExponentialBackoffRecovery("temp", config)
    
    result = await strategy.execute(operation, *args, **kwargs)
    
    if result.success:
        return result.result
    else:
        raise result.exception or Exception("重试失败")


async def retry_with_linear_backoff(operation: Callable,
                                  max_attempts: int = 3,
                                  base_delay: float = 1.0,
                                  *args, **kwargs) -> Any:
    """使用线性退避重试操作的便捷函数"""
    config = create_retry_config(max_attempts, base_delay)
    strategy = LinearRecovery("temp", config)
    
    result = await strategy.execute(operation, *args, **kwargs)
    
    if result.success:
        return result.result
    else:
        raise result.exception or Exception("重试失败")