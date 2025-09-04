"""
降级策略实现

提供服务降级机制，包括缓存降级、默认值降级等策略。
Epic 2 Story 2.5 实现。
"""

import asyncio
import json
import time
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union, Callable
from enum import Enum

from .exceptions import DegradationError

logger = logging.getLogger(__name__)


class DegradationLevel(str, Enum):
    """降级级别"""
    NONE = "none"          # 无降级
    PARTIAL = "partial"    # 部分降级
    FULL = "full"          # 完全降级


@dataclass
class DegradationConfig:
    """降级配置"""
    enabled: bool = True
    max_cache_size: int = 1000
    cache_ttl: float = 300.0  # 缓存TTL（秒）
    enable_default_values: bool = True
    fallback_timeout: float = 5.0
    degradation_threshold: float = 0.7  # 降级触发阈值
    recovery_threshold: float = 0.3     # 恢复阈值


class DegradationStrategy(ABC):
    """降级策略抽象基类"""
    
    def __init__(self, name: str, config: Optional[DegradationConfig] = None):
        self.name = name
        self.config = config or DegradationConfig()
        self.level = DegradationLevel.NONE
        self._enabled = self.config.enabled
        
    @abstractmethod
    async def execute(self, 
                     operation: Callable,
                     *args,
                     fallback_data: Optional[Any] = None,
                     **kwargs) -> Any:
        """
        执行带降级的操作
        
        Args:
            operation: 原始操作
            *args: 位置参数
            fallback_data: 降级数据
            **kwargs: 关键字参数
            
        Returns:
            操作结果或降级结果
        """
        pass
    
    def set_level(self, level: DegradationLevel) -> None:
        """设置降级级别"""
        self.level = level
        logger.info(f"降级策略 {self.name} 设置为 {level.value} 级别")
    
    def enable(self) -> None:
        """启用降级"""
        self._enabled = True
        logger.info(f"降级策略 {self.name} 已启用")
    
    def disable(self) -> None:
        """禁用降级"""
        self._enabled = False
        self.level = DegradationLevel.NONE
        logger.info(f"降级策略 {self.name} 已禁用")
    
    def is_enabled(self) -> bool:
        """是否启用"""
        return self._enabled
    
    def should_degrade(self, error_rate: float) -> bool:
        """判断是否应该降级"""
        if not self._enabled:
            return False
        
        if self.level == DegradationLevel.NONE:
            return error_rate >= self.config.degradation_threshold
        
        # 已经在降级状态，检查是否应该恢复
        return error_rate >= self.config.recovery_threshold
    
    @abstractmethod
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        pass


class CacheDegradation(DegradationStrategy):
    """缓存降级策略"""
    
    def __init__(self, name: str, config: Optional[DegradationConfig] = None):
        super().__init__(name, config)
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._cache_hits = 0
        self._cache_misses = 0
        self._total_requests = 0
        
    async def execute(self, 
                     operation: Callable,
                     *args,
                     fallback_data: Optional[Any] = None,
                     cache_key: Optional[str] = None,
                     **kwargs) -> Any:
        """
        执行带缓存降级的操作
        
        Args:
            operation: 原始操作
            *args: 位置参数
            fallback_data: 降级数据
            cache_key: 缓存键
            **kwargs: 关键字参数
            
        Returns:
            操作结果或缓存结果
        """
        self._total_requests += 1
        
        # 生成缓存键
        if not cache_key:
            cache_key = self._generate_cache_key(operation, args, kwargs)
        
        # 如果在降级状态，优先使用缓存
        if self.level != DegradationLevel.NONE:
            cached_result = self._get_from_cache(cache_key)
            if cached_result is not None:
                self._cache_hits += 1
                logger.info(f"缓存降级 {self.name} 返回缓存结果: {cache_key}")
                return cached_result
        
        try:
            # 执行原始操作
            if asyncio.iscoroutinefunction(operation):
                result = await asyncio.wait_for(
                    operation(*args, **kwargs),
                    timeout=self.config.fallback_timeout
                )
            else:
                result = operation(*args, **kwargs)
            
            # 缓存结果
            self._put_to_cache(cache_key, result)
            self._cache_misses += 1
            
            return result
            
        except Exception as e:
            # 操作失败，尝试从缓存获取
            cached_result = self._get_from_cache(cache_key)
            if cached_result is not None:
                self._cache_hits += 1
                logger.warning(f"操作失败，使用缓存降级: {cache_key}, 错误: {e}")
                return cached_result
            
            # 使用fallback数据
            if fallback_data is not None:
                logger.warning(f"使用默认降级数据: {cache_key}, 错误: {e}")
                return fallback_data
            
            # 抛出降级错误
            raise DegradationError(
                f"缓存降级失败，无可用数据: {e}",
                degradation_type="cache",
                service_name=self.name,
                cause=e
            )
    
    def _generate_cache_key(self, operation: Callable, args: tuple, kwargs: dict) -> str:
        """生成缓存键"""
        key_parts = [
            operation.__name__ if hasattr(operation, '__name__') else str(operation),
            str(hash(args)) if args else "",
            str(hash(tuple(sorted(kwargs.items())))) if kwargs else ""
        ]
        return f"{self.name}:{':'.join(filter(None, key_parts))}"
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """从缓存获取数据"""
        if key not in self._cache:
            return None
        
        entry = self._cache[key]
        if time.time() - entry['timestamp'] > self.config.cache_ttl:
            # 缓存过期
            del self._cache[key]
            return None
        
        return entry['data']
    
    def _put_to_cache(self, key: str, data: Any) -> None:
        """存储到缓存"""
        # 检查缓存大小限制
        if len(self._cache) >= self.config.max_cache_size:
            self._evict_oldest()
        
        self._cache[key] = {
            'data': data,
            'timestamp': time.time()
        }
    
    def _evict_oldest(self) -> None:
        """驱逐最旧的缓存条目"""
        if not self._cache:
            return
        
        oldest_key = min(self._cache.keys(), 
                        key=lambda k: self._cache[k]['timestamp'])
        del self._cache[oldest_key]
    
    def clear_cache(self) -> None:
        """清空缓存"""
        self._cache.clear()
        logger.info(f"缓存降级 {self.name} 缓存已清空")
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """获取缓存统计"""
        total = self._cache_hits + self._cache_misses
        hit_rate = self._cache_hits / total if total > 0 else 0.0
        
        return {
            'cache_size': len(self._cache),
            'cache_hits': self._cache_hits,
            'cache_misses': self._cache_misses,
            'hit_rate': hit_rate,
            'total_requests': self._total_requests
        }
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            'name': self.name,
            'type': 'cache',
            'level': self.level.value,
            'enabled': self._enabled,
            **self.get_cache_stats()
        }


class DefaultValueDegradation(DegradationStrategy):
    """默认值降级策略"""
    
    def __init__(self, name: str, 
                 default_values: Optional[Dict[str, Any]] = None,
                 config: Optional[DegradationConfig] = None):
        super().__init__(name, config)
        self.default_values = default_values or {}
        self._fallback_count = 0
        self._success_count = 0
        
    async def execute(self, 
                     operation: Callable,
                     *args,
                     fallback_data: Optional[Any] = None,
                     operation_name: Optional[str] = None,
                     **kwargs) -> Any:
        """
        执行带默认值降级的操作
        
        Args:
            operation: 原始操作
            *args: 位置参数
            fallback_data: 降级数据
            operation_name: 操作名称
            **kwargs: 关键字参数
            
        Returns:
            操作结果或默认值
        """
        # 如果完全降级，直接返回默认值
        if self.level == DegradationLevel.FULL:
            return self._get_default_value(operation_name, fallback_data)
        
        try:
            # 执行原始操作
            if asyncio.iscoroutinefunction(operation):
                result = await asyncio.wait_for(
                    operation(*args, **kwargs),
                    timeout=self.config.fallback_timeout
                )
            else:
                result = operation(*args, **kwargs)
            
            self._success_count += 1
            return result
            
        except Exception as e:
            self._fallback_count += 1
            
            # 使用默认值降级
            default_value = self._get_default_value(operation_name, fallback_data)
            
            logger.warning(
                f"操作失败，使用默认值降级: {operation_name or 'unknown'}, "
                f"错误: {e}, 默认值: {default_value}"
            )
            
            return default_value
    
    def _get_default_value(self, operation_name: Optional[str], fallback_data: Optional[Any]) -> Any:
        """获取默认值"""
        # 优先使用提供的fallback_data
        if fallback_data is not None:
            return fallback_data
        
        # 使用配置的默认值
        if operation_name and operation_name in self.default_values:
            return self.default_values[operation_name]
        
        # 使用通用默认值
        if '_default' in self.default_values:
            return self.default_values['_default']
        
        # 返回空结果
        return {
            'error': 'Service unavailable',
            'message': 'Using degraded service response',
            'timestamp': time.time()
        }
    
    def set_default_value(self, operation_name: str, value: Any) -> None:
        """设置操作的默认值"""
        self.default_values[operation_name] = value
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        total = self._success_count + self._fallback_count
        fallback_rate = self._fallback_count / total if total > 0 else 0.0
        
        return {
            'name': self.name,
            'type': 'default_value',
            'level': self.level.value,
            'enabled': self._enabled,
            'success_count': self._success_count,
            'fallback_count': self._fallback_count,
            'fallback_rate': fallback_rate,
            'default_values_count': len(self.default_values)
        }


class HybridDegradation(DegradationStrategy):
    """混合降级策略"""
    
    def __init__(self, name: str, 
                 cache_strategy: Optional[CacheDegradation] = None,
                 default_strategy: Optional[DefaultValueDegradation] = None,
                 config: Optional[DegradationConfig] = None):
        super().__init__(name, config)
        self.cache_strategy = cache_strategy or CacheDegradation(f"{name}_cache", config)
        self.default_strategy = default_strategy or DefaultValueDegradation(f"{name}_default", config=config)
        
    async def execute(self, 
                     operation: Callable,
                     *args,
                     fallback_data: Optional[Any] = None,
                     cache_key: Optional[str] = None,
                     operation_name: Optional[str] = None,
                     **kwargs) -> Any:
        """
        执行混合降级策略
        优先级: 原始操作 -> 缓存 -> 默认值
        """
        try:
            # 首先尝试缓存策略
            return await self.cache_strategy.execute(
                operation, *args, 
                fallback_data=None,  # 缓存失败时不直接使用fallback
                cache_key=cache_key,
                **kwargs
            )
            
        except DegradationError:
            # 缓存降级失败，尝试默认值降级
            logger.info(f"缓存降级失败，尝试默认值降级: {operation_name}")
            
            return await self.default_strategy.execute(
                operation, *args,
                fallback_data=fallback_data,
                operation_name=operation_name,
                **kwargs
            )
    
    def set_level(self, level: DegradationLevel) -> None:
        """设置降级级别"""
        super().set_level(level)
        self.cache_strategy.set_level(level)
        self.default_strategy.set_level(level)
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            'name': self.name,
            'type': 'hybrid',
            'level': self.level.value,
            'enabled': self._enabled,
            'cache_stats': self.cache_strategy.get_stats(),
            'default_stats': self.default_strategy.get_stats()
        }


class DegradationManager:
    """降级管理器"""
    
    def __init__(self):
        self._strategies: Dict[str, DegradationStrategy] = {}
        self._auto_degradation = True
        self._global_error_rate = 0.0
        
    def register_strategy(self, strategy: DegradationStrategy) -> None:
        """注册降级策略"""
        self._strategies[strategy.name] = strategy
        logger.info(f"注册降级策略: {strategy.name}")
    
    def get_strategy(self, name: str) -> Optional[DegradationStrategy]:
        """获取降级策略"""
        return self._strategies.get(name)
    
    def set_degradation_level(self, strategy_name: str, level: DegradationLevel) -> None:
        """设置降级级别"""
        strategy = self._strategies.get(strategy_name)
        if strategy:
            strategy.set_level(level)
    
    def set_global_degradation_level(self, level: DegradationLevel) -> None:
        """设置全局降级级别"""
        for strategy in self._strategies.values():
            strategy.set_level(level)
    
    def update_error_rate(self, error_rate: float) -> None:
        """更新全局错误率"""
        self._global_error_rate = error_rate
        
        if self._auto_degradation:
            self._auto_adjust_degradation_levels()
    
    def _auto_adjust_degradation_levels(self) -> None:
        """自动调整降级级别"""
        if self._global_error_rate >= 0.8:
            target_level = DegradationLevel.FULL
        elif self._global_error_rate >= 0.5:
            target_level = DegradationLevel.PARTIAL
        else:
            target_level = DegradationLevel.NONE
        
        for strategy in self._strategies.values():
            if strategy.should_degrade(self._global_error_rate):
                strategy.set_level(target_level)
    
    def get_all_stats(self) -> Dict[str, Dict[str, Any]]:
        """获取所有策略统计"""
        return {name: strategy.get_stats() for name, strategy in self._strategies.items()}
    
    def enable_auto_degradation(self) -> None:
        """启用自动降级"""
        self._auto_degradation = True
    
    def disable_auto_degradation(self) -> None:
        """禁用自动降级"""
        self._auto_degradation = False


# 全局降级管理器
_global_degradation_manager = DegradationManager()


def get_degradation_manager() -> DegradationManager:
    """获取全局降级管理器"""
    return _global_degradation_manager


def get_degradation_strategy(name: str) -> Optional[DegradationStrategy]:
    """获取全局降级策略"""
    return _global_degradation_manager.get_strategy(name)