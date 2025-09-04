#!/usr/bin/env python3
"""
基本监控功能测试脚本。

测试监控指标收集和中间件是否正常工作。
"""

import asyncio
import time
from src.query_api.monitoring.metrics import get_metrics_registry
from src.query_api.monitoring.collector import (
    get_connection_pool_collector,
    get_query_performance_collector,
    get_api_metrics_collector
)


async def test_basic_metrics():
    """测试基本指标收集。"""
    print("=== 测试基本监控指标 ===")
    
    # 获取指标注册中心
    registry = get_metrics_registry()
    print(f"已注册指标数量: {len(registry.get_metrics_names())}")
    print(f"指标列表: {list(registry.get_metrics_names())}")
    
    # 测试HTTP请求指标记录
    print("\n--- 测试HTTP请求指标 ---")
    registry.record_http_request(
        method="GET",
        endpoint="api_query",
        status_code=200,
        duration=0.15
    )
    registry.record_http_request(
        method="POST", 
        endpoint="api_query",
        status_code=400,
        duration=0.05
    )
    print("HTTP请求指标已记录")
    
    # 测试查询执行指标
    print("\n--- 测试查询执行指标 ---")
    registry.record_query_execution(
        database_type="mysql",
        query_type="SELECT",
        status="success",
        duration=0.25,
        result_rows=100
    )
    registry.record_query_execution(
        database_type="clickhouse",
        query_type="SELECT",
        status="error",
        duration=1.5
    )
    print("查询执行指标已记录")
    
    # 测试连接池指标
    print("\n--- 测试连接池指标 ---")
    registry.update_connection_pool_metrics(
        pool_name="mysql_pool",
        database_type="mysql", 
        active_connections=5,
        idle_connections=3
    )
    registry.record_connection_wait_time(
        pool_name="mysql_pool",
        database_type="mysql",
        wait_time=0.02
    )
    print("连接池指标已记录")
    
    # 测试错误指标
    print("\n--- 测试错误指标 ---")
    registry.record_error("validation_error", "api_endpoint")
    registry.record_error("connection_timeout", "connection_pool")
    print("错误指标已记录")
    
    # 测试活跃请求指标
    print("\n--- 测试活跃请求指标 ---")
    registry.set_active_requests(10)
    print("活跃请求指标已设置")
    
    # 生成指标输出
    print("\n--- 生成Prometheus指标输出 ---")
    output = registry.generate_metrics_output()
    output_str = output.decode('utf-8')
    
    # 显示部分输出作为示例
    lines = output_str.split('\n')
    print(f"指标输出行数: {len(lines)}")
    print("前20行示例:")
    for i, line in enumerate(lines[:20]):
        if line.strip():
            print(f"{i+1}: {line}")
    
    return True


async def test_collectors():
    """测试专用收集器。"""
    print("\n=== 测试专用收集器 ===")
    
    # 测试连接池收集器
    print("\n--- 测试连接池收集器 ---")
    pool_collector = get_connection_pool_collector()
    
    # 更新连接池状态
    pool_collector.update_pool_status(
        pool_name="test_pool",
        database_type="mysql",
        active_connections=3,
        idle_connections=5,
        max_connections=10
    )
    
    # 记录连接获取
    pool_collector.record_connection_acquisition(
        pool_name="test_pool",
        database_type="mysql",
        wait_time=0.08,
        success=True
    )
    
    # 获取统计信息
    stats = pool_collector.get_pool_statistics()
    print(f"连接池统计: {stats}")
    
    # 测试查询性能收集器
    print("\n--- 测试查询性能收集器 ---")
    query_collector = get_query_performance_collector()
    
    # 使用上下文管理器跟踪查询
    with query_collector.track_query_execution(
        database_type="mysql",
        query_type="SELECT"
    ) as context:
        # 模拟查询执行
        await asyncio.sleep(0.1)
        context.result_rows = 50
    
    # 获取活跃查询信息
    active_queries = query_collector.get_active_queries_count()
    print(f"活跃查询数量: {active_queries}")
    
    # 测试API指标收集器
    print("\n--- 测试API指标收集器 ---")
    api_collector = get_api_metrics_collector()
    
    # 记录API请求
    api_collector.record_api_request(
        endpoint="query",
        method="POST",
        status_code=200,
        processing_time=0.25
    )
    
    api_collector.record_api_request(
        endpoint="health", 
        method="GET",
        status_code=200,
        processing_time=0.01
    )
    
    # 获取API统计
    api_stats = api_collector.get_api_statistics()
    print(f"API统计: {api_stats}")
    
    return True


async def main():
    """主测试函数。"""
    print("开始监控功能基础测试...")
    
    try:
        # 测试基本指标
        await test_basic_metrics()
        
        # 测试收集器
        await test_collectors()
        
        print("\n✅ 所有监控功能测试通过！")
        
        # 最终输出一些指标作为验证
        print("\n=== 最终指标输出示例 ===")
        registry = get_metrics_registry()
        output = registry.generate_metrics_output().decode('utf-8')
        
        # 只显示包含实际数值的指标行
        metric_lines = [line for line in output.split('\n') 
                       if line and not line.startswith('#') and '{' in line]
        
        print(f"实际指标数据行数: {len(metric_lines)}")
        print("指标数据示例:")
        for line in metric_lines[:10]:
            print(f"  {line}")
        
        if len(metric_lines) > 10:
            print(f"  ... 还有 {len(metric_lines) - 10} 行指标数据")
        
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)