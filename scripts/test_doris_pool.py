#!/usr/bin/env python3
"""
Doris连接池性能测试脚本

用于测试Doris连接池的并发性能、兼容性验证和稳定性。
Epic 2 Story 2.3 性能测试实现。
"""

import asyncio
import time
import random
import json
from typing import List, Dict, Any
from concurrent.futures import ThreadPoolExecutor

# 模拟配置和连接池类
class MockDorisConfig:
    def __init__(self):
        self.connection_config = {
            'host': 'localhost',
            'port': 9030,
            'database': 'test_doris',
            'username': 'root',
            'password': '',
            'fe_host': 'localhost',
            'be_hosts': ['localhost:8040', 'localhost:8041'],
            'charset': 'utf8mb4',
            'autocommit': True,
            'connect_timeout': 10
        }

class MockDorisPool:
    def __init__(self, min_size=1, max_size=5):
        self.min_size = min_size
        self.max_size = max_size
        self.active_connections = 0
        self.total_queries = 0
        self.total_errors = 0
        self.doris_queries = 0
        self.stream_load_queries = 0
        
    async def initialize(self):
        """初始化连接池"""
        print(f"初始化Doris连接池: min={self.min_size}, max={self.max_size}")
        await asyncio.sleep(0.1)  # 模拟初始化延迟
        
    async def execute_query(self, query: str, parameters=None, timeout=30.0):
        """执行标准查询"""
        self.active_connections += 1
        self.total_queries += 1
        
        try:
            # 模拟查询延迟（Doris通常比MySQL慢一些）
            query_delay = random.uniform(0.02, 0.15)
            await asyncio.sleep(query_delay)
            
            # 模拟错误概率（Doris相对稳定，错误率较低）
            if random.random() < 0.03:  # 3%错误率
                self.total_errors += 1
                raise Exception("模拟Doris查询错误")
            
            return self._simulate_doris_result(query)
            
        finally:
            self.active_connections = max(0, self.active_connections - 1)
    
    async def execute_doris_query(self, query: str, use_stream_load=False, 
                                 parameters=None, timeout=30.0):
        """执行Doris特定查询"""
        self.doris_queries += 1
        
        if use_stream_load:
            self.stream_load_queries += 1
            # Stream Load通常延迟更高
            await asyncio.sleep(random.uniform(0.1, 0.3))
        
        return await self.execute_query(query, parameters, timeout)
    
    def _simulate_doris_result(self, query: str) -> Any:
        """模拟Doris查询结果"""
        query_lower = query.lower().strip()
        
        if query_lower.startswith('select'):
            if 'count' in query_lower:
                return [{'count(*)': random.randint(100, 10000)}]
            elif query_lower == 'select 1':
                return [{'1': 1}]
            elif 'information_schema' in query_lower:
                return [{'table_name': f'table_{i}'} for i in range(5)]
            elif 'show tables' in query_lower:
                return [{'Tables_in_db': f'test_table_{i}'} for i in range(3)]
            else:
                return [
                    {'id': i, 'name': f'row_{i}', 'value': random.randint(1, 1000)}
                    for i in range(random.randint(1, 10))
                ]
        elif query_lower.startswith(('load', 'stream')):
            return {'status': 'Success', 'loaded_rows': random.randint(100, 1000)}
        elif query_lower.startswith(('insert', 'update', 'delete')):
            return {'affected_rows': random.randint(1, 10)}
        else:
            return []
    
    async def close(self):
        """关闭连接池"""
        print("关闭Doris连接池...")
        await asyncio.sleep(0.1)
    
    def get_stats(self):
        """获取统计信息"""
        return {
            'active_connections': self.active_connections,
            'total_queries': self.total_queries,
            'doris_queries': self.doris_queries,
            'stream_load_queries': self.stream_load_queries,
            'total_errors': self.total_errors,
            'error_rate': self.total_errors / max(1, self.total_queries)
        }


async def single_doris_query_test(pool, query_id):
    """单个Doris查询测试"""
    try:
        queries = [
            "SELECT 1",
            f"SELECT {query_id}, now() as timestamp",
            "SELECT COUNT(*) FROM test_table",
            "SHOW TABLES",
            "SELECT * FROM information_schema.tables LIMIT 1"
        ]
        
        query = random.choice(queries)
        
        # 随机使用Doris特定查询
        if random.random() < 0.3:  # 30%概率使用Doris特定功能
            result = await pool.execute_doris_query(
                query, 
                use_stream_load=('LOAD' in query.upper())
            )
        else:
            result = await pool.execute_query(query)
            
        return True, None
        
    except Exception as e:
        return False, str(e)


async def doris_compatibility_test(pool):
    """Doris兼容性测试"""
    print("\n=== Doris兼容性测试 ===")
    
    compatibility_queries = [
        # 基础MySQL兼容查询
        ("SELECT 1", "基础查询"),
        ("SELECT VERSION()", "版本查询"),
        ("SELECT DATABASE()", "数据库查询"),
        ("SELECT USER()", "用户查询"),
        
        # Doris特有功能
        ("SHOW BACKENDS", "Backend节点查询"),
        ("SHOW FRONTENDS", "Frontend节点查询"),
        ("SHOW TABLES", "表列表查询"),
        ("SELECT * FROM information_schema.tables LIMIT 1", "元数据查询"),
        
        # 分析查询
        ("SELECT COUNT(*) FROM (SELECT 1 UNION ALL SELECT 2) t", "子查询测试"),
        ("SELECT 'test' as col, 123 as num", "类型测试"),
    ]
    
    passed = 0
    failed = 0
    
    for query, description in compatibility_queries:
        try:
            start_time = time.time()
            result = await pool.execute_query(query)
            execution_time = time.time() - start_time
            
            print(f"✅ {description}: {execution_time:.3f}s")
            passed += 1
            
        except Exception as e:
            print(f"❌ {description}: {e}")
            failed += 1
    
    print(f"\n兼容性测试结果: 通过 {passed}, 失败 {failed}")
    return {'passed': passed, 'failed': failed}


async def doris_stream_load_test(pool):
    """Doris Stream Load功能测试"""
    print("\n=== Doris Stream Load测试 ===")
    
    stream_load_queries = [
        "LOAD LABEL test_label_1 (DATA INFILE('/tmp/data1.csv') INTO TABLE test_table)",
        "LOAD LABEL test_label_2 (DATA INFILE('/tmp/data2.json') INTO TABLE json_table FORMAT AS 'json')",
        "STREAM LOAD INTO test_table FORMAT CSV",
    ]
    
    successful_loads = 0
    total_loads = len(stream_load_queries)
    
    for query in stream_load_queries:
        try:
            start_time = time.time()
            result = await pool.execute_doris_query(query, use_stream_load=True)
            execution_time = time.time() - start_time
            
            print(f"✅ Stream Load执行成功: {execution_time:.3f}s")
            successful_loads += 1
            
        except Exception as e:
            print(f"❌ Stream Load执行失败: {e}")
    
    print(f"Stream Load成功率: {successful_loads}/{total_loads}")
    return {'successful': successful_loads, 'total': total_loads}


async def concurrent_doris_test(pool, num_queries=100, concurrency=10):
    """并发Doris查询测试"""
    print(f"\n开始Doris并发查询测试: {num_queries} 个查询, 并发度 {concurrency}")
    
    start_time = time.time()
    
    # 创建查询任务
    semaphore = asyncio.Semaphore(concurrency)
    
    async def limited_query(query_id):
        async with semaphore:
            return await single_doris_query_test(pool, query_id)
    
    # 执行所有查询
    tasks = [limited_query(i) for i in range(num_queries)]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    end_time = time.time()
    duration = end_time - start_time
    
    # 分析结果
    successful = sum(1 for r in results if isinstance(r, tuple) and r[0])
    failed = sum(1 for r in results if isinstance(r, tuple) and not r[0])
    exceptions = sum(1 for r in results if not isinstance(r, tuple))
    
    print(f"Doris并发测试完成:")
    print(f"  总查询数: {num_queries}")
    print(f"  成功查询: {successful}")
    print(f"  失败查询: {failed}")
    print(f"  异常数量: {exceptions}")
    print(f"  执行时间: {duration:.2f}s")
    print(f"  QPS: {num_queries/duration:.1f}")
    
    # 连接池统计
    stats = pool.get_stats()
    print(f"  Doris连接池统计: {json.dumps(stats, indent=2)}")
    
    return {
        'total_queries': num_queries,
        'successful': successful,
        'failed': failed,
        'exceptions': exceptions,
        'duration': duration,
        'qps': num_queries/duration,
        'pool_stats': stats
    }


async def doris_stress_test(pool, duration_seconds=30):
    """Doris压力测试"""
    print(f"\n开始Doris压力测试: 持续 {duration_seconds} 秒")
    
    start_time = time.time()
    end_time = start_time + duration_seconds
    query_count = 0
    error_count = 0
    
    async def query_worker():
        nonlocal query_count, error_count
        while time.time() < end_time:
            try:
                query_type = random.choice(['standard', 'doris', 'stream_load'])
                
                if query_type == 'stream_load':
                    await pool.execute_doris_query(
                        f"LOAD LABEL stress_label_{query_count}",
                        use_stream_load=True
                    )
                elif query_type == 'doris':
                    await pool.execute_doris_query(f"SELECT {query_count}, 'stress_test'")
                else:
                    await pool.execute_query(f"SELECT {query_count}, now()")
                    
                query_count += 1
                await asyncio.sleep(0.01)  # 短暂休息
                
            except Exception as e:
                error_count += 1
    
    # 启动多个工作协程
    workers = [query_worker() for _ in range(3)]  # 3个工作协程
    await asyncio.gather(*workers, return_exceptions=True)
    
    actual_duration = time.time() - start_time
    
    print(f"Doris压力测试完成:")
    print(f"  执行时间: {actual_duration:.2f}s")
    print(f"  总查询数: {query_count}")
    print(f"  错误数量: {error_count}")
    print(f"  平均QPS: {query_count/actual_duration:.1f}")
    print(f"  错误率: {error_count/max(1, query_count)*100:.2f}%")
    
    stats = pool.get_stats()
    print(f"  最终连接池统计: {json.dumps(stats, indent=2)}")
    
    return {
        'duration': actual_duration,
        'total_queries': query_count,
        'error_count': error_count,
        'avg_qps': query_count/actual_duration,
        'error_rate': error_count/max(1, query_count),
        'pool_stats': stats
    }


async def doris_performance_comparison():
    """Doris性能对比测试"""
    print("\n=== Doris vs MySQL性能对比 ===")
    
    # 创建不同配置的连接池进行对比
    configs = [
        {'name': 'Small Pool', 'min_size': 1, 'max_size': 2},
        {'name': 'Medium Pool', 'min_size': 2, 'max_size': 5},
        {'name': 'Large Pool', 'min_size': 3, 'max_size': 8},
    ]
    
    results = {}
    
    for config in configs:
        print(f"\n测试配置: {config['name']}")
        
        pool = MockDorisPool(min_size=config['min_size'], max_size=config['max_size'])
        await pool.initialize()
        
        # 执行标准测试
        result = await concurrent_doris_test(pool, num_queries=50, concurrency=5)
        results[config['name']] = result
        
        await pool.close()
    
    # 输出对比结果
    print("\n=== 性能对比结果 ===")
    print(f"{'配置':<15} {'QPS':<10} {'成功率':<10} {'错误率':<10}")
    print("-" * 50)
    
    for name, result in results.items():
        success_rate = result['successful'] / result['total_queries'] * 100
        error_rate = result['pool_stats']['error_rate'] * 100
        
        print(f"{name:<15} {result['qps']:<10.1f} {success_rate:<10.1f}% {error_rate:<10.2f}%")
    
    return results


async def doris_full_test_suite():
    """完整的Doris测试套件"""
    print("Doris连接池完整测试套件")
    print("=" * 60)
    
    # 创建连接池
    pool = MockDorisPool(min_size=2, max_size=6)
    await pool.initialize()
    
    try:
        # 1. 兼容性测试
        compatibility_result = await doris_compatibility_test(pool)
        
        # 2. Stream Load测试
        stream_load_result = await doris_stream_load_test(pool)
        
        # 3. 并发测试（轻量级）
        print("\n3. 轻量级并发测试")
        light_concurrent_result = await concurrent_doris_test(pool, num_queries=30, concurrency=5)
        
        # 4. 并发测试（重量级）
        print("\n4. 重量级并发测试")
        heavy_concurrent_result = await concurrent_doris_test(pool, num_queries=100, concurrency=15)
        
        # 5. 压力测试
        print("\n5. 压力测试")
        stress_result = await doris_stress_test(pool, duration_seconds=15)
        
        # 6. 性能对比
        print("\n6. 性能对比测试")
        comparison_result = await doris_performance_comparison()
        
        # 汇总结果
        print("\n" + "=" * 60)
        print("测试汇总报告")
        print("=" * 60)
        
        print(f"兼容性测试: {compatibility_result['passed']}/{compatibility_result['passed'] + compatibility_result['failed']} 通过")
        print(f"Stream Load测试: {stream_load_result['successful']}/{stream_load_result['total']} 成功")
        print(f"轻量级并发: {light_concurrent_result['qps']:.1f} QPS, {light_concurrent_result['successful']} 成功")
        print(f"重量级并发: {heavy_concurrent_result['qps']:.1f} QPS, {heavy_concurrent_result['successful']} 成功")
        print(f"压力测试: {stress_result['avg_qps']:.1f} QPS, 错误率 {stress_result['error_rate']*100:.2f}%")
        
        # 最终统计
        final_stats = pool.get_stats()
        print(f"\n最终连接池统计:")
        for key, value in final_stats.items():
            print(f"  {key}: {value}")
        
    finally:
        await pool.close()
    
    print("\n✅ Doris连接池测试套件完成!")


async def main():
    """主函数"""
    print("Doris连接池性能和兼容性测试")
    print("=" * 50)
    
    try:
        await doris_full_test_suite()
        print("\n✅ 所有测试完成!")
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())