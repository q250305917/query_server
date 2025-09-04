#!/usr/bin/env python3
"""
简化的缓存管理测试。

测试缓存管理服务的基本功能，避免复杂的依赖。
"""

import asyncio
import logging
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from query_api.cache.config import CacheConfig
from query_api.cache.manager import CacheManager
from query_api.cache.fingerprint import QueryContext


async def test_basic_cache_management():
    """测试基础缓存管理功能。"""
    print("=" * 50)
    print("基础缓存管理测试")
    print("=" * 50)
    
    try:
        # 导入管理服务（在这里导入避免初始化时的依赖问题）
        from query_api.cache.management import CacheManagementService, CacheOperationType
        
        # 1. 初始化
        print("1. 初始化缓存系统...")
        cache_config = CacheConfig.create_development_config()
        cache_manager = CacheManager(cache_config)
        management_service = CacheManagementService(
            cache_manager=cache_manager,
            enable_auto_optimization=False  # 关闭自动优化便于测试
        )
        
        # 2. 添加测试数据
        print("2. 添加测试数据...")
        test_contexts = [
            QueryContext("SELECT * FROM users WHERE id = 1"),
            QueryContext("SELECT * FROM products WHERE active = true"),
            QueryContext("SELECT count(*) FROM orders"),
        ]
        
        test_result = {
            "status": "success",
            "rows": [{"id": 1, "name": "Test"}],
            "row_count": 1
        }
        
        for i, context in enumerate(test_contexts):
            success = await cache_manager.set_query_result(context, test_result)
            print(f"   添加缓存项 {i+1}: {'成功' if success else '失败'}")
        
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
        
        # 5. 测试缓存优化
        print("\n5. 测试缓存优化...")
        optimize_result = await management_service.optimize_cache()
        print(f"   操作成功: {optimize_result.success}")
        print(f"   消息: {optimize_result.message}")
        print(f"   影响项数: {optimize_result.affected_items}")
        print(f"   耗时: {optimize_result.duration_seconds:.3f}秒")
        
        # 6. 测试预热功能
        print("\n6. 测试预热功能...")
        warmup_queries = [
            "SELECT * FROM users ORDER BY created_at DESC",
            "SELECT * FROM products WHERE featured = true"
        ]
        
        warmup_result = await management_service.warmup_cache(queries=warmup_queries)
        print(f"   操作成功: {warmup_result.success}")
        print(f"   消息: {warmup_result.message}")
        print(f"   影响项数: {warmup_result.affected_items}")
        print(f"   耗时: {warmup_result.duration_seconds:.3f}秒")
        
        # 7. 测试按模式清理
        print("\n7. 测试按模式清理...")
        pattern_result = await management_service.clear_cache_pattern("*users*")
        print(f"   操作成功: {pattern_result.success}")
        print(f"   消息: {pattern_result.message}")
        print(f"   影响项数: {pattern_result.affected_items}")
        
        # 8. 测试特定查询失效
        print("\n8. 测试特定查询失效...")
        context = QueryContext("SELECT count(*) FROM orders")
        invalidate_result = await management_service.invalidate_query_cache(context)
        print(f"   操作成功: {invalidate_result.success}")
        print(f"   消息: {invalidate_result.message}")
        print(f"   影响项数: {invalidate_result.affected_items}")
        
        # 9. 获取缓存概览
        print("\n9. 获取缓存概览...")
        overview = await management_service.get_cache_overview()
        
        print("   基础统计:")
        basic_stats = overview.get('basic_stats', {})
        print(f"     启用: {basic_stats.get('enabled', False)}")
        print(f"     后端: {basic_stats.get('backend_type', 'unknown')}")
        
        print("   健康状态:")
        health = overview.get('health_status', {})
        print(f"     状态: {health.get('status', 'unknown')}")
        print(f"     问题数: {len(health.get('issues', []))}")
        
        print("   管理服务:")
        mgmt_service = overview.get('management_service', {})
        print(f"     自动优化: {mgmt_service.get('auto_optimization_enabled', False)}")
        print(f"     操作历史: {mgmt_service.get('operation_history_count', 0)} 条")
        
        # 10. 查看操作历史
        print("\n10. 最近操作历史:")
        history = management_service.get_operation_history(limit=3)
        for i, op in enumerate(history):
            print(f"    {i+1}. {op.operation.value}: {op.message}")
            print(f"       成功: {op.success}, 影响: {op.affected_items}项")
        
        # 11. 测试清空所有缓存
        print("\n11. 测试清空所有缓存...")
        clear_result = await management_service.clear_all_cache()
        print(f"   操作成功: {clear_result.success}")
        print(f"   消息: {clear_result.message}")
        print(f"   影响项数: {clear_result.affected_items}")
        
        # 12. 验证清空结果
        print("\n12. 清空后验证:")
        final_stats = await cache_manager.get_cache_stats()
        final_backend_stats = final_stats.get('stats', {})
        print(f"   缓存项数: {final_backend_stats.get('total_entries', 0)}")
        print(f"   总大小: {final_backend_stats.get('total_size_bytes', 0)} bytes")
        
    finally:
        # 清理
        await cache_manager.shutdown()
    
    print(f"\n{'='*50}")
    print("基础缓存管理测试完成")
    print(f"{'='*50}")


async def test_auto_optimization():
    """测试自动优化功能。"""
    print("\n" + "=" * 50)
    print("自动优化功能测试")
    print("=" * 50)
    
    try:
        from query_api.cache.management import CacheManagementService
        
        # 初始化（启用自动优化）
        print("1. 初始化（启用自动优化）...")
        cache_config = CacheConfig.create_development_config()
        cache_manager = CacheManager(cache_config)
        management_service = CacheManagementService(
            cache_manager=cache_manager,
            enable_auto_optimization=True,
            optimization_interval=3  # 3秒间隔用于测试
        )
        
        # 启动自动优化
        print("2. 启动自动优化...")
        await management_service.start_auto_optimization()
        
        # 添加一些数据
        print("3. 添加测试数据...")
        for i in range(5):
            context = QueryContext(f"SELECT * FROM table_{i}")
            test_data = {"result": f"data_{i}"}
            await cache_manager.set_query_result(context, test_data)
        
        print("4. 等待自动优化运行...")
        await asyncio.sleep(4)  # 等待超过优化间隔
        
        # 检查操作历史中是否有优化操作
        print("5. 检查自动优化结果:")
        history = management_service.get_operation_history(limit=5)
        
        auto_optimize_count = 0
        for op in history:
            if op.operation.value == "optimize":
                auto_optimize_count += 1
                print(f"   发现自动优化: {op.message}")
                print(f"   执行时间: {op.duration_seconds:.3f}秒")
        
        if auto_optimize_count == 0:
            print("   未发现自动优化操作")
        else:
            print(f"   总共执行了 {auto_optimize_count} 次自动优化")
        
        # 停止自动优化
        print("6. 停止自动优化...")
        await management_service.stop_auto_optimization()
        
        # 验证停止
        print("7. 验证自动优化已停止...")
        await asyncio.sleep(4)  # 再等待一段时间
        
        history_after_stop = management_service.get_operation_history(limit=5)
        new_optimize_count = sum(1 for op in history_after_stop 
                                if op.operation.value == "optimize")
        
        if new_optimize_count == auto_optimize_count:
            print("   自动优化已成功停止")
        else:
            print("   警告：停止后仍有新的优化操作")
        
    finally:
        # 确保停止自动优化并清理
        await management_service.stop_auto_optimization()
        await cache_manager.shutdown()
    
    print(f"\n{'='*50}")
    print("自动优化功能测试完成")
    print(f"{'='*50}")


async def main():
    """主函数。"""
    # 减少日志噪音
    logging.basicConfig(level=logging.WARNING)
    
    await test_basic_cache_management()
    await asyncio.sleep(1)
    await test_auto_optimization()


if __name__ == "__main__":
    asyncio.run(main())