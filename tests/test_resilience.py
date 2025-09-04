"""
弹性系统测试套件

测试错误处理、熔断器、降级策略等弹性功能。
Epic 2 Story 2.5 实现。
"""

import asyncio
import pytest
import time
from unittest.mock import Mock, AsyncMock, patch

from src.query_api.resilience import (
    # 异常类
    SystemError, ServiceError, ResourceError, ValidationError,
    CircuitBreakerError, DegradationError, TimeoutError,
    
    # 熔断器
    CircuitBreaker, CircuitState, CircuitBreakerConfig,
    
    # 降级策略
    CacheDegradation, DefaultValueDegradation, DegradationConfig,
    
    # 错误处理
    ErrorHandler, ErrorContext, ErrorResponse,
    
    # 监控
    ErrorMonitor, AlertRule, AlertType, AlertLevel,
    
    # 恢复策略
    ExponentialBackoffRecovery, LinearRecovery, RetryConfig,
    
    # 管理器
    ResilienceManager, ResilienceConfig, get_resilience_manager
)


class TestExceptions:
    """测试异常类"""
    
    def test_resilience_exception_creation(self):
        """测试弹性异常创建"""
        exc = SystemError("测试系统错误", service_name="test_service")
        
        assert exc.service_name == "test_service"
        assert exc.error_code.value == "1000"
        assert exc.category.value == "system"
        assert exc.severity.value == "high"
        assert exc.error_id.startswith("1000-")
    
    def test_exception_to_dict(self):
        """测试异常转换为字典"""
        exc = ServiceError(
            "测试服务错误",
            service_name="test_service",
            operation_name="test_operation",
            context={'key': 'value'}
        )
        
        result = exc.to_dict()
        
        assert result['error_code'] == "2000"
        assert result['service_name'] == "test_service"
        assert result['operation_name'] == "test_operation"
        assert result['context']['key'] == "value"
    
    def test_validation_error_with_field(self):
        """测试包含字段名的验证错误"""
        exc = ValidationError("无效的字段值", field_name="username")
        
        assert exc.context['field_name'] == "username"
        assert exc.severity.value == "low"


class TestCircuitBreaker:
    """测试熔断器"""
    
    @pytest.fixture
    def circuit_breaker(self):
        """熔断器测试夹具"""
        config = CircuitBreakerConfig(
            failure_threshold=3,
            failure_rate_threshold=0.5,
            recovery_timeout=1.0,  # 短恢复时间用于测试
            request_volume_threshold=5
        )
        return CircuitBreaker("test_cb", config)
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_normal_operation(self, circuit_breaker):
        """测试熔断器正常操作"""
        async def successful_operation():
            return "success"
        
        result = await circuit_breaker.call(successful_operation)
        assert result == "success"
        assert circuit_breaker.get_state() == CircuitState.CLOSED
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_opens_on_failures(self, circuit_breaker):
        """测试熔断器在失败时打开"""
        async def failing_operation():
            raise Exception("操作失败")
        
        # 触发足够的失败次数
        for _ in range(6):  # 超过 request_volume_threshold
            try:
                await circuit_breaker.call(failing_operation)
            except:
                pass
        
        # 熔断器应该打开
        assert circuit_breaker.get_state() == CircuitState.OPEN
        
        # 后续调用应该快速失败
        with pytest.raises(CircuitBreakerError):
            await circuit_breaker.call(failing_operation)
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_recovery(self, circuit_breaker):
        """测试熔断器恢复"""
        async def failing_operation():
            raise Exception("操作失败")
        
        async def successful_operation():
            return "success"
        
        # 触发熔断器打开
        for _ in range(6):
            try:
                await circuit_breaker.call(failing_operation)
            except:
                pass
        
        assert circuit_breaker.get_state() == CircuitState.OPEN
        
        # 等待恢复时间
        await asyncio.sleep(1.1)
        
        # 应该转到半开状态并成功恢复
        result = await circuit_breaker.call(successful_operation)
        assert result == "success"
        assert circuit_breaker.get_state() == CircuitState.CLOSED
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_context_manager(self, circuit_breaker):
        """测试熔断器上下文管理器"""
        async with circuit_breaker.protect():
            # 正常操作
            pass
        
        assert circuit_breaker.get_state() == CircuitState.CLOSED


class TestDegradationStrategies:
    """测试降级策略"""
    
    @pytest.fixture
    def cache_degradation(self):
        """缓存降级策略测试夹具"""
        config = DegradationConfig(cache_ttl=1.0, max_cache_size=10)
        return CacheDegradation("test_cache", config)
    
    @pytest.fixture
    def default_degradation(self):
        """默认值降级策略测试夹具"""
        default_values = {
            'test_operation': {'default': True, 'value': 'fallback'},
            '_default': {'error': 'Service unavailable'}
        }
        return DefaultValueDegradation("test_default", default_values)
    
    @pytest.mark.asyncio
    async def test_cache_degradation_success(self, cache_degradation):
        """测试缓存降级成功场景"""
        async def data_operation():
            return {'data': 'success', 'timestamp': time.time()}
        
        # 第一次调用，应该执行操作并缓存
        result1 = await cache_degradation.execute(data_operation)
        assert result1['data'] == 'success'
        
        # 第二次调用，应该从缓存返回
        result2 = await cache_degradation.execute(data_operation, cache_key="test_key")
        # 因为使用了缓存键，应该是新的调用结果
        assert result2['data'] == 'success'
    
    @pytest.mark.asyncio
    async def test_cache_degradation_fallback(self, cache_degradation):
        """测试缓存降级失败回退"""
        async def failing_operation():
            raise Exception("操作失败")
        
        fallback_data = {'cached': True, 'data': 'fallback'}
        
        # 没有缓存时应该使用fallback
        result = await cache_degradation.execute(
            failing_operation, 
            fallback_data=fallback_data
        )
        assert result == fallback_data
    
    @pytest.mark.asyncio
    async def test_default_value_degradation(self, default_degradation):
        """测试默认值降级"""
        async def failing_operation():
            raise Exception("操作失败")
        
        # 使用配置的默认值
        result = await default_degradation.execute(
            failing_operation,
            operation_name="test_operation"
        )
        assert result['default'] is True
        assert result['value'] == 'fallback'
        
        # 使用通用默认值
        result2 = await default_degradation.execute(
            failing_operation,
            operation_name="unknown_operation"
        )
        assert result2['error'] == 'Service unavailable'


class TestErrorHandler:
    """测试错误处理器"""
    
    @pytest.fixture
    def error_handler(self):
        """错误处理器测试夹具"""
        return ErrorHandler("test_service", enable_detailed_logging=True)
    
    @pytest.mark.asyncio
    async def test_handle_error_with_resilience_exception(self, error_handler):
        """测试处理弹性异常"""
        exc = ServiceError("测试服务错误", service_name="test_service")
        
        response = await error_handler.handle_error(exc)
        
        assert response.success is False
        assert response.error_code == "2000"
        assert response.error_message == "测试服务错误"
        assert response.context is not None
    
    @pytest.mark.asyncio
    async def test_handle_error_with_standard_exception(self, error_handler):
        """测试处理标准异常"""
        exc = ValueError("无效的参数值")
        
        response = await error_handler.handle_error(exc)
        
        assert response.success is False
        assert response.error_code == "4000"  # 映射为ValidationError
        assert "无效的参数值" in response.error_message
    
    @pytest.mark.asyncio
    async def test_safe_execute_success(self, error_handler):
        """测试安全执行成功场景"""
        async def successful_operation(x, y):
            return x + y
        
        result = await error_handler.safe_execute(
            successful_operation, 2, 3
        )
        assert result == 5
    
    @pytest.mark.asyncio
    async def test_safe_execute_with_error(self, error_handler):
        """测试安全执行错误场景"""
        def failing_operation():
            raise ValueError("操作失败")
        
        result = await error_handler.safe_execute(
            failing_operation,
            default_result="default_value"
        )
        
        # 应该返回ErrorResponse，因为这不是低严重程度错误
        assert isinstance(result, ErrorResponse)
        assert result.success is False
    
    @pytest.mark.asyncio
    async def test_error_boundary_context(self, error_handler):
        """测试错误边界上下文管理器"""
        context = ErrorContext(service_name="test_service", operation_name="test_op")
        
        with pytest.raises(ValueError):
            async with error_handler.error_boundary(context=context, reraise=True):
                raise ValueError("测试错误")
        
        # 检查上下文中是否记录了错误响应
        assert 'error_response' in context.metadata


class TestMonitoring:
    """测试监控功能"""
    
    @pytest.fixture
    def error_monitor(self):
        """错误监控器测试夹具"""
        return ErrorMonitor(stats_window=60)  # 1分钟窗口
    
    def test_record_error(self, error_monitor):
        """测试记录错误"""
        exc = ServiceError("测试错误")
        
        error_monitor.record_error(exc, "test_service", "test_operation")
        
        stats = error_monitor.get_stats()
        assert stats['total_errors'] > 0
        assert 'service' in stats['errors_by_category']
    
    def test_record_success(self, error_monitor):
        """测试记录成功"""
        error_monitor.record_success(0.5)  # 0.5秒响应时间
        
        stats = error_monitor.get_stats()
        assert stats['avg_response_time'] > 0
    
    def test_alert_rules(self, error_monitor):
        """测试告警规则"""
        rule = AlertRule(
            name="test_rule",
            alert_type=AlertType.ERROR_RATE,
            level=AlertLevel.WARNING,
            threshold=0.1
        )
        
        error_monitor.add_alert_rule(rule)
        assert len(error_monitor.alert_rules) == 1
        
        # 移除规则
        removed = error_monitor.remove_alert_rule("test_rule")
        assert removed is True
        assert len(error_monitor.alert_rules) == 0


class TestRecoveryStrategies:
    """测试恢复策略"""
    
    @pytest.fixture
    def retry_config(self):
        """重试配置测试夹具"""
        return RetryConfig(
            max_attempts=3,
            base_delay=0.1,  # 短延迟用于测试
            max_delay=1.0,
            backoff_multiplier=2.0
        )
    
    @pytest.fixture
    def exponential_recovery(self, retry_config):
        """指数退避恢复策略测试夹具"""
        return ExponentialBackoffRecovery("test_recovery", retry_config)
    
    @pytest.mark.asyncio
    async def test_exponential_recovery_success(self, exponential_recovery):
        """测试指数退避恢复成功"""
        call_count = 0
        
        async def flaky_operation():
            nonlocal call_count
            call_count += 1
            if call_count < 2:  # 第一次失败，第二次成功
                raise Exception("临时错误")
            return "success"
        
        result = await exponential_recovery.execute(flaky_operation)
        
        assert result.success is True
        assert result.result == "success"
        assert result.attempts == 2
        assert len(result.attempt_details) == 2
    
    @pytest.mark.asyncio
    async def test_exponential_recovery_failure(self, exponential_recovery):
        """测试指数退避恢复失败"""
        async def always_failing_operation():
            raise Exception("持续错误")
        
        result = await exponential_recovery.execute(always_failing_operation)
        
        assert result.success is False
        assert result.attempts == 3  # max_attempts
        assert len(result.attempt_details) == 3
        assert all(not detail['success'] for detail in result.attempt_details)
    
    def test_delay_calculation(self, exponential_recovery):
        """测试延迟计算"""
        delay1 = exponential_recovery.calculate_delay(1)
        delay2 = exponential_recovery.calculate_delay(2)
        delay3 = exponential_recovery.calculate_delay(3)
        
        assert delay1 == 0.1  # base_delay
        assert delay2 == 0.2  # base_delay * multiplier
        assert delay3 == 0.4  # base_delay * multiplier^2


class TestResilienceManager:
    """测试弹性管理器"""
    
    @pytest.fixture
    def resilience_config(self):
        """弹性配置测试夹具"""
        return ResilienceConfig(
            service_name="test_service",
            enable_circuit_breaker=True,
            enable_degradation=True,
            enable_recovery=True,
            enable_monitoring=True
        )
    
    @pytest.fixture
    def resilience_manager(self, resilience_config):
        """弹性管理器测试夹具"""
        return ResilienceManager(resilience_config)
    
    @pytest.mark.asyncio
    async def test_execute_with_resilience_success(self, resilience_manager):
        """测试弹性执行成功场景"""
        async def successful_operation(x, y):
            return x * y
        
        result = await resilience_manager.execute_with_resilience(
            successful_operation, "multiply", 3, 4
        )
        
        assert result == 12
    
    @pytest.mark.asyncio
    async def test_execute_with_resilience_with_fallback(self, resilience_manager):
        """测试弹性执行失败回退"""
        async def failing_operation():
            raise Exception("操作失败")
        
        fallback_data = {"fallback": True, "value": "default"}
        
        result = await resilience_manager.execute_with_resilience(
            failing_operation,
            "failing_op",
            fallback_data=fallback_data,
            enable_circuit_breaker=False  # 禁用熔断器简化测试
        )
        
        assert result == fallback_data
    
    def test_health_status(self, resilience_manager):
        """测试健康状态"""
        health = resilience_manager.get_health_status()
        
        assert health['service_name'] == "test_service"
        assert 'mode' in health
        assert 'health_score' in health
        assert 'performance_metrics' in health
    
    def test_resilience_stats(self, resilience_manager):
        """测试弹性统计"""
        stats = resilience_manager.get_resilience_stats()
        
        assert stats['service_name'] == "test_service"
        assert 'config' in stats
        assert 'circuit_breaker' in stats or not stats['config']['circuit_breaker_enabled']


class TestIntegration:
    """集成测试"""
    
    @pytest.mark.asyncio
    async def test_full_resilience_stack(self):
        """测试完整弹性堆栈"""
        # 创建服务配置
        config = ResilienceConfig(
            service_name="integration_test",
            enable_circuit_breaker=True,
            enable_degradation=True,
            enable_recovery=True,
            enable_monitoring=False  # 禁用监控避免复杂性
        )
        
        manager = get_resilience_manager("integration_test", config)
        
        # 模拟不稳定的操作
        call_count = 0
        
        async def unstable_operation():
            nonlocal call_count
            call_count += 1
            
            # 前几次调用失败，然后成功
            if call_count <= 2:
                raise Exception(f"失败 #{call_count}")
            return f"成功 #{call_count}"
        
        # 执行弹性调用，应该通过重试成功
        result = await manager.execute_with_resilience(
            unstable_operation,
            "unstable_test",
            fallback_data="fallback_result"
        )
        
        assert "成功" in result
        
        # 检查统计信息
        stats = manager.get_resilience_stats()
        assert stats['service_name'] == "integration_test"
    
    @pytest.mark.asyncio
    async def test_resilient_decorator(self):
        """测试弹性装饰器"""
        from src.query_api.resilience import resilient
        
        call_count = 0
        
        @resilient(service_name="decorator_test", fallback_data="decorator_fallback")
        async def decorated_operation():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise Exception("装饰器测试失败")
            return "装饰器测试成功"
        
        # 第一次调用会重试并成功
        result = await decorated_operation()
        assert result == "装饰器测试成功"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])