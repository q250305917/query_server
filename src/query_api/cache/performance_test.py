#!/usr/bin/env python3
"""
缓存性能提升验证测试。

对比使用缓存和不使用缓存的性能差异，验证缓存系统的效果。
"""

import asyncio
import logging
import time
import statistics
import random
import sys
from pathlib import Path
from typing import List, Dict, Any, Callable

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from query_api.cache.config import CacheConfig
from query_api.cache.manager import CacheManager
from query_api.cache.fingerprint import QueryContext
from query_api.cache.management import CacheManagementService


# 模拟查询执行器
class MockQueryExecutor:
    """模拟的查询执行器，用于性能测试。"""
    
    def __init__(self, base_delay: float = 0.1, variance: float = 0.05):
        """
        初始化模拟查询执行器。
        
        Args:
            base_delay: 基础执行延迟（秒）
            variance: 延迟变化范围
        """
        self.base_delay = base_delay
        self.variance = variance
        self.execution_count = 0
        self.total_time = 0.0
        
    async def execute_query(self, query: str) -> Dict[str, Any]:
        """
        模拟查询执行。
        
        Args:
            query: 查询SQL
            
        Returns:
            模拟查询结果
        """
        # 模拟不同查询的不同执行时间
        complexity_factor = 1.0
        
        # 根据查询内容调整复杂度
        if "JOIN" in query.upper():
            complexity_factor = 2.0
        elif "GROUP BY" in query.upper():
            complexity_factor = 1.5
        elif "ORDER BY" in query.upper():
            complexity_factor = 1.3
        
        # 计算执行时间（包含随机变化）
        execution_time = (
            self.base_delay * complexity_factor + 
            random.uniform(-self.variance, self.variance)
        )
        execution_time = max(0.001, execution_time)  # 最小1ms
        
        # 模拟执行延迟
        await asyncio.sleep(execution_time)
        
        # 更新统计
        self.execution_count += 1
        self.total_time += execution_time
        
        # 返回模拟结果
        result = {
            "query_id": f"mock_{self.execution_count}",
            "status": "success",
            "rows": [
                {"id": i, "data": f"row_{i}", "value": random.randint(1, 1000)}
                for i in range(random.randint(1, 50))
            ],
            "metadata": {
                "execution_time": execution_time,
                "complexity_factor": complexity_factor
            }
        }
        
        result["row_count"] = len(result["rows"])
        return result


# 缓存查询执行器
class CachedMockExecutor:
    """带缓存的模拟查询执行器。"""
    
    def __init__(self, executor: MockQueryExecutor, cache_manager: CacheManager):
        self.executor = executor
        self.cache_manager = cache_manager
        self.cache_hits = 0
        self.cache_misses = 0
    
    async def execute_query(self, query: str) -> Dict[str, Any]:
        """
        带缓存的查询执行。
        
        Args:
            query: 查询SQL
            
        Returns:
            查询结果
        """
        # 创建查询上下文
        context = QueryContext(
            query_text=query,
            database_type="postgres",
            query_mode="execute"
        )
        
        start_time = time.time()
        
        # 尝试从缓存获取
        cached_result, cache_status = await self.cache_manager.get_query_result(context)
        
        if cached_result is not None:
            # 缓存命中
            self.cache_hits += 1
            cache_time = time.time() - start_time
            
            if isinstance(cached_result, dict):
                cached_result["metadata"] = cached_result.get("metadata", {})
                cached_result["metadata"]["cache_hit"] = True
                cached_result["metadata"]["cache_time"] = cache_time
                return cached_result
        
        # 缓存未命中，执行实际查询
        self.cache_misses += 1
        result = await self.executor.execute_query(query)
        
        # 缓存结果
        if result["status"] == "success":
            await self.cache_manager.set_query_result(context, result)
        
        result["metadata"]["cache_hit"] = False
        return result


class PerformanceTestSuite:
    """性能测试套件。"""
    
    def __init__(self):
        self.test_queries = [
            # 简单查询
            "SELECT * FROM users WHERE id = 1",
            "SELECT * FROM products WHERE active = true",
            "SELECT count(*) FROM orders",
            "SELECT name, email FROM users WHERE created_at > '2024-01-01'",
            
            # 复杂查询  
            "SELECT u.name, COUNT(o.id) as order_count FROM users u LEFT JOIN orders o ON u.id = o.user_id GROUP BY u.id, u.name",
            "SELECT p.name, p.price, c.name as category FROM products p JOIN categories c ON p.category_id = c.id ORDER BY p.price DESC",
            "SELECT DATE(created_at) as date, COUNT(*) as count FROM orders WHERE status = 'completed' GROUP BY DATE(created_at) ORDER BY date",
            "SELECT u.*, p.bio FROM users u LEFT JOIN profiles p ON u.id = p.user_id WHERE u.active = true ORDER BY u.created_at DESC",
            
            # 重复查询（用于测试缓存命中）
            "SELECT * FROM users WHERE id = 1",  # 重复
            "SELECT count(*) FROM orders",        # 重复
            "SELECT * FROM products WHERE active = true",  # 重复
        ]
    
    async def run_without_cache(self, iterations: int = 100) -> Dict[str, Any]:
        """
        运行无缓存性能测试。
        
        Args:
            iterations: 测试迭代次数
            
        Returns:
            测试结果统计
        """
        print(f"开始无缓存性能测试（{iterations}次迭代）...")
        
        executor = MockQueryExecutor(base_delay=0.05, variance=0.02)
        
        execution_times = []
        query_counts = {query: 0 for query in self.test_queries}
        
        start_time = time.time()
        
        for i in range(iterations):
            # 随机选择查询
            query = random.choice(self.test_queries)
            query_counts[query] += 1
            
            # 执行查询并记录时间
            query_start = time.time()
            result = await executor.execute_query(query)
            execution_time = time.time() - query_start
            execution_times.append(execution_time)
            
            # 定期显示进度
            if (i + 1) % 20 == 0:
                print(f"  进度: {i + 1}/{iterations}")
        
        total_time = time.time() - start_time
        
        return {
            "type": "without_cache",
            "iterations": iterations,
            "total_time": total_time,
            "execution_times": execution_times,
            "query_counts": query_counts,
            "executor_stats": {
                "execution_count": executor.execution_count,
                "total_executor_time": executor.total_time,
                "average_executor_time": executor.total_time / executor.execution_count
            }
        }
    
    async def run_with_cache(self, iterations: int = 100) -> Dict[str, Any]:
        """
        运行带缓存性能测试。
        
        Args:
            iterations: 测试迭代次数
            
        Returns:
            测试结果统计
        """
        print(f"开始带缓存性能测试（{iterations}次迭代）...")
        
        # 初始化缓存系统
        cache_config = CacheConfig.create_development_config()
        cache_manager = CacheManager(cache_config)
        
        executor = MockQueryExecutor(base_delay=0.05, variance=0.02)
        cached_executor = CachedMockExecutor(executor, cache_manager)
        
        try:
            execution_times = []
            query_counts = {query: 0 for query in self.test_queries}
            
            start_time = time.time()
            
            for i in range(iterations):
                # 随机选择查询
                query = random.choice(self.test_queries)
                query_counts[query] += 1
                
                # 执行查询并记录时间
                query_start = time.time()
                result = await cached_executor.execute_query(query)
                execution_time = time.time() - query_start
                execution_times.append(execution_time)
                
                # 定期显示进度
                if (i + 1) % 20 == 0:
                    cache_stats = await cache_manager.get_cache_stats()
                    backend_stats = cache_stats.get('stats', {})
                    print(f"  进度: {i + 1}/{iterations}, "
                          f"缓存命中率: {backend_stats.get('hit_rate', 0):.2%}")
            
            total_time = time.time() - start_time
            
            # 获取最终缓存统计
            final_cache_stats = await cache_manager.get_cache_stats()
            
            return {
                "type": "with_cache",
                "iterations": iterations,
                "total_time": total_time,
                "execution_times": execution_times,
                "query_counts": query_counts,
                "cache_stats": {
                    "hits": cached_executor.cache_hits,
                    "misses": cached_executor.cache_misses,
                    "hit_rate": cached_executor.cache_hits / (cached_executor.cache_hits + cached_executor.cache_misses),
                    "backend_stats": final_cache_stats.get('stats', {})
                },
                "executor_stats": {
                    "execution_count": executor.execution_count,
                    "total_executor_time": executor.total_time,
                    "average_executor_time": executor.total_time / executor.execution_count if executor.execution_count > 0 else 0
                }
            }
            
        finally:
            await cache_manager.shutdown()
    
    def analyze_results(self, without_cache: Dict[str, Any], with_cache: Dict[str, Any]) -> Dict[str, Any]:
        """
        分析性能测试结果。
        
        Args:
            without_cache: 无缓存测试结果
            with_cache: 带缓存测试结果
            
        Returns:
            分析结果
        """
        print("\n" + "=" * 60)
        print("性能测试结果分析")
        print("=" * 60)
        
        # 基础统计
        without_times = without_cache["execution_times"]
        with_times = with_cache["execution_times"]
        
        without_stats = {
            "total_time": without_cache["total_time"],
            "avg_time": statistics.mean(without_times),
            "median_time": statistics.median(without_times),
            "min_time": min(without_times),
            "max_time": max(without_times),
            "std_dev": statistics.stdev(without_times) if len(without_times) > 1 else 0
        }
        
        with_stats = {
            "total_time": with_cache["total_time"],
            "avg_time": statistics.mean(with_times),
            "median_time": statistics.median(with_times),
            "min_time": min(with_times),
            "max_time": max(with_times),
            "std_dev": statistics.stdev(with_times) if len(with_times) > 1 else 0
        }
        
        # 计算性能提升
        total_time_improvement = ((without_stats["total_time"] - with_stats["total_time"]) / without_stats["total_time"]) * 100
        avg_time_improvement = ((without_stats["avg_time"] - with_stats["avg_time"]) / without_stats["avg_time"]) * 100
        
        # 缓存效率
        cache_stats = with_cache["cache_stats"]
        
        print(f"测试迭代次数: {without_cache['iterations']}")
        print(f"\n无缓存性能:")
        print(f"  总时间: {without_stats['total_time']:.3f}s")
        print(f"  平均响应时间: {without_stats['avg_time']:.3f}s")
        print(f"  中位数响应时间: {without_stats['median_time']:.3f}s")
        print(f"  最小响应时间: {without_stats['min_time']:.3f}s")
        print(f"  最大响应时间: {without_stats['max_time']:.3f}s")
        print(f"  标准差: {without_stats['std_dev']:.3f}s")
        
        print(f"\n带缓存性能:")
        print(f"  总时间: {with_stats['total_time']:.3f}s")
        print(f"  平均响应时间: {with_stats['avg_time']:.3f}s")
        print(f"  中位数响应时间: {with_stats['median_time']:.3f}s")
        print(f"  最小响应时间: {with_stats['min_time']:.3f}s")
        print(f"  最大响应时间: {with_stats['max_time']:.3f}s")
        print(f"  标准差: {with_stats['std_dev']:.3f}s")
        
        print(f"\n缓存效果:")
        print(f"  缓存命中次数: {cache_stats['hits']}")
        print(f"  缓存未命中次数: {cache_stats['misses']}")
        print(f"  缓存命中率: {cache_stats['hit_rate']:.2%}")
        
        backend_stats = cache_stats["backend_stats"]
        print(f"  后端统计命中率: {backend_stats.get('hit_rate', 0):.2%}")
        print(f"  缓存项数: {backend_stats.get('total_entries', 0)}")
        print(f"  缓存大小: {backend_stats.get('total_size_bytes', 0)} bytes")
        
        print(f"\n性能提升:")
        print(f"  总时间提升: {total_time_improvement:.1f}%")
        print(f"  平均响应时间提升: {avg_time_improvement:.1f}%")
        print(f"  吞吐量提升: {(1 / with_stats['avg_time']) / (1 / without_stats['avg_time']) - 1:.1f}%")
        
        # 执行器统计对比
        without_exec = without_cache["executor_stats"]
        with_exec = with_cache["executor_stats"]
        
        print(f"\n执行器统计:")
        print(f"  无缓存执行次数: {without_exec['execution_count']}")
        print(f"  带缓存执行次数: {with_exec['execution_count']}")
        print(f"  执行次数减少: {((without_exec['execution_count'] - with_exec['execution_count']) / without_exec['execution_count']) * 100:.1f}%")
        
        return {
            "without_cache_stats": without_stats,
            "with_cache_stats": with_stats,
            "cache_effectiveness": cache_stats,
            "improvements": {
                "total_time_percent": total_time_improvement,
                "avg_time_percent": avg_time_improvement,
                "throughput_percent": (1 / with_stats['avg_time']) / (1 / without_stats['avg_time']) - 1,
                "execution_reduction_percent": ((without_exec['execution_count'] - with_exec['execution_count']) / without_exec['execution_count']) * 100
            }
        }


async def run_performance_comparison(iterations: int = 200):
    """
    运行性能对比测试。
    
    Args:
        iterations: 测试迭代次数
    """
    print("缓存系统性能提升验证测试")
    print("=" * 60)
    
    test_suite = PerformanceTestSuite()
    
    # 运行无缓存测试
    without_cache_results = await test_suite.run_without_cache(iterations)
    
    print("\n" + "-" * 40)
    
    # 运行带缓存测试
    with_cache_results = await test_suite.run_with_cache(iterations)
    
    # 分析结果
    analysis = test_suite.analyze_results(without_cache_results, with_cache_results)
    
    return analysis


async def run_cache_warmup_test():
    """测试缓存预热的性能影响。"""
    print("\n" + "=" * 60)
    print("缓存预热性能测试")
    print("=" * 60)
    
    # 初始化缓存系统
    cache_config = CacheConfig.create_development_config()
    cache_manager = CacheManager(cache_config)
    management_service = CacheManagementService(cache_manager)
    
    try:
        executor = MockQueryExecutor(base_delay=0.05, variance=0.02)
        cached_executor = CachedMockExecutor(executor, cache_manager)
        
        # 预热查询
        warmup_queries = [
            "SELECT * FROM users WHERE id = 1",
            "SELECT * FROM products WHERE active = true",
            "SELECT count(*) FROM orders",
        ]
        
        print("1. 执行预热...")
        
        # 手动预热（模拟预热过程）
        for query in warmup_queries:
            result = await cached_executor.execute_query(query)
            print(f"   预热查询: {query[:50]}... - "
                  f"耗时: {result['metadata'].get('execution_time', 0):.3f}s")
        
        print("\n2. 测试预热后性能...")
        
        # 测试预热后的性能
        warmup_times = []
        
        for i in range(20):  # 测试20次
            query = random.choice(warmup_queries)
            start_time = time.time()
            result = await cached_executor.execute_query(query)
            execution_time = time.time() - start_time
            warmup_times.append(execution_time)
            
            is_cached = result['metadata'].get('cache_hit', False)
            print(f"   查询 {i+1}: {'缓存命中' if is_cached else '缓存未命中'} - "
                  f"耗时: {execution_time:.3f}s")
        
        print(f"\n预热后性能统计:")
        print(f"  平均响应时间: {statistics.mean(warmup_times):.3f}s")
        print(f"  最小响应时间: {min(warmup_times):.3f}s")
        print(f"  最大响应时间: {max(warmup_times):.3f}s")
        print(f"  缓存命中率: {cached_executor.cache_hits / (cached_executor.cache_hits + cached_executor.cache_misses):.2%}")
        
        # 获取缓存统计
        final_stats = await cache_manager.get_cache_stats()
        backend_stats = final_stats.get('stats', {})
        
        print(f"\n缓存系统状态:")
        print(f"  缓存项数: {backend_stats.get('total_entries', 0)}")
        print(f"  总请求数: {backend_stats.get('total_requests', 0)}")
        print(f"  命中率: {backend_stats.get('hit_rate', 0):.2%}")
        
    finally:
        await management_service.shutdown()
        await cache_manager.shutdown()


async def run_stress_test(duration_seconds: int = 30):
    """
    运行缓存系统压力测试。
    
    Args:
        duration_seconds: 测试持续时间（秒）
    """
    print(f"\n{'='*60}")
    print(f"缓存系统压力测试（{duration_seconds}秒）")
    print(f"{'='*60}")
    
    # 初始化缓存系统
    cache_config = CacheConfig.create_development_config()
    cache_manager = CacheManager(cache_config)
    
    try:
        executor = MockQueryExecutor(base_delay=0.01, variance=0.005)  # 更快的执行时间
        cached_executor = CachedMockExecutor(executor, cache_manager)
        
        # 大量查询模板
        query_templates = [
            "SELECT * FROM users WHERE id = {}",
            "SELECT * FROM products WHERE category_id = {}",
            "SELECT count(*) FROM orders WHERE user_id = {}",
            "SELECT * FROM logs WHERE level = '{}' AND date > '{}'",
        ]
        
        print("开始压力测试...")
        
        start_time = time.time()
        request_count = 0
        response_times = []
        
        while time.time() - start_time < duration_seconds:
            # 生成随机查询
            template = random.choice(query_templates)
            if "{}" in template:
                if "level" in template:
                    query = template.format(
                        random.choice(["ERROR", "WARN", "INFO"]),
                        "2024-01-01"
                    )
                else:
                    query = template.format(random.randint(1, 100))
            else:
                query = template
            
            # 执行查询
            query_start = time.time()
            result = await cached_executor.execute_query(query)
            response_time = time.time() - query_start
            
            response_times.append(response_time)
            request_count += 1
            
            # 每100次请求显示一次进度
            if request_count % 100 == 0:
                elapsed = time.time() - start_time
                qps = request_count / elapsed
                print(f"  {elapsed:.1f}s: {request_count} 请求, QPS: {qps:.1f}")
        
        total_time = time.time() - start_time
        
        print(f"\n压力测试结果:")
        print(f"  总时间: {total_time:.1f}s")
        print(f"  总请求数: {request_count}")
        print(f"  平均QPS: {request_count / total_time:.1f}")
        print(f"  平均响应时间: {statistics.mean(response_times):.3f}s")
        print(f"  P95响应时间: {sorted(response_times)[int(len(response_times) * 0.95)]:.3f}s")
        print(f"  P99响应时间: {sorted(response_times)[int(len(response_times) * 0.99)]:.3f}s")
        
        # 缓存效率
        hit_rate = cached_executor.cache_hits / (cached_executor.cache_hits + cached_executor.cache_misses)
        print(f"  缓存命中率: {hit_rate:.2%}")
        print(f"  缓存命中次数: {cached_executor.cache_hits}")
        print(f"  缓存未命中次数: {cached_executor.cache_misses}")
        
        # 缓存系统状态
        final_stats = await cache_manager.get_cache_stats()
        backend_stats = final_stats.get('stats', {})
        
        print(f"\n缓存系统状态:")
        print(f"  缓存项数: {backend_stats.get('total_entries', 0)}")
        print(f"  缓存大小: {backend_stats.get('total_size_bytes', 0)} bytes")
        print(f"  系统命中率: {backend_stats.get('hit_rate', 0):.2%}")
        
    finally:
        await cache_manager.shutdown()


async def main():
    """主函数。"""
    # 设置日志级别（减少噪音）
    logging.basicConfig(level=logging.WARNING)
    
    try:
        # 1. 性能对比测试
        print("正在运行缓存性能对比测试...")
        comparison_results = await run_performance_comparison(150)
        
        # 2. 缓存预热测试
        await run_cache_warmup_test()
        
        # 3. 压力测试
        await run_stress_test(20)
        
        print(f"\n{'='*60}")
        print("所有性能测试完成！")
        print(f"{'='*60}")
        
        # 输出关键指标
        improvements = comparison_results["improvements"]
        print(f"\n关键性能指标:")
        print(f"  总时间提升: {improvements['total_time_percent']:.1f}%")
        print(f"  平均响应时间提升: {improvements['avg_time_percent']:.1f}%")
        print(f"  执行器调用减少: {improvements['execution_reduction_percent']:.1f}%")
        print(f"  吞吐量提升: {improvements['throughput_percent']:.1%}")
        
    except Exception as e:
        print(f"性能测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())