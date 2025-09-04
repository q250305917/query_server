#!/usr/bin/env python3
"""
监控系统性能基准测试脚本。

测试监控组件在高负载下的性能表现，识别性能瓶颈。
"""

import asyncio
import time
import statistics
import concurrent.futures
import threading
from typing import List, Dict, Any, Callable
from dataclasses import dataclass
from contextlib import contextmanager
import sys
import os

# 添加src路径
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))

from query_api.monitoring.metrics import MetricsRegistry, get_metrics_registry
from query_api.monitoring.collector import (
    ConnectionPoolCollector,
    QueryPerformanceCollector,
    APIMetricsCollector,
    get_connection_pool_collector,
    get_query_performance_collector,
    get_api_metrics_collector
)


@dataclass 
class BenchmarkResult:
    """基准测试结果。"""
    test_name: str
    operations: int
    duration: float
    ops_per_second: float
    avg_latency: float
    p95_latency: float
    p99_latency: float
    memory_usage_mb: float
    errors: int
    success_rate: float


class PerformanceBenchmark:
    """监控系统性能基准测试器。"""
    
    def __init__(self):
        self.results: List[BenchmarkResult] = []
        self.verbose = True
    
    @contextmanager
    def measure_time(self):
        """时间测量上下文管理器。"""
        start = time.perf_counter()
        yield
        end = time.perf_counter()
        self.last_duration = end - start
    
    def get_memory_usage_mb(self) -> float:
        """获取当前内存使用量（MB）。"""
        try:
            import psutil
            process = psutil.Process()
            return process.memory_info().rss / 1024 / 1024
        except ImportError:
            # 如果没有psutil，返回0
            return 0.0
    
    def log(self, message: str):
        """记录日志。"""
        if self.verbose:
            print(f"[{time.strftime('%H:%M:%S')}] {message}")
    
    def run_http_request_benchmark(self, operations: int = 10000) -> BenchmarkResult:
        """HTTP请求指标记录基准测试。"""
        self.log(f"开始HTTP请求指标基准测试 ({operations} 操作)")
        
        registry = MetricsRegistry()
        latencies = []
        errors = 0
        
        memory_before = self.get_memory_usage_mb()
        
        with self.measure_time():
            for i in range(operations):
                start = time.perf_counter()
                try:
                    registry.record_http_request(
                        method="GET" if i % 2 == 0 else "POST",
                        endpoint="api_query",
                        status_code=200 if i % 10 != 9 else 500,
                        duration=0.01 + (i % 100) / 10000  # 0.01-0.0199秒
                    )
                    end = time.perf_counter()
                    latencies.append((end - start) * 1000)  # 转换为毫秒
                except Exception:
                    errors += 1
        
        memory_after = self.get_memory_usage_mb()
        duration = self.last_duration
        
        result = BenchmarkResult(
            test_name="HTTP请求指标记录",
            operations=operations,
            duration=duration,
            ops_per_second=operations / duration,
            avg_latency=statistics.mean(latencies) if latencies else 0,
            p95_latency=statistics.quantiles(latencies, n=20)[18] if len(latencies) >= 20 else 0,
            p99_latency=statistics.quantiles(latencies, n=100)[98] if len(latencies) >= 100 else 0,
            memory_usage_mb=memory_after - memory_before,
            errors=errors,
            success_rate=(operations - errors) / operations * 100
        )
        
        self.results.append(result)
        self.log(f"完成HTTP请求指标基准测试: {result.ops_per_second:.0f} ops/s")
        return result
    
    def run_database_metrics_benchmark(self, operations: int = 5000) -> BenchmarkResult:
        """数据库指标记录基准测试。"""
        self.log(f"开始数据库指标基准测试 ({operations} 操作)")
        
        registry = MetricsRegistry()
        latencies = []
        errors = 0
        
        memory_before = self.get_memory_usage_mb()
        
        with self.measure_time():
            for i in range(operations):
                start = time.perf_counter()
                try:
                    # 更新连接池指标
                    registry.update_connection_pool_metrics(
                        pool_name=f"pool_{i % 3}",
                        database_type="mysql" if i % 2 == 0 else "clickhouse",
                        active_connections=i % 10,
                        idle_connections=(i + 5) % 8
                    )
                    
                    # 记录连接等待时间
                    registry.record_connection_wait_time(
                        pool_name=f"pool_{i % 3}",
                        database_type="mysql" if i % 2 == 0 else "clickhouse",
                        wait_time=0.001 + (i % 50) / 100000
                    )
                    
                    # 记录查询执行
                    registry.record_query_execution(
                        database_type="mysql" if i % 2 == 0 else "clickhouse",
                        query_type="SELECT" if i % 3 == 0 else ("INSERT" if i % 3 == 1 else "UPDATE"),
                        status="success" if i % 20 != 19 else "error",
                        duration=0.01 + (i % 100) / 1000,
                        result_rows=i % 1000 if i % 20 != 19 else None
                    )
                    
                    end = time.perf_counter()
                    latencies.append((end - start) * 1000)
                except Exception:
                    errors += 1
        
        memory_after = self.get_memory_usage_mb()
        duration = self.last_duration
        
        result = BenchmarkResult(
            test_name="数据库指标记录",
            operations=operations,
            duration=duration,
            ops_per_second=operations / duration,
            avg_latency=statistics.mean(latencies) if latencies else 0,
            p95_latency=statistics.quantiles(latencies, n=20)[18] if len(latencies) >= 20 else 0,
            p99_latency=statistics.quantiles(latencies, n=100)[98] if len(latencies) >= 100 else 0,
            memory_usage_mb=memory_after - memory_before,
            errors=errors,
            success_rate=(operations - errors) / operations * 100
        )
        
        self.results.append(result)
        self.log(f"完成数据库指标基准测试: {result.ops_per_second:.0f} ops/s")
        return result
    
    def run_concurrent_metrics_benchmark(self, operations: int = 5000, workers: int = 10) -> BenchmarkResult:
        """并发指标记录基准测试。"""
        self.log(f"开始并发指标基准测试 ({operations} 操作, {workers} 线程)")
        
        registry = get_metrics_registry()
        latencies = []
        errors = 0
        errors_lock = threading.Lock()
        latencies_lock = threading.Lock()
        
        def worker_task(worker_id: int, ops_per_worker: int):
            """工作线程任务。"""
            nonlocal errors
            worker_errors = 0
            worker_latencies = []
            
            for i in range(ops_per_worker):
                start = time.perf_counter()
                try:
                    # 混合不同类型的指标记录
                    if i % 3 == 0:
                        registry.record_http_request(
                            method="GET",
                            endpoint=f"worker_{worker_id}",
                            status_code=200,
                            duration=0.01
                        )
                    elif i % 3 == 1:
                        registry.record_query_execution(
                            database_type="mysql",
                            query_type="SELECT",
                            status="success",
                            duration=0.05,
                            result_rows=10
                        )
                    else:
                        registry.record_error(f"worker_error_{worker_id}", "test_component")
                    
                    end = time.perf_counter()
                    worker_latencies.append((end - start) * 1000)
                except Exception:
                    worker_errors += 1
            
            # 线程安全地更新全局统计
            with errors_lock:
                errors += worker_errors
            with latencies_lock:
                latencies.extend(worker_latencies)
        
        memory_before = self.get_memory_usage_mb()
        ops_per_worker = operations // workers
        
        with self.measure_time():
            # 使用线程池执行并发任务
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
                futures = [
                    executor.submit(worker_task, worker_id, ops_per_worker)
                    for worker_id in range(workers)
                ]
                concurrent.futures.wait(futures)
        
        memory_after = self.get_memory_usage_mb()
        duration = self.last_duration
        total_ops = ops_per_worker * workers
        
        result = BenchmarkResult(
            test_name=f"并发指标记录 ({workers} 线程)",
            operations=total_ops,
            duration=duration,
            ops_per_second=total_ops / duration,
            avg_latency=statistics.mean(latencies) if latencies else 0,
            p95_latency=statistics.quantiles(latencies, n=20)[18] if len(latencies) >= 20 else 0,
            p99_latency=statistics.quantiles(latencies, n=100)[98] if len(latencies) >= 100 else 0,
            memory_usage_mb=memory_after - memory_before,
            errors=errors,
            success_rate=(total_ops - errors) / total_ops * 100
        )
        
        self.results.append(result)
        self.log(f"完成并发指标基准测试: {result.ops_per_second:.0f} ops/s")
        return result
    
    async def run_async_query_tracking_benchmark(self, operations: int = 1000) -> BenchmarkResult:
        """异步查询跟踪基准测试。"""
        self.log(f"开始异步查询跟踪基准测试 ({operations} 操作)")
        
        collector = get_query_performance_collector()
        latencies = []
        errors = 0
        
        async def simulate_query(query_id: int):
            """模拟异步查询执行。"""
            try:
                start = time.perf_counter()
                
                with collector.track_query_execution(
                    database_type="mysql",
                    query_type="SELECT",
                    query_id=f"query_{query_id}"
                ) as context:
                    # 模拟查询执行时间
                    await asyncio.sleep(0.001 + (query_id % 10) / 10000)
                    context.result_rows = query_id % 100
                
                end = time.perf_counter()
                return (end - start) * 1000
            except Exception:
                return None
        
        memory_before = self.get_memory_usage_mb()
        
        with self.measure_time():
            # 创建并发查询任务
            tasks = [simulate_query(i) for i in range(operations)]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # 处理结果
            for result in results:
                if isinstance(result, Exception):
                    errors += 1
                elif result is None:
                    errors += 1
                else:
                    latencies.append(result)
        
        memory_after = self.get_memory_usage_mb()
        duration = self.last_duration
        
        result = BenchmarkResult(
            test_name="异步查询跟踪",
            operations=operations,
            duration=duration,
            ops_per_second=operations / duration,
            avg_latency=statistics.mean(latencies) if latencies else 0,
            p95_latency=statistics.quantiles(latencies, n=20)[18] if len(latencies) >= 20 else 0,
            p99_latency=statistics.quantiles(latencies, n=100)[98] if len(latencies) >= 100 else 0,
            memory_usage_mb=memory_after - memory_before,
            errors=errors,
            success_rate=(operations - errors) / operations * 100
        )
        
        self.results.append(result)
        self.log(f"完成异步查询跟踪基准测试: {result.ops_per_second:.0f} ops/s")
        return result
    
    def run_metrics_output_benchmark(self, num_metrics: int = 1000, iterations: int = 100) -> BenchmarkResult:
        """指标输出生成基准测试。"""
        self.log(f"开始指标输出基准测试 (生成{num_metrics}个指标, {iterations}次输出)")
        
        # 先生成大量指标
        registry = MetricsRegistry()
        
        # 生成多样化的指标数据
        for i in range(num_metrics):
            registry.record_http_request(
                method="GET" if i % 2 == 0 else "POST",
                endpoint=f"endpoint_{i % 10}",
                status_code=200 if i % 20 != 19 else 500,
                duration=0.01 + (i % 100) / 10000
            )
            
            if i % 10 == 0:
                registry.update_connection_pool_metrics(
                    pool_name=f"pool_{i % 5}",
                    database_type="mysql" if i % 2 == 0 else "clickhouse",
                    active_connections=i % 20,
                    idle_connections=(i + 5) % 15
                )
            
            if i % 5 == 0:
                registry.record_query_execution(
                    database_type="mysql" if i % 2 == 0 else "clickhouse",
                    query_type=["SELECT", "INSERT", "UPDATE"][i % 3],
                    status="success" if i % 20 != 19 else "error",
                    duration=0.01 + (i % 1000) / 100000,
                    result_rows=i % 500
                )
        
        # 测试指标输出性能
        latencies = []
        errors = 0
        output_sizes = []
        
        memory_before = self.get_memory_usage_mb()
        
        with self.measure_time():
            for i in range(iterations):
                start = time.perf_counter()
                try:
                    output = registry.generate_metrics_output()
                    output_sizes.append(len(output))
                    end = time.perf_counter()
                    latencies.append((end - start) * 1000)
                except Exception:
                    errors += 1
        
        memory_after = self.get_memory_usage_mb()
        duration = self.last_duration
        
        avg_output_size_kb = statistics.mean(output_sizes) / 1024 if output_sizes else 0
        
        result = BenchmarkResult(
            test_name=f"指标输出生成 ({num_metrics} 指标)",
            operations=iterations,
            duration=duration,
            ops_per_second=iterations / duration,
            avg_latency=statistics.mean(latencies) if latencies else 0,
            p95_latency=statistics.quantiles(latencies, n=20)[18] if len(latencies) >= 20 else 0,
            p99_latency=statistics.quantiles(latencies, n=100)[98] if len(latencies) >= 100 else 0,
            memory_usage_mb=memory_after - memory_before,
            errors=errors,
            success_rate=(iterations - errors) / iterations * 100
        )
        
        self.results.append(result)
        self.log(f"完成指标输出基准测试: {result.ops_per_second:.0f} ops/s, 平均输出大小: {avg_output_size_kb:.1f} KB")
        return result
    
    def run_memory_stress_test(self, operations: int = 50000) -> BenchmarkResult:
        """内存压力测试。"""
        self.log(f"开始内存压力测试 ({operations} 操作)")
        
        registry = MetricsRegistry()
        latencies = []
        errors = 0
        
        # 记录开始时的内存
        memory_before = self.get_memory_usage_mb()
        memory_samples = [memory_before]
        
        with self.measure_time():
            for i in range(operations):
                start = time.perf_counter()
                try:
                    # 创建大量不同标签的指标
                    registry.record_http_request(
                        method=f"METHOD_{i % 20}",
                        endpoint=f"endpoint_{i % 100}",
                        status_code=200 + (i % 10),
                        duration=0.01 + (i % 1000) / 100000
                    )
                    
                    registry.record_query_execution(
                        database_type=f"db_{i % 5}",
                        query_type=f"query_type_{i % 10}",
                        status="success" if i % 50 != 49 else "error",
                        duration=0.01 + (i % 10000) / 1000000,
                        result_rows=i % 10000
                    )
                    
                    end = time.perf_counter()
                    latencies.append((end - start) * 1000)
                    
                    # 每1000次操作记录一次内存使用
                    if i % 1000 == 0:
                        memory_samples.append(self.get_memory_usage_mb())
                        
                except Exception:
                    errors += 1
        
        memory_after = self.get_memory_usage_mb()
        duration = self.last_duration
        
        # 计算内存增长
        memory_growth = memory_after - memory_before
        peak_memory = max(memory_samples) if memory_samples else memory_after
        
        result = BenchmarkResult(
            test_name="内存压力测试",
            operations=operations,
            duration=duration,
            ops_per_second=operations / duration,
            avg_latency=statistics.mean(latencies) if latencies else 0,
            p95_latency=statistics.quantiles(latencies, n=20)[18] if len(latencies) >= 20 else 0,
            p99_latency=statistics.quantiles(latencies, n=100)[98] if len(latencies) >= 100 else 0,
            memory_usage_mb=memory_growth,
            errors=errors,
            success_rate=(operations - errors) / operations * 100
        )
        
        self.results.append(result)
        self.log(f"完成内存压力测试: {result.ops_per_second:.0f} ops/s, 内存增长: {memory_growth:.1f} MB, 峰值: {peak_memory:.1f} MB")
        return result
    
    async def run_all_benchmarks(self):
        """运行所有基准测试。"""
        self.log("🚀 开始运行监控系统性能基准测试...")
        
        # 基础性能测试
        self.run_http_request_benchmark(10000)
        self.run_database_metrics_benchmark(5000)
        
        # 并发性能测试
        self.run_concurrent_metrics_benchmark(5000, workers=5)
        self.run_concurrent_metrics_benchmark(5000, workers=10)
        
        # 异步性能测试
        await self.run_async_query_tracking_benchmark(1000)
        
        # 输出生成性能测试
        self.run_metrics_output_benchmark(1000, iterations=100)
        self.run_metrics_output_benchmark(5000, iterations=50)
        
        # 压力测试
        self.run_memory_stress_test(50000)
        
        self.log("✅ 所有基准测试完成")
    
    def generate_report(self):
        """生成性能报告。"""
        if not self.results:
            print("没有测试结果可报告")
            return
        
        print("\n" + "="*80)
        print("🏆 监控系统性能基准测试报告")
        print("="*80)
        
        # 按性能排序
        sorted_results = sorted(self.results, key=lambda x: x.ops_per_second, reverse=True)
        
        print(f"\n{'测试名称':<25} {'操作/秒':<12} {'平均延迟':<10} {'P95延迟':<10} {'成功率':<8} {'内存':<8}")
        print("-" * 80)
        
        for result in sorted_results:
            print(f"{result.test_name:<25} "
                  f"{result.ops_per_second:<12.0f} "
                  f"{result.avg_latency:<10.2f}ms "
                  f"{result.p95_latency:<10.2f}ms "
                  f"{result.success_rate:<8.1f}% "
                  f"{result.memory_usage_mb:<8.1f}MB")
        
        # 性能统计
        print(f"\n📊 性能统计:")
        print(f"  最高吞吐量: {max(r.ops_per_second for r in self.results):.0f} ops/s")
        print(f"  平均吞吐量: {statistics.mean([r.ops_per_second for r in self.results]):.0f} ops/s")
        print(f"  最低延迟: {min(r.avg_latency for r in self.results):.2f}ms")
        print(f"  最高成功率: {max(r.success_rate for r in self.results):.1f}%")
        print(f"  总内存使用: {sum(r.memory_usage_mb for r in self.results):.1f}MB")
        
        # 性能评估
        print(f"\n📈 性能评估:")
        
        # 评估HTTP请求性能
        http_results = [r for r in self.results if "HTTP" in r.test_name]
        if http_results:
            avg_http_ops = statistics.mean([r.ops_per_second for r in http_results])
            if avg_http_ops > 50000:
                print("  ✅ HTTP指标记录性能: 优秀 (>50k ops/s)")
            elif avg_http_ops > 20000:
                print("  ✅ HTTP指标记录性能: 良好 (>20k ops/s)")
            else:
                print("  ⚠️ HTTP指标记录性能: 需要优化 (<20k ops/s)")
        
        # 评估并发性能
        concurrent_results = [r for r in self.results if "并发" in r.test_name]
        if concurrent_results:
            max_concurrent_ops = max(r.ops_per_second for r in concurrent_results)
            if max_concurrent_ops > 30000:
                print("  ✅ 并发处理性能: 优秀 (>30k ops/s)")
            elif max_concurrent_ops > 15000:
                print("  ✅ 并发处理性能: 良好 (>15k ops/s)")
            else:
                print("  ⚠️ 并发处理性能: 需要优化 (<15k ops/s)")
        
        # 评估内存使用
        memory_results = [r for r in self.results if "内存" in r.test_name]
        if memory_results:
            memory_result = memory_results[0]
            ops_per_mb = memory_result.operations / max(memory_result.memory_usage_mb, 0.1)
            if ops_per_mb > 10000:
                print("  ✅ 内存效率: 优秀 (>10k ops/MB)")
            elif ops_per_mb > 5000:
                print("  ✅ 内存效率: 良好 (>5k ops/MB)")
            else:
                print("  ⚠️ 内存效率: 需要优化 (<5k ops/MB)")
        
        # 推荐配置
        print(f"\n🔧 推荐配置:")
        max_ops = max(r.ops_per_second for r in self.results)
        if max_ops > 50000:
            print("  - Prometheus采集间隔: 15s (高性能)")
            print("  - 指标保留期: 15天")
            print("  - 适合生产环境高负载使用")
        elif max_ops > 20000:
            print("  - Prometheus采集间隔: 10s (中等性能)")
            print("  - 指标保留期: 7天")
            print("  - 适合中等负载生产环境")
        else:
            print("  - Prometheus采集间隔: 30s (较低性能)")
            print("  - 指标保留期: 3天")
            print("  - 建议优化监控代码")


async def main():
    """主函数。"""
    benchmark = PerformanceBenchmark()
    
    try:
        await benchmark.run_all_benchmarks()
        benchmark.generate_report()
        return True
    except KeyboardInterrupt:
        print("\n⏹️ 基准测试被用户中断")
        return False
    except Exception as e:
        print(f"\n💥 基准测试过程中发生错误: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)