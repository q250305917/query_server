#!/usr/bin/env python3
"""
缓存管理和预热功能测试。

测试缓存管理服务的各项功能，包括清理、优化、预热等。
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
from query_api.cache.management import (
    CacheManagementService,
    CacheOperationType,
    initialize_cache_management_service
)


async def populate_cache_with_test_data(cache_manager: CacheManager) -> int:
    """
    填充测试数据到缓存中。
    
    Args:
        cache_manager: 缓存管理器
        
    Returns:
        添加的缓存项数量
    """
    test_queries = [
        ("SELECT * FROM users WHERE id = 1", {"id": 1}),
        ("SELECT * FROM users WHERE id = 2", {"id": 2}),
        ("SELECT * FROM orders WHERE user_id = 1", {"user_id": 1}),
        ("SELECT count(*) FROM products", None),
        ("SELECT * FROM categories WHERE active = true", {"active": True}),
        ("SELECT * FROM users WHERE email = ?", {"email": "test@example.com"}),
        ("SELECT * FROM orders WHERE status = 'pending'", {"status": "pending"}),
        ("SELECT * FROM products WHERE price > 100", {"price": 100}),
    ]
    
    added_count = 0
    
    for query, params in test_queries:
        context = QueryContext(
            query_text=query,
            parameters=params,
            database_type="postgres",
            query_mode="execute"
        )
        
        # 模拟查询结果
        result_data = {
            "query_id": f"query_{added_count + 1}",
            "status": "success",
            "rows": [{"id": i, "data": f"test_data_{i}"} for i in range(5)],
            "row_count": 5,
            "metadata": {"execution_time": 0.05}
        }
        
        success = await cache_manager.set_query_result(context, result_data)
        if success:
            added_count += 1
    
    return added_count


async def test_cache_management_operations():
    """测试缓存管理操作。"""
    print("=" * 60)
    print("缓存管理操作测试")
    print("=" * 60)
    
    # 1. 初始化缓存系统
    print("\n1. 初始化缓存系统...")
    cache_config = CacheConfig.create_development_config()
    cache_manager = CacheManager(cache_config)
    
    # 初始化管理服务（关闭自动优化以便测试手动操作）
    management_service = CacheManagementService(
        cache_manager=cache_manager,
        enable_auto_optimization=False
    )
    
    try:
        # 2. 填充测试数据
        print("\n2. 填充测试数据...")
        added_count = await populate_cache_with_test_data(cache_manager)
        print(f"   添加了 {added_count} 个缓存项")
        
        # 3. 查看初始状态
        print("\n3. 初始状态:")
        stats = await cache_manager.get_cache_stats()
        backend_stats = stats.get('stats', {})
        print(f"   缓存项数: {backend_stats.get('total_entries', 0)}")
        print(f"   总大小: {backend_stats.get('total_size_bytes', 0)} bytes")
        
        # 4. 测试清理过期缓存
        print("\n4. 测试清理过期缓存...")
        cleanup_result = await management_service.cleanup_expired_cache()
        print(f"   操作成功: {cleanup_result.success}")
        print(f"   消息: {cleanup_result.message}")
        print(f"   影响项数: {cleanup_result.affected_items}")
        print(f"   耗时: {cleanup_result.duration_seconds:.3f}秒")
        
        # 5. 测试按模式清理
        print("\n5. 测试按模式清理（清理用户相关查询）...")
        pattern_result = await management_service.clear_cache_pattern("*users*")
        print(f"   操作成功: {pattern_result.success}")
        print(f"   消息: {pattern_result.message}")
        print(f"   影响项数: {pattern_result.affected_items}")
        print(f"   耗时: {pattern_result.duration_seconds:.3f}秒")
        
        # 6. 检查状态
        print("\n6. 模式清理后状态:")
        stats = await cache_manager.get_cache_stats()
        backend_stats = stats.get('stats', {})
        print(f"   缓存项数: {backend_stats.get('total_entries', 0)}")
        
        # 7. 测试缓存优化
        print("\n7. 测试缓存优化...")
        optimize_result = await management_service.optimize_cache()
        print(f"   操作成功: {optimize_result.success}")
        print(f"   消息: {optimize_result.message}")
        print(f"   影响项数: {optimize_result.affected_items}")
        print(f"   耗时: {optimize_result.duration_seconds:.3f}秒")
        
        # 8. 测试特定查询失效
        print("\n8. 测试特定查询失效...")
        context = QueryContext(
            query_text="SELECT count(*) FROM products",
            database_type="postgres",
            query_mode="execute"
        )
        invalidate_result = await management_service.invalidate_query_cache(context)
        print(f"   操作成功: {invalidate_result.success}")
        print(f"   消息: {invalidate_result.message}")
        print(f"   影响项数: {invalidate_result.affected_items}")
        
        # 9. 测试缓存预热
        print("\n9. 测试缓存预热...")
        warmup_queries = [
            "SELECT * FROM users ORDER BY created_at DESC LIMIT 10",
            "SELECT * FROM products WHERE featured = true",
            "SELECT * FROM orders WHERE created_at > NOW() - INTERVAL '1 day'"
        ]
        
        warmup_result = await management_service.warmup_cache(queries=warmup_queries)
        print(f"   操作成功: {warmup_result.success}")
        print(f"   消息: {warmup_result.message}")
        print(f"   影响项数: {warmup_result.affected_items}")
        print(f"   耗时: {warmup_result.duration_seconds:.3f}秒")
        
        # 10. 测试清空所有缓存
        print("\n10. 测试清空所有缓存...")
        clear_result = await management_service.clear_all_cache()
        print(f"   操作成功: {clear_result.success}")
        print(f"   消息: {clear_result.message}")
        print(f"   影响项数: {clear_result.affected_items}")
        print(f"   耗时: {clear_result.duration_seconds:.3f}秒")
        
        # 11. 验证清空结果
        print("\n11. 清空后状态:")
        stats = await cache_manager.get_cache_stats()
        backend_stats = stats.get('stats', {})
        print(f"   缓存项数: {backend_stats.get('total_entries', 0)}")
        print(f"   总大小: {backend_stats.get('total_size_bytes', 0)} bytes")
        
        # 12. 查看操作历史
        print("\n12. 操作历史:")
        history = management_service.get_operation_history(limit=5)
        for i, op in enumerate(history):
            print(f"   {i+1}. {op.operation.value}: {op.message}")
            print(f"      成功: {op.success}, 影响: {op.affected_items}项, "
                  f"耗时: {op.duration_seconds:.3f}s")
    
    finally:
        # 清理
        await cache_manager.shutdown()
    
    print(f"\n{'='*60}")
    print("缓存管理操作测试完成")
    print(f"{'='*60}")


async def test_cache_management_overview():
    """测试缓存管理概览功能。"""
    print("\n" + "=" * 60)
    print("缓存管理概览测试")
    print("=" * 60)
    
    # 初始化
    cache_config = CacheConfig.create_development_config()
    cache_manager = CacheManager(cache_config)
    
    management_service = initialize_cache_management_service(
        cache_manager=cache_manager,
        enable_auto_optimization=True,
        optimization_interval=10  # 10秒间隔用于测试
    )
    
    try:
        # 启动自动优化
        print("1. 启动自动优化...")
        await management_service.start_auto_optimization()
        
        # 添加一些数据和操作
        print("2. 执行一些操作...")
        await populate_cache_with_test_data(cache_manager)
        
        # 执行几个管理操作
        await management_service.cleanup_expired_cache()
        await management_service.clear_cache_pattern("*test*")
        
        # 获取概览
        print("3. 获取管理概览:")
        overview = await management_service.get_cache_overview()
        
        print("\n基础统计:")
        basic_stats = overview.get('basic_stats', {})
        print(f"   启用: {basic_stats.get('enabled', False)}")
        print(f"   后端: {basic_stats.get('backend_type', 'unknown')}")
        
        print("\n健康状态:")
        health = overview.get('health_status', {})
        print(f"   状态: {health.get('status', 'unknown')}")
        print(f"   问题: {health.get('issues', [])}")
        
        print("\n管理服务状态:")
        mgmt_status = overview.get('management_service', {})
        for key, value in mgmt_status.items():
            print(f"   {key}: {value}")
        
        print("\n操作统计:")
        op_stats = overview.get('operation_statistics', {})
        for op_type, stats in op_stats.items():
            total = stats.get('total', 0)
            success = stats.get('success', 0)
            failed = stats.get('failed', 0)
            print(f"   {op_type}: {success}/{total} 成功, {failed} 失败")
        
        print("\n最近操作:")
        recent_ops = overview.get('recent_operations', [])
        for op in recent_ops[:3]:  # 显示最近3个
            print(f"   - {op['operation']}: {op['message']} "
                  f"({'成功' if op['success'] else '失败'})")
        
        # 等待一次自动优化
        print("\n4. 等待自动优化...")
        await asyncio.sleep(12)  # 等待超过优化间隔
        
        # 再次查看概览
        print("5. 自动优化后的概览:")
        overview2 = await management_service.get_cache_overview()
        recent_ops2 = overview2.get('recent_operations', [])
        
        # 检查是否有新的优化操作
        auto_optimize_found = False
        for op in recent_ops2:
            if op['operation'] == 'optimize':
                auto_optimize_found = True
                print(f"   发现自动优化: {op['message']}")
                break
        
        if not auto_optimize_found:
            print("   未发现自动优化操作（可能间隔时间不够）")
        
    finally:
        # 停止自动优化和清理
        await management_service.stop_auto_optimization()
        await cache_manager.shutdown()
    
    print(f"\n{'='*60}")
    print("缓存管理概览测试完成")
    print(f"{'='*60}")


async def test_advanced_warmup():
    """测试高级预热功能。"""
    print("\n" + "=" * 60)
    print("高级预热功能测试")
    print("=" * 60)
    
    # 初始化
    cache_config = CacheConfig.create_development_config()
    cache_manager = CacheManager(cache_config)
    management_service = CacheManagementService(cache_manager)
    
    try:
        # 1. 使用查询字符串列表预热
        print("1. 使用查询字符串列表预热...")
        sql_queries = [
            "SELECT * FROM users WHERE active = true",
            "SELECT * FROM products WHERE price < 50",
            "SELECT count(*) FROM orders WHERE status = 'completed'"
        ]
        
        result1 = await management_service.warmup_cache(queries=sql_queries)
        print(f"   结果: {result1.message}")
        print(f"   成功: {result1.success}")
        print(f"   详情: {result1.details}")
        
        # 2. 使用查询上下文列表预热
        print("\n2. 使用查询上下文列表预热...")
        query_contexts = [
            QueryContext(
                query_text="SELECT * FROM users WHERE department = ?",
                parameters={"department": "IT"},
                database_type="postgres",
                query_mode="execute"
            ),
            QueryContext(
                query_text="SELECT * FROM logs WHERE created_at > ?",
                parameters={"created_at": "2024-01-01"},
                database_type="postgres",
                query_mode="execute"
            )
        ]
        
        result2 = await management_service.warmup_cache(query_contexts=query_contexts)
        print(f"   结果: {result2.message}")
        print(f"   成功: {result2.success}")
        print(f"   影响项数: {result2.affected_items}")
        
        # 3. 混合预热
        print("\n3. 混合预热（SQL + 上下文）...")
        mixed_sql = ["SELECT * FROM settings WHERE key = 'theme'"]
        mixed_contexts = [
            QueryContext(
                query_text="SELECT * FROM notifications WHERE user_id = ?",
                parameters={"user_id": 123},
                database_type="mysql",
                query_mode="execute"
            )
        ]
        
        result3 = await management_service.warmup_cache(
            queries=mixed_sql,
            query_contexts=mixed_contexts
        )
        print(f"   结果: {result3.message}")
        print(f"   成功: {result3.success}")
        
        # 4. 查看预热后的缓存状态
        print("\n4. 预热后的缓存状态:")
        stats = await cache_manager.get_cache_stats()
        backend_stats = stats.get('stats', {})
        print(f"   总项数: {backend_stats.get('total_entries', 0)}")
        print(f"   预热完成: {stats.get('warmup_completed', False)}")
        
    finally:
        await cache_manager.shutdown()
    
    print(f"\n{'='*60}")
    print("高级预热功能测试完成")
    print(f"{'='*60}")


async def main():
    """主函数。"""
    # 设置日志级别
    logging.basicConfig(level=logging.WARNING, format='%(levelname)s: %(message)s')
    
    try:
        await test_cache_management_operations()
        await asyncio.sleep(1)
        await test_cache_management_overview()
        await asyncio.sleep(1)  
        await test_advanced_warmup()
    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())