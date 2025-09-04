#!/usr/bin/env python3
"""
缓存监控集成测试脚本。

验证缓存系统与监控系统的集成是否正常工作。
"""

import asyncio
import logging
import time
from typing import Dict, Any

from .config import CacheConfig
from .manager import CacheManager
from .integration import CachedQueryExecutor
from ..monitoring.metrics import get_metrics_registry, initialize_metrics_registry
from ..monitoring.cache_collector import initialize_cache_collector


# 模拟查询执行器
class MockQueryExecutor:
    """模拟的查询执行器，用于测试。"""
    
    def __init__(self, delay: float = 0.1):
        self.delay = delay
        self.call_count = 0
    
    async def execute(self, context, timeout=None):
        """模拟查询执行。"""
        self.call_count += 1
        await asyncio.sleep(self.delay)
        
        # 返回模拟结果
        class MockResult:
            def __init__(self):
                self.query_id = getattr(context, 'query_id', f'query_{self.call_count}')
                self.status = "success"
                self.rows = [{"id": i, "name": f"row_{i}"} for i in range(10)]
                self.row_count = len(self.rows)
                self.metadata = {"execution_time": self.delay}
        
        return MockResult()


# 模拟执行上下文
class MockExecutionContext:
    """模拟的执行上下文。"""
    
    def __init__(self, query: str, query_id: str = None):
        self.query = query
        self.query_id = query_id or f"query_{int(time.time())}"
        self.parameters = None
        self.database_type = "postgres"
        self.database_name = "test_db"
        self.user_id = "test_user"


async def test_cache_monitoring_integration():
    """测试缓存监控集成功能。"""
    print("=" * 60)
    print("缓存监控集成测试")
    print("=" * 60)
    
    # 1. 初始化监控系统
    print("\n1. 初始化监控系统...")
    metrics_registry = initialize_metrics_registry()
    
    # 2. 创建缓存配置和管理器
    print("2. 创建缓存管理器...")
    cache_config = CacheConfig.create_development_config()
    cache_manager = CacheManager(cache_config)
    
    # 3. 初始化缓存监控收集器
    print("3. 初始化缓存监控收集器...")
    cache_collector = initialize_cache_collector(
        metrics_registry=metrics_registry,
        cache_manager=cache_manager,
        collection_interval=5.0,  # 5秒间隔
        detailed_metrics=True
    )
    
    # 4. 创建带缓存的查询执行器
    print("4. 创建带缓存的查询执行器...")
    mock_executor = MockQueryExecutor(delay=0.2)
    cached_executor = CachedQueryExecutor(mock_executor, cache_manager)
    
    # 5. 启动缓存指标收集
    print("5. 启动缓存指标收集...")
    await cache_collector.start_collection()
    
    try:
        # 6. 执行测试查询
        print("\n6. 执行测试查询...")
        
        # 第一次查询 - 应该是缓存未命中
        print("   6.1 第一次查询（缓存未命中）...")
        context1 = MockExecutionContext("SELECT * FROM users WHERE id = 1")
        result1 = await cached_executor.execute(context1)
        print(f"   结果: {result1.status}, 行数: {result1.row_count}")
        print(f"   来自缓存: {result1.metadata.get('from_cache', False)}")
        
        await asyncio.sleep(0.1)
        
        # 第二次相同查询 - 应该是缓存命中
        print("   6.2 第二次相同查询（缓存命中）...")
        context2 = MockExecutionContext("SELECT * FROM users WHERE id = 1")
        result2 = await cached_executor.execute(context2)
        print(f"   结果: {result2.status}, 行数: {result2.row_count}")
        print(f"   来自缓存: {result2.metadata.get('from_cache', False)}")
        
        await asyncio.sleep(0.1)
        
        # 第三次不同查询 - 应该是缓存未命中
        print("   6.3 不同查询（缓存未命中）...")
        context3 = MockExecutionContext("SELECT * FROM users WHERE id = 2")
        result3 = await cached_executor.execute(context3)
        print(f"   结果: {result3.status}, 行数: {result3.row_count}")
        print(f"   来自缓存: {result3.metadata.get('from_cache', False)}")
        
        # 等待指标收集
        print("\n7. 等待指标收集...")
        await asyncio.sleep(6.0)
        
        # 8. 收集和显示缓存统计
        print("\n8. 缓存统计信息:")
        cache_stats = await cache_manager.get_cache_stats()
        print(f"   启用状态: {cache_stats.get('enabled', False)}")
        print(f"   后端类型: {cache_stats.get('backend_type', 'unknown')}")
        
        backend_stats = cache_stats.get('stats', {})
        print(f"   总请求数: {backend_stats.get('total_requests', 0)}")
        print(f"   命中数: {backend_stats.get('hits', 0)}")
        print(f"   未命中数: {backend_stats.get('misses', 0)}")
        print(f"   命中率: {backend_stats.get('hit_rate', 0.0):.2%}")
        print(f"   缓存项数: {backend_stats.get('total_entries', 0)}")
        print(f"   总大小: {backend_stats.get('total_size_bytes', 0)} bytes")
        
        # 9. 获取Prometheus指标
        print("\n9. Prometheus指标输出:")
        metrics_output = metrics_registry.generate_metrics_output()
        
        # 过滤缓存相关的指标
        cache_metrics = []
        for line in metrics_output.decode('utf-8').split('\n'):
            if 'cache_' in line and not line.startswith('#'):
                cache_metrics.append(line)
        
        if cache_metrics:
            print("   缓存相关指标:")
            for metric in cache_metrics[:10]:  # 显示前10个指标
                print(f"   {metric}")
            if len(cache_metrics) > 10:
                print(f"   ... 还有 {len(cache_metrics) - 10} 个指标")
        else:
            print("   未找到缓存相关指标")
        
        # 10. 收集器统计信息
        print("\n10. 收集器统计信息:")
        collector_stats = cache_collector.get_collection_stats()
        print(f"    运行状态: {collector_stats.get('running', False)}")
        print(f"    收集间隔: {collector_stats.get('collection_interval', 0)} 秒")
        print(f"    详细指标: {collector_stats.get('detailed_metrics', False)}")
        print(f"    运行时间: {collector_stats.get('uptime_seconds', 0):.1f} 秒")
        print(f"    最后收集: {collector_stats.get('last_collection', False)}")
        
    finally:
        # 11. 清理
        print("\n11. 清理资源...")
        await cache_collector.stop_collection()
        await cache_manager.shutdown()
        print("清理完成")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)


async def test_cache_metrics_accuracy():
    """测试缓存指标的准确性。"""
    print("\n" + "=" * 60)
    print("缓存指标准确性测试")
    print("=" * 60)
    
    # 初始化
    metrics_registry = initialize_metrics_registry()
    cache_config = CacheConfig.create_development_config()
    cache_manager = CacheManager(cache_config)
    
    mock_executor = MockQueryExecutor(delay=0.05)
    cached_executor = CachedQueryExecutor(mock_executor, cache_manager)
    
    print(f"执行前调用次数: {mock_executor.call_count}")
    
    # 执行多次查询
    queries = [
        "SELECT * FROM table1",
        "SELECT * FROM table2", 
        "SELECT * FROM table1",  # 重复，应该命中缓存
        "SELECT * FROM table3",
        "SELECT * FROM table1",  # 重复，应该命中缓存
        "SELECT * FROM table2",  # 重复，应该命中缓存
    ]
    
    expected_hits = 0
    expected_misses = 0
    
    for i, query in enumerate(queries):
        print(f"\n查询 {i+1}: {query}")
        context = MockExecutionContext(query)
        result = await cached_executor.execute(context)
        
        is_from_cache = result.metadata.get('from_cache', False)
        
        if is_from_cache:
            expected_hits += 1
            print(f"  缓存命中 ✓")
        else:
            expected_misses += 1  
            print(f"  缓存未命中，执行查询")
        
        await asyncio.sleep(0.01)
    
    print(f"\n执行后调用次数: {mock_executor.call_count}")
    print(f"预期命中: {expected_hits}, 预期未命中: {expected_misses}")
    
    # 获取缓存统计
    cache_stats = await cache_manager.get_cache_stats()
    backend_stats = cache_stats.get('stats', {})
    
    actual_hits = backend_stats.get('hits', 0)
    actual_misses = backend_stats.get('misses', 0)
    total_requests = backend_stats.get('total_requests', 0)
    
    print(f"实际命中: {actual_hits}, 实际未命中: {actual_misses}")
    print(f"总请求数: {total_requests}")
    
    # 验证准确性
    print(f"\n准确性验证:")
    print(f"  命中数匹配: {'✓' if actual_hits == expected_hits else '✗'}")
    print(f"  未命中数匹配: {'✓' if actual_misses == expected_misses else '✗'}")
    print(f"  总数匹配: {'✓' if total_requests == len(queries) else '✗'}")
    print(f"  执行器调用次数匹配: {'✓' if mock_executor.call_count == expected_misses else '✗'}")
    
    # 清理
    await cache_manager.shutdown()


async def main():
    """主函数。"""
    # 设置日志级别
    logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
    
    try:
        await test_cache_monitoring_integration()
        await asyncio.sleep(1)
        await test_cache_metrics_accuracy()
    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())