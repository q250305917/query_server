"""
性能基准测试套件

验证系统性能KPI：
- 响应时间 < 100ms (P95)
- QPS > 1000
- 并发连接 > 100
- 内存使用 < 500MB
"""

import asyncio
import time
import statistics
import pytest
import httpx
from typing import List, Dict, Any
from concurrent.futures import ThreadPoolExecutor
import psutil
import os


class TestPerformanceBenchmark:
    """性能基准测试"""
    
    @pytest.fixture(autouse=True)
    async def setup(self, test_app, test_client):
        """测试准备"""
        self.app = test_app
        self.client = test_client
        self.base_url = "http://testserver"
        
        # 生成测试API密钥
        response = await self.client.post(
            "/api/v1/auth/keys",
            json={
                "name": "perf-test-key",
                "scopes": ["read", "write"],
                "expires_in_days": 1
            }
        )
        assert response.status_code == 201
        self.api_key = response.json()["api_key"]
        self.headers = {"X-API-Key": self.api_key}
        
        # 获取进程信息用于监控
        self.process = psutil.Process(os.getpid())
    
    @pytest.mark.asyncio
    async def test_response_time_kpi(self):
        """测试响应时间KPI - P95 < 100ms"""
        
        response_times = []
        query = {
            "database": "clickhouse",
            "query": "SELECT 1 as result",
            "format": "json"
        }
        
        # 执行100次查询
        for _ in range(100):
            start_time = time.time()
            response = await self.client.post(
                "/api/v1/query",
                json=query,
                headers=self.headers
            )
            end_time = time.time()
            
            assert response.status_code == 200
            response_times.append((end_time - start_time) * 1000)  # 转换为毫秒
        
        # 计算统计信息
        p50 = statistics.median(response_times)
        p95 = statistics.quantiles(response_times, n=20)[18]  # 95th percentile
        p99 = statistics.quantiles(response_times, n=100)[98]  # 99th percentile
        avg = statistics.mean(response_times)
        
        print(f"\n响应时间统计:")
        print(f"  平均值: {avg:.2f}ms")
        print(f"  P50: {p50:.2f}ms")
        print(f"  P95: {p95:.2f}ms")
        print(f"  P99: {p99:.2f}ms")
        
        # 验证KPI - P95应该小于100ms
        assert p95 < 100, f"P95响应时间 {p95:.2f}ms 超过100ms的KPI目标"
    
    @pytest.mark.asyncio
    async def test_qps_benchmark(self):
        """测试QPS基准 - QPS > 1000"""
        
        query = {
            "database": "clickhouse",
            "query": "SELECT 1",
            "format": "json"
        }
        
        async def execute_query():
            """执行单个查询"""
            async with httpx.AsyncClient(app=self.app, base_url=self.base_url) as client:
                response = await client.post(
                    "/api/v1/query",
                    json=query,
                    headers=self.headers
                )
                return response.status_code == 200
        
        # 测试持续时间（秒）
        test_duration = 10
        start_time = time.time()
        success_count = 0
        error_count = 0
        
        # 并发执行查询
        while time.time() - start_time < test_duration:
            # 创建批量请求
            tasks = [execute_query() for _ in range(50)]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for result in results:
                if isinstance(result, bool) and result:
                    success_count += 1
                else:
                    error_count += 1
        
        # 计算QPS
        actual_duration = time.time() - start_time
        qps = success_count / actual_duration
        error_rate = error_count / (success_count + error_count) if (success_count + error_count) > 0 else 0
        
        print(f"\nQPS测试结果:")
        print(f"  测试时长: {actual_duration:.2f}秒")
        print(f"  成功请求: {success_count}")
        print(f"  失败请求: {error_count}")
        print(f"  QPS: {qps:.2f}")
        print(f"  错误率: {error_rate:.2%}")
        
        # 验证KPI - QPS应该大于1000
        assert qps > 1000, f"QPS {qps:.2f} 低于1000的KPI目标"
        assert error_rate < 0.01, f"错误率 {error_rate:.2%} 超过1%"
    
    @pytest.mark.asyncio
    async def test_concurrent_connections(self):
        """测试并发连接数 - 支持 > 100并发"""
        
        query = {
            "database": "clickhouse",
            "query": "SELECT sleep(0.5), connection_id()",  # 延迟以保持连接
            "format": "json"
        }
        
        async def long_running_query(client_id: int):
            """执行长时间运行的查询"""
            async with httpx.AsyncClient(app=self.app, base_url=self.base_url) as client:
                try:
                    response = await client.post(
                        "/api/v1/query",
                        json=query,
                        headers=self.headers,
                        timeout=10.0
                    )
                    return client_id, response.status_code == 200
                except Exception as e:
                    return client_id, False
        
        # 创建150个并发连接
        concurrent_count = 150
        tasks = [long_running_query(i) for i in range(concurrent_count)]
        
        start_time = time.time()
        results = await asyncio.gather(*tasks)
        end_time = time.time()
        
        # 统计成功的连接
        successful_connections = sum(1 for _, success in results if success)
        
        print(f"\n并发连接测试:")
        print(f"  尝试连接数: {concurrent_count}")
        print(f"  成功连接数: {successful_connections}")
        print(f"  成功率: {successful_connections/concurrent_count:.2%}")
        print(f"  总耗时: {end_time - start_time:.2f}秒")
        
        # 验证KPI - 应该支持至少100个并发连接
        assert successful_connections >= 100, f"只支持 {successful_connections} 个并发连接，低于100的KPI目标"
    
    @pytest.mark.asyncio
    async def test_memory_usage(self):
        """测试内存使用 - < 500MB"""
        
        # 初始内存使用
        initial_memory = self.process.memory_info().rss / 1024 / 1024  # MB
        
        # 执行大量查询以增加内存压力
        query = {
            "database": "clickhouse",
            "query": "SELECT number, toString(number) as str FROM numbers(10000)",
            "format": "json"
        }
        
        # 执行50个大查询
        for _ in range(50):
            response = await self.client.post(
                "/api/v1/query",
                json=query,
                headers=self.headers
            )
            assert response.status_code == 200
        
        # 最终内存使用
        final_memory = self.process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = final_memory - initial_memory
        
        print(f"\n内存使用测试:")
        print(f"  初始内存: {initial_memory:.2f}MB")
        print(f"  最终内存: {final_memory:.2f}MB")
        print(f"  内存增长: {memory_increase:.2f}MB")
        
        # 验证KPI - 总内存使用应该小于500MB
        assert final_memory < 500, f"内存使用 {final_memory:.2f}MB 超过500MB的KPI目标"
    
    @pytest.mark.asyncio
    async def test_cache_performance(self):
        """测试缓存性能提升"""
        
        query = {
            "database": "clickhouse",
            "query": "SELECT sum(number) FROM numbers(1000000)",
            "format": "json"
        }
        
        # 第一次查询（无缓存）
        start_time = time.time()
        response1 = await self.client.post(
            "/api/v1/query",
            json=query,
            headers=self.headers
        )
        first_query_time = time.time() - start_time
        assert response1.status_code == 200
        result1 = response1.json()
        
        # 第二次查询（有缓存）
        start_time = time.time()
        response2 = await self.client.post(
            "/api/v1/query",
            json=query,
            headers=self.headers
        )
        cached_query_time = time.time() - start_time
        assert response2.status_code == 200
        result2 = response2.json()
        
        # 验证结果一致
        assert result1 == result2
        
        # 计算性能提升
        performance_improvement = (first_query_time - cached_query_time) / first_query_time * 100
        
        print(f"\n缓存性能测试:")
        print(f"  首次查询: {first_query_time*1000:.2f}ms")
        print(f"  缓存查询: {cached_query_time*1000:.2f}ms")
        print(f"  性能提升: {performance_improvement:.1f}%")
        
        # 缓存查询应该至少快80%
        assert cached_query_time < first_query_time * 0.2, "缓存性能提升不足80%"
    
    @pytest.mark.asyncio
    async def test_complex_query_performance(self):
        """测试复杂查询性能"""
        
        # 复杂聚合查询
        complex_query = {
            "database": "clickhouse",
            "query": """
                SELECT 
                    toStartOfHour(now() - number * 3600) as hour,
                    count() as cnt,
                    avg(number) as avg_val,
                    max(number) as max_val,
                    min(number) as min_val
                FROM numbers(24)
                GROUP BY hour
                ORDER BY hour DESC
            """,
            "format": "json"
        }
        
        response_times = []
        
        # 执行20次复杂查询
        for _ in range(20):
            start_time = time.time()
            response = await self.client.post(
                "/api/v1/query",
                json=complex_query,
                headers=self.headers
            )
            end_time = time.time()
            
            assert response.status_code == 200
            response_times.append((end_time - start_time) * 1000)
        
        # 计算统计
        avg_time = statistics.mean(response_times)
        max_time = max(response_times)
        min_time = min(response_times)
        
        print(f"\n复杂查询性能:")
        print(f"  平均响应时间: {avg_time:.2f}ms")
        print(f"  最快响应时间: {min_time:.2f}ms")
        print(f"  最慢响应时间: {max_time:.2f}ms")
        
        # 复杂查询平均响应时间应该小于500ms
        assert avg_time < 500, f"复杂查询平均响应时间 {avg_time:.2f}ms 超过500ms"
    
    @pytest.mark.asyncio
    async def test_load_test_scenario(self):
        """负载测试场景 - 模拟真实负载"""
        
        # 不同类型的查询
        queries = [
            # 简单查询
            {"database": "clickhouse", "query": "SELECT 1", "format": "json"},
            # 聚合查询
            {"database": "clickhouse", "query": "SELECT count() FROM numbers(1000)", "format": "json"},
            # JOIN查询
            {"database": "clickhouse", "query": """
                SELECT a.number, b.number 
                FROM numbers(100) a 
                JOIN numbers(100) b ON a.number = b.number
                LIMIT 10
            """, "format": "json"},
        ]
        
        async def execute_random_query():
            """执行随机查询"""
            import random
            query = random.choice(queries)
            
            async with httpx.AsyncClient(app=self.app, base_url=self.base_url) as client:
                start_time = time.time()
                try:
                    response = await client.post(
                        "/api/v1/query",
                        json=query,
                        headers=self.headers,
                        timeout=5.0
                    )
                    latency = (time.time() - start_time) * 1000
                    return {
                        "success": response.status_code == 200,
                        "latency": latency,
                        "status_code": response.status_code
                    }
                except Exception as e:
                    return {
                        "success": False,
                        "latency": (time.time() - start_time) * 1000,
                        "error": str(e)
                    }
        
        # 运行负载测试30秒
        test_duration = 30
        start_time = time.time()
        results = []
        
        while time.time() - start_time < test_duration:
            # 每秒发送20-50个请求（模拟波动负载）
            import random
            batch_size = random.randint(20, 50)
            tasks = [execute_random_query() for _ in range(batch_size)]
            batch_results = await asyncio.gather(*tasks)
            results.extend(batch_results)
            
            # 短暂延迟
            await asyncio.sleep(0.5)
        
        # 分析结果
        total_requests = len(results)
        successful_requests = sum(1 for r in results if r["success"])
        failed_requests = total_requests - successful_requests
        latencies = [r["latency"] for r in results if r["success"]]
        
        if latencies:
            avg_latency = statistics.mean(latencies)
            p95_latency = statistics.quantiles(latencies, n=20)[18]
            p99_latency = statistics.quantiles(latencies, n=100)[98]
        else:
            avg_latency = p95_latency = p99_latency = 0
        
        actual_duration = time.time() - start_time
        throughput = successful_requests / actual_duration
        
        print(f"\n负载测试结果:")
        print(f"  测试时长: {actual_duration:.2f}秒")
        print(f"  总请求数: {total_requests}")
        print(f"  成功请求: {successful_requests}")
        print(f"  失败请求: {failed_requests}")
        print(f"  成功率: {successful_requests/total_requests:.2%}")
        print(f"  吞吐量: {throughput:.2f} req/s")
        print(f"  平均延迟: {avg_latency:.2f}ms")
        print(f"  P95延迟: {p95_latency:.2f}ms")
        print(f"  P99延迟: {p99_latency:.2f}ms")
        
        # 验证负载测试KPI
        assert successful_requests / total_requests > 0.99, "成功率低于99%"
        assert p95_latency < 200, f"P95延迟 {p95_latency:.2f}ms 超过200ms"
        assert throughput > 50, f"吞吐量 {throughput:.2f} req/s 低于50 req/s"