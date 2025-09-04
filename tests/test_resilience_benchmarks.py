"""
弹性系统性能基准测试

验证错误处理、熔断器、降级策略等功能的性能表现。
Epic 2 Story 2.5 实现。
"""

import asyncio
import time
import statistics
from typing import List, Dict, Any
from concurrent.futures import ThreadPoolExecutor

from src.query_api.resilience import (
    get_resilience_manager,
    ResilienceConfig,
    CircuitBreakerConfig,
    RetryConfig,
    ErrorHandler,
    ErrorContext,
    CircuitBreaker,
    CacheDegradation,
    ExponentialBackoffRecovery
)


class BenchmarkResult:
    """基准测试结果"""
    
    def __init__(self, name: str):
        self.name = name
        self.execution_times: List[float] = []
        self.success_count = 0
        self.failure_count = 0
        self.total_operations = 0
        
    def add_result(self, execution_time: float, success: bool):
        """添加测试结果"""
        self.execution_times.append(execution_time)
        self.total_operations += 1
        if success:
            self.success_count += 1
        else:
            self.failure_count += 1
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        if not self.execution_times:
            return {
                'name': self.name,
                'total_operations': 0,
                'success_rate': 0.0,
                'avg_time': 0.0,
                'min_time': 0.0,
                'max_time': 0.0,
                'p95_time': 0.0,
                'p99_time': 0.0
            }
        
        sorted_times = sorted(self.execution_times)
        
        return {
            'name': self.name,
            'total_operations': self.total_operations,
            'success_count': self.success_count,
            'failure_count': self.failure_count,
            'success_rate': self.success_count / self.total_operations * 100,
            'avg_time_ms': statistics.mean(self.execution_times) * 1000,
            'median_time_ms': statistics.median(self.execution_times) * 1000,
            'min_time_ms': min(self.execution_times) * 1000,
            'max_time_ms': max(self.execution_times) * 1000,
            'p95_time_ms': sorted_times[int(len(sorted_times) * 0.95)] * 1000,
            'p99_time_ms': sorted_times[int(len(sorted_times) * 0.99)] * 1000,
            'operations_per_second': self.total_operations / sum(self.execution_times) if self.execution_times else 0
        }


class ResilienceBenchmark:
    """弹性系统基准测试"""
    
    def __init__(self):
        self.results: List[BenchmarkResult] = []
    
    async def benchmark_error_handler_performance(self, iterations: int = 1000):
        """基准测试错误处理器性能"""
        print(f"开始错误处理器性能测试 - {iterations} 次迭代")
        
        handler = ErrorHandler("benchmark_service")
        context = ErrorContext(service_name="benchmark_service", operation_name="test_op")
        
        # 测试处理不同类型的错误
        test_cases = [
            ("ValidationError", ValueError("无效参数")),
            ("ServiceError", Exception("服务错误")),
            ("SystemError", RuntimeError("系统错误"))
        ]
        
        for case_name, exception in test_cases:
            result = BenchmarkResult(f"ErrorHandler_{case_name}")
            
            for _ in range(iterations):
                start_time = time.perf_counter()
                try:
                    await handler.handle_error(exception, context)
                    execution_time = time.perf_counter() - start_time
                    result.add_result(execution_time, True)
                except Exception:
                    execution_time = time.perf_counter() - start_time
                    result.add_result(execution_time, False)
            
            self.results.append(result)
    
    async def benchmark_circuit_breaker_performance(self, iterations: int = 1000):
        """基准测试熔断器性能"""
        print(f"开始熔断器性能测试 - {iterations} 次迭代")
        
        config = CircuitBreakerConfig(
            failure_threshold=5,
            failure_rate_threshold=0.5,
            recovery_timeout=1.0
        )
        circuit_breaker = CircuitBreaker("benchmark_cb", config)
        
        # 测试成功调用的性能
        async def successful_operation():
            await asyncio.sleep(0.001)  # 模拟1ms操作
            return "success"
        
        result = BenchmarkResult("CircuitBreaker_Success")
        
        for _ in range(iterations):
            start_time = time.perf_counter()
            try:
                await circuit_breaker.call(successful_operation)
                execution_time = time.perf_counter() - start_time
                result.add_result(execution_time, True)
            except Exception:
                execution_time = time.perf_counter() - start_time
                result.add_result(execution_time, False)
        
        self.results.append(result)
        
        # 测试熔断器打开时的快速失败
        async def failing_operation():
            raise Exception("操作失败")
        
        # 触发熔断器打开
        for _ in range(10):
            try:
                await circuit_breaker.call(failing_operation)
            except:
                pass
        
        # 测试快速失败性能
        result_fast_fail = BenchmarkResult("CircuitBreaker_FastFail")
        
        for _ in range(iterations):
            start_time = time.perf_counter()
            try:
                await circuit_breaker.call(failing_operation)
                execution_time = time.perf_counter() - start_time
                result_fast_fail.add_result(execution_time, True)
            except Exception:
                execution_time = time.perf_counter() - start_time
                result_fast_fail.add_result(execution_time, False)
        
        self.results.append(result_fast_fail)
    
    async def benchmark_degradation_performance(self, iterations: int = 1000):
        """基准测试降级策略性能"""
        print(f"开始降级策略性能测试 - {iterations} 次迭代")
        
        cache_degradation = CacheDegradation("benchmark_cache")
        
        # 测试缓存命中性能
        async def cached_operation():
            await asyncio.sleep(0.001)  # 模拟1ms数据库操作
            return {"data": "cached_result", "timestamp": time.time()}
        
        # 先填充缓存
        await cache_degradation.execute(cached_operation, cache_key="test_key")
        
        result_cache_hit = BenchmarkResult("CacheDegradation_Hit")
        
        for _ in range(iterations):
            start_time = time.perf_counter()
            try:
                await cache_degradation.execute(cached_operation, cache_key="test_key")
                execution_time = time.perf_counter() - start_time
                result_cache_hit.add_result(execution_time, True)
            except Exception:
                execution_time = time.perf_counter() - start_time
                result_cache_hit.add_result(execution_time, False)
        
        self.results.append(result_cache_hit)
        
        # 测试缓存未命中性能
        result_cache_miss = BenchmarkResult("CacheDegradation_Miss")
        
        for i in range(iterations):
            start_time = time.perf_counter()
            try:
                await cache_degradation.execute(cached_operation, cache_key=f"unique_key_{i}")
                execution_time = time.perf_counter() - start_time
                result_cache_miss.add_result(execution_time, True)
            except Exception:
                execution_time = time.perf_counter() - start_time
                result_cache_miss.add_result(execution_time, False)
        
        self.results.append(result_cache_miss)
    
    async def benchmark_recovery_strategy_performance(self, iterations: int = 100):
        """基准测试恢复策略性能"""
        print(f"开始恢复策略性能测试 - {iterations} 次迭代")
        
        config = RetryConfig(
            max_attempts=3,
            base_delay=0.01,  # 10ms基础延迟
            max_delay=0.1,    # 100ms最大延迟
            backoff_multiplier=2.0
        )
        recovery = ExponentialBackoffRecovery("benchmark_recovery", config)
        
        # 测试第一次就成功的情况
        async def immediate_success():
            return "immediate_success"
        
        result_immediate = BenchmarkResult("Recovery_ImmediateSuccess")
        
        for _ in range(iterations):
            start_time = time.perf_counter()
            try:
                result = await recovery.execute(immediate_success)
                execution_time = time.perf_counter() - start_time
                result_immediate.add_result(execution_time, result.success)
            except Exception:
                execution_time = time.perf_counter() - start_time
                result_immediate.add_result(execution_time, False)
        
        self.results.append(result_immediate)
        
        # 测试重试后成功的情况
        call_count = 0
        
        async def retry_then_success():
            nonlocal call_count
            call_count += 1
            if call_count % 2 == 1:  # 第一次失败，第二次成功
                raise Exception("临时错误")
            return "retry_success"
        
        result_retry = BenchmarkResult("Recovery_RetrySuccess")
        
        for _ in range(iterations):
            call_count = 0  # 重置计数器
            start_time = time.perf_counter()
            try:
                result = await recovery.execute(retry_then_success)
                execution_time = time.perf_counter() - start_time
                result_retry.add_result(execution_time, result.success)
            except Exception:
                execution_time = time.perf_counter() - start_time
                result_retry.add_result(execution_time, False)
        
        self.results.append(result_retry)
    
    async def benchmark_resilience_manager_performance(self, iterations: int = 500):
        """基准测试弹性管理器性能"""
        print(f"开始弹性管理器性能测试 - {iterations} 次迭代")
        
        config = ResilienceConfig(
            service_name="benchmark_manager",
            enable_circuit_breaker=True,
            enable_degradation=True,
            enable_recovery=True,
            enable_monitoring=False  # 禁用监控避免性能影响
        )
        
        manager = get_resilience_manager("benchmark_manager", config)
        
        # 测试成功操作
        async def successful_operation():
            await asyncio.sleep(0.001)  # 1ms模拟操作
            return "manager_success"
        
        result_success = BenchmarkResult("ResilienceManager_Success")
        
        for _ in range(iterations):
            start_time = time.perf_counter()
            try:
                result = await manager.execute_with_resilience(
                    successful_operation,
                    "benchmark_operation"
                )
                execution_time = time.perf_counter() - start_time
                result_success.add_result(execution_time, True)
            except Exception:
                execution_time = time.perf_counter() - start_time
                result_success.add_result(execution_time, False)
        
        self.results.append(result_success)
        
        # 测试带降级的失败操作
        async def failing_operation():
            raise Exception("管理器测试失败")
        
        fallback_data = {"fallback": True, "data": "fallback_result"}
        
        result_fallback = BenchmarkResult("ResilienceManager_Fallback")
        
        for _ in range(iterations):
            start_time = time.perf_counter()
            try:
                result = await manager.execute_with_resilience(
                    failing_operation,
                    "failing_operation",
                    fallback_data=fallback_data,
                    enable_circuit_breaker=False  # 禁用熔断器避免复杂性
                )
                execution_time = time.perf_counter() - start_time
                result_fallback.add_result(execution_time, result == fallback_data)
            except Exception:
                execution_time = time.perf_counter() - start_time
                result_fallback.add_result(execution_time, False)
        
        self.results.append(result_fallback)
    
    async def benchmark_concurrent_load(self, concurrent_users: int = 50, operations_per_user: int = 20):
        """基准测试并发负载"""
        print(f"开始并发负载测试 - {concurrent_users} 用户, 每用户 {operations_per_user} 操作")
        
        config = ResilienceConfig(
            service_name="benchmark_concurrent",
            enable_circuit_breaker=True,
            enable_degradation=True,
            enable_recovery=True,
            enable_monitoring=False
        )
        
        manager = get_resilience_manager("benchmark_concurrent", config)
        
        async def simulate_user_operations(user_id: int):
            """模拟用户操作"""
            user_results = BenchmarkResult(f"ConcurrentUser_{user_id}")
            
            for op_id in range(operations_per_user):
                start_time = time.perf_counter()
                try:
                    # 模拟不同的操作延迟和失败率
                    operation_delay = 0.001 + (op_id % 5) * 0.0005  # 1-3ms延迟
                    fail_probability = 0.1 if op_id % 10 == 0 else 0.0  # 10%失败率
                    
                    async def user_operation():
                        await asyncio.sleep(operation_delay)
                        if asyncio.get_running_loop().time() * 1000 % 10 < fail_probability * 10:
                            raise Exception(f"用户 {user_id} 操作 {op_id} 失败")
                        return f"用户 {user_id} 操作 {op_id} 成功"
                    
                    result = await manager.execute_with_resilience(
                        user_operation,
                        f"user_{user_id}_op_{op_id}",
                        fallback_data=f"用户 {user_id} 降级结果"
                    )
                    
                    execution_time = time.perf_counter() - start_time
                    user_results.add_result(execution_time, "成功" in str(result) or "降级" in str(result))
                    
                except Exception:
                    execution_time = time.perf_counter() - start_time
                    user_results.add_result(execution_time, False)
            
            return user_results
        
        # 创建并发任务
        tasks = [simulate_user_operations(i) for i in range(concurrent_users)]
        
        # 等待所有任务完成
        start_time = time.perf_counter()
        user_results = await asyncio.gather(*tasks)
        total_time = time.perf_counter() - start_time
        
        # 汇总结果
        total_result = BenchmarkResult("ConcurrentLoad_Total")
        for user_result in user_results:
            for exec_time in user_result.execution_times:
                total_result.add_result(exec_time, True)
            total_result.success_count += user_result.success_count
            total_result.failure_count += user_result.failure_count
        
        total_result.total_operations = sum(ur.total_operations for ur in user_results)
        
        # 添加总体性能指标
        stats = total_result.get_stats()
        stats['total_test_time_seconds'] = total_time
        stats['overall_throughput_ops_per_second'] = total_result.total_operations / total_time
        stats['concurrent_users'] = concurrent_users
        stats['operations_per_user'] = operations_per_user
        
        self.results.append(total_result)
        
        print(f"并发负载测试完成:")
        print(f"  总耗时: {total_time:.2f}s")
        print(f"  总操作数: {total_result.total_operations}")
        print(f"  整体吞吐量: {stats['overall_throughput_ops_per_second']:.2f} ops/sec")
        print(f"  成功率: {stats['success_rate']:.2f}%")
    
    def print_results(self):
        """打印基准测试结果"""
        print("\n" + "="*80)
        print("弹性系统性能基准测试结果")
        print("="*80)
        
        for result in self.results:
            stats = result.get_stats()
            print(f"\n测试: {stats['name']}")
            print(f"  总操作数: {stats['total_operations']}")
            print(f"  成功率: {stats['success_rate']:.2f}%")
            print(f"  平均耗时: {stats['avg_time_ms']:.3f}ms")
            print(f"  中位数耗时: {stats['median_time_ms']:.3f}ms")
            print(f"  P95 耗时: {stats['p95_time_ms']:.3f}ms")
            print(f"  P99 耗时: {stats['p99_time_ms']:.3f}ms")
            print(f"  吞吐量: {stats['operations_per_second']:.2f} ops/sec")
            
            # 特殊处理并发测试结果
            if 'overall_throughput_ops_per_second' in stats:
                print(f"  整体吞吐量: {stats['overall_throughput_ops_per_second']:.2f} ops/sec")
                print(f"  并发用户数: {stats['concurrent_users']}")
                print(f"  每用户操作数: {stats['operations_per_user']}")
    
    async def run_all_benchmarks(self):
        """运行所有基准测试"""
        print("开始弹性系统性能基准测试...")
        start_time = time.perf_counter()
        
        await self.benchmark_error_handler_performance()
        await self.benchmark_circuit_breaker_performance()
        await self.benchmark_degradation_performance()
        await self.benchmark_recovery_strategy_performance()
        await self.benchmark_resilience_manager_performance()
        await self.benchmark_concurrent_load()
        
        total_time = time.perf_counter() - start_time
        
        print(f"\n所有基准测试完成，总耗时: {total_time:.2f}秒")
        self.print_results()


async def main():
    """主函数"""
    benchmark = ResilienceBenchmark()
    await benchmark.run_all_benchmarks()


if __name__ == "__main__":
    asyncio.run(main())