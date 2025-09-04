#!/usr/bin/env python3
"""
ClickHouse连接池性能测试脚本

用于测试连接池的并发性能和稳定性。
Epic 2 Story 2.2 压力测试实现。
"""

import asyncio
import time
import random
from typing import List
from concurrent.futures import ThreadPoolExecutor

# 模拟配置和连接池类
class MockClickHouseConfig:
    def __init__(self):
        self.connection_config = {
            'host': 'localhost',
            'port': 9000,
            'database': 'test',
            'username': 'default',
            'password': '',
            'secure': False,
            'compression': True,
            'connect_timeout': 10,
            'send_receive_timeout': 300
        }

class MockClickHousePool:
    def __init__(self, min_size=2, max_size=10):
        self.min_size = min_size
        self.max_size = max_size
        self.active_connections = 0
        self.total_queries = 0
        self.total_errors = 0
        
    async def initialize(self):
        """初始化连接池"""
        print(f"初始化连接池: min={self.min_size}, max={self.max_size}")
        await asyncio.sleep(0.1)  # 模拟初始化延迟
        
    async def execute_query(self, query: str, parameters=None, timeout=30.0):
        """执行查询"""
        self.active_connections += 1
        self.total_queries += 1
        
        try:
            # 模拟查询延迟
            query_delay = random.uniform(0.01, 0.1)
            await asyncio.sleep(query_delay)
            
            # 模拟错误概率
            if random.random() < 0.05:  # 5%错误率
                self.total_errors += 1
                raise Exception("模拟查询错误")
            
            return f"Query result for: {query[:50]}..."
            
        finally:
            self.active_connections = max(0, self.active_connections - 1)
    
    async def close(self):
        """关闭连接池"""
        print("关闭连接池...")
        await asyncio.sleep(0.1)
    
    def get_stats(self):
        """获取统计信息"""
        return {
            'active_connections': self.active_connections,
            'total_queries': self.total_queries,
            'total_errors': self.total_errors,
            'error_rate': self.total_errors / max(1, self.total_queries)
        }


async def single_query_test(pool, query_id):
    """单个查询测试"""
    try:
        query = f"SELECT {query_id}, now() as timestamp"
        result = await pool.execute_query(query)
        return True, None
    except Exception as e:
        return False, str(e)


async def concurrent_query_test(pool, num_queries=100, concurrency=10):
    """并发查询测试"""
    print(f"\n开始并发查询测试: {num_queries} 个查询, 并发度 {concurrency}")
    
    start_time = time.time()
    
    # 创建查询任务
    semaphore = asyncio.Semaphore(concurrency)
    
    async def limited_query(query_id):
        async with semaphore:
            return await single_query_test(pool, query_id)
    
    # 执行所有查询
    tasks = [limited_query(i) for i in range(num_queries)]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    end_time = time.time()
    duration = end_time - start_time
    
    # 分析结果
    successful = sum(1 for r in results if isinstance(r, tuple) and r[0])
    failed = sum(1 for r in results if isinstance(r, tuple) and not r[0])
    exceptions = sum(1 for r in results if not isinstance(r, tuple))
    
    print(f"测试完成:")
    print(f"  总查询数: {num_queries}")
    print(f"  成功查询: {successful}")
    print(f"  失败查询: {failed}")
    print(f"  异常数量: {exceptions}")
    print(f"  执行时间: {duration:.2f}s")
    print(f"  QPS: {num_queries/duration:.1f}")
    
    # 连接池统计
    stats = pool.get_stats()
    print(f"  连接池统计: {stats}")
    
    return {
        'total_queries': num_queries,
        'successful': successful,
        'failed': failed,
        'exceptions': exceptions,
        'duration': duration,
        'qps': num_queries/duration,
        'pool_stats': stats
    }


async def stress_test(pool, duration_seconds=30):
    """压力测试"""
    print(f"\n开始压力测试: 持续 {duration_seconds} 秒")
    
    start_time = time.time()
    end_time = start_time + duration_seconds
    query_count = 0
    
    async def query_worker():
        nonlocal query_count
        while time.time() < end_time:
            try:
                await pool.execute_query(f"SELECT {query_count}, now()")
                query_count += 1
                await asyncio.sleep(0.01)  # 短暂休息
            except Exception as e:
                pass
    
    # 启动多个工作协程
    workers = [query_worker() for _ in range(5)]
    await asyncio.gather(*workers, return_exceptions=True)
    
    actual_duration = time.time() - start_time
    
    print(f"压力测试完成:")
    print(f"  执行时间: {actual_duration:.2f}s")
    print(f"  总查询数: {query_count}")
    print(f"  平均QPS: {query_count/actual_duration:.1f}")
    
    stats = pool.get_stats()
    print(f"  连接池统计: {stats}")
    
    return {
        'duration': actual_duration,
        'total_queries': query_count,
        'avg_qps': query_count/actual_duration,
        'pool_stats': stats
    }


async def connection_pool_lifecycle_test():
    """连接池生命周期测试"""
    print("\n=== ClickHouse连接池生命周期测试 ===")
    
    # 1. 创建连接池
    pool = MockClickHousePool(min_size=2, max_size=8)
    await pool.initialize()
    
    # 2. 基本查询测试
    print("\n1. 基本查询测试")
    success, error = await single_query_test(pool, 1)
    print(f"单个查询测试: {'成功' if success else f'失败 - {error}'}")
    
    # 3. 并发查询测试
    print("\n2. 并发查询测试")
    await concurrent_query_test(pool, num_queries=50, concurrency=5)
    
    # 4. 高并发测试
    print("\n3. 高并发查询测试")
    await concurrent_query_test(pool, num_queries=200, concurrency=20)
    
    # 5. 压力测试
    print("\n4. 压力测试")
    await stress_test(pool, duration_seconds=10)
    
    # 6. 清理
    await pool.close()
    print("\n连接池测试完成!")


async def main():
    """主函数"""
    print("ClickHouse连接池性能测试")
    print("=" * 50)
    
    try:
        await connection_pool_lifecycle_test()
        print("\n✅ 所有测试完成!")
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())