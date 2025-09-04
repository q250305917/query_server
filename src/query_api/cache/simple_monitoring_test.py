#!/usr/bin/env python3
"""
简化的缓存监控测试。

测试缓存监控指标的基本功能，避免复杂的依赖。
"""

import asyncio
import logging
import time
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from query_api.cache.config import CacheConfig
from query_api.cache.manager import CacheManager
from query_api.cache.fingerprint import QueryContext
from query_api.monitoring.metrics import MetricsRegistry


async def test_basic_cache_monitoring():
    """测试基础缓存监控功能。"""
    print("=" * 50)
    print("基础缓存监控测试")
    print("=" * 50)
    
    try:
        # 1. 创建指标注册中心
        print("1. 初始化指标注册中心...")
        metrics_registry = MetricsRegistry()
        
        # 2. 创建缓存管理器
        print("2. 创建缓存管理器...")
        cache_config = CacheConfig.create_development_config()
        cache_manager = CacheManager(cache_config)
        
        # 3. 测试缓存操作并观察指标
        print("3. 执行缓存操作...")
        
        # 创建查询上下文
        context1 = QueryContext(
            query_text="SELECT * FROM users WHERE id = 1",
            database_type="postgres",
            query_mode="execute"
        )
        
        context2 = QueryContext(
            query_text="SELECT * FROM orders WHERE user_id = 1", 
            database_type="postgres",
            query_mode="execute"
        )
        
        # 模拟查询结果
        test_result = {
            "query_id": "test_001",
            "status": "success", 
            "rows": [{"id": 1, "name": "Test User"}],
            "row_count": 1,
            "metadata": {"execution_time": 0.1}
        }
        
        # 操作1：设置缓存（第一次）
        print("   - 设置缓存（查询1）...")
        success1 = await cache_manager.set_query_result(context1, test_result)
        print(f"     设置成功: {success1}")
        
        # 操作2：获取缓存（命中）
        print("   - 获取缓存（查询1，应该命中）...")
        result1, status1 = await cache_manager.get_query_result(context1)
        print(f"     缓存状态: {status1}")
        print(f"     命中: {result1 is not None}")
        
        # 操作3：获取缓存（未命中）
        print("   - 获取缓存（查询2，应该未命中）...")
        result2, status2 = await cache_manager.get_query_result(context2)
        print(f"     缓存状态: {status2}")
        print(f"     命中: {result2 is not None}")
        
        # 操作4：设置第二个缓存
        print("   - 设置缓存（查询2）...")
        success2 = await cache_manager.set_query_result(context2, test_result)
        print(f"     设置成功: {success2}")
        
        # 操作5：再次获取第二个缓存（命中）
        print("   - 再次获取缓存（查询2，应该命中）...")
        result3, status3 = await cache_manager.get_query_result(context2)
        print(f"     缓存状态: {status3}")
        print(f"     命中: {result3 is not None}")
        
        # 4. 获取缓存统计
        print("\n4. 缓存统计信息:")
        stats = await cache_manager.get_cache_stats()
        print(f"   启用: {stats.get('enabled', False)}")
        print(f"   后端: {stats.get('backend_type', 'unknown')}")
        
        backend_stats = stats.get('stats', {})
        print(f"   总请求: {backend_stats.get('total_requests', 0)}")
        print(f"   命中: {backend_stats.get('hits', 0)}")
        print(f"   未命中: {backend_stats.get('misses', 0)}")
        print(f"   命中率: {backend_stats.get('hit_rate', 0.0):.2%}")
        print(f"   缓存项: {backend_stats.get('total_entries', 0)}")
        
        # 5. 测试监控指标API
        print("\n5. 测试监控指标API:")
        
        # 手动记录一些缓存操作指标
        print("   - 记录缓存操作...")
        metrics_registry.record_cache_operation("memory", "get", "hit", 0.001)
        metrics_registry.record_cache_operation("memory", "get", "miss", 0.002)
        metrics_registry.record_cache_operation("memory", "set", "success", 0.003)
        
        # 更新缓存状态指标
        print("   - 更新缓存状态指标...")
        hit_ratio = backend_stats.get('hit_rate', 0.0)
        metrics_registry.update_cache_metrics(
            cache_backend="memory",
            hit_ratio=hit_ratio,
            total_entries=backend_stats.get('total_entries', 0),
            size_bytes=backend_stats.get('total_size_bytes', 0),
            max_size_bytes=cache_config.max_size_bytes
        )
        
        # 6. 生成Prometheus指标输出
        print("\n6. Prometheus指标输出（缓存相关）:")
        metrics_output = metrics_registry.generate_metrics_output()
        
        cache_lines = []
        for line in metrics_output.decode('utf-8').split('\n'):
            if 'cache_' in line:
                cache_lines.append(line)
        
        if cache_lines:
            for line in cache_lines[:15]:  # 显示前15行
                if line.strip():
                    print(f"   {line}")
            if len(cache_lines) > 15:
                print(f"   ... (还有 {len(cache_lines) - 15} 行)")
        else:
            print("   未找到缓存指标")
        
        # 7. 测试缓存健康状态
        print("\n7. 缓存健康状态:")
        health = await cache_manager.get_cache_health()
        print(f"   状态: {health.get('status', 'unknown')}")
        print(f"   问题: {health.get('issues', [])}")
        
        metrics_info = health.get('metrics', {})
        for key, value in metrics_info.items():
            print(f"   {key}: {value}")
        
    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        # 清理
        print("\n8. 清理资源...")
        await cache_manager.shutdown()
    
    print("\n" + "=" * 50)
    print("测试完成")
    print("=" * 50)


async def test_cache_metrics_collection():
    """测试缓存指标收集。"""
    print("\n" + "=" * 50)
    print("缓存指标收集测试")
    print("=" * 50)
    
    try:
        # 导入缓存指标收集器
        from query_api.monitoring.cache_collector import CacheMetricsCollector
        from query_api.monitoring.metrics import get_metrics_registry
        
        # 初始化
        metrics_registry = get_metrics_registry()
        cache_config = CacheConfig.create_development_config()
        cache_manager = CacheManager(cache_config)
        
        # 创建收集器
        collector = CacheMetricsCollector(
            metrics_registry=metrics_registry,
            cache_manager=cache_manager,
            collection_interval=2.0,
            detailed_metrics=True
        )
        
        print("1. 启动指标收集...")
        await collector.start_collection()
        
        # 模拟一些缓存活动
        print("2. 模拟缓存活动...")
        context = QueryContext(
            query_text="SELECT count(*) FROM products",
            database_type="postgres"
        )
        
        test_data = {"result": "test", "count": 42}
        
        # 设置和获取操作
        for i in range(5):
            await cache_manager.set_query_result(context, test_data)
            await cache_manager.get_query_result(context)
            await asyncio.sleep(0.1)
        
        # 等待收集
        print("3. 等待指标收集...")
        await asyncio.sleep(3)
        
        # 手动触发一次收集
        print("4. 手动收集指标...")
        collected_stats = await collector.collect_metrics()
        print(f"   收集到的数据: {bool(collected_stats)}")
        
        # 获取收集器统计
        print("5. 收集器统计:")
        collector_stats = collector.get_collection_stats()
        for key, value in collector_stats.items():
            print(f"   {key}: {value}")
        
        # 停止收集
        print("6. 停止指标收集...")
        await collector.stop_collection()
        
    except ImportError as e:
        print(f"无法导入监控收集器: {e}")
    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()


async def main():
    """主函数。"""
    logging.basicConfig(level=logging.WARNING)  # 减少日志噪音
    
    await test_basic_cache_monitoring()
    await asyncio.sleep(1)
    await test_cache_metrics_collection()


if __name__ == "__main__":
    asyncio.run(main())