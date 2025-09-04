"""
测试窗口函数方言适配功能

验证不同数据源的窗口函数兼容性处理
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from query_api.dialect.window_dialect_adapter import (
    WindowDialectAdapter, WindowFunctionSupport, WindowCompatibilityChecker
)
from query_api.models.enums import WindowFunction, WindowFrameType, DataSourceType
from query_api.models.window_functions import WindowFunctionCall, WindowSpec, WindowFrame, WindowFrameBoundary
from query_api.models.enums import WindowFrameBound
from query_api.builders.window_helpers import WindowFunctionHelper


def test_window_function_support():
    """测试窗口函数支持检查"""
    print("=== 测试窗口函数支持检查 ===\n")
    
    # 测试ClickHouse支持
    ch_adapter = WindowDialectAdapter(DataSourceType.CLICKHOUSE)
    
    print("1. ClickHouse窗口函数支持：")
    test_functions = [
        WindowFunction.ROW_NUMBER,
        WindowFunction.RANK,
        WindowFunction.LAG,
        WindowFunction.NTH_VALUE
    ]
    
    for func in test_functions:
        support = ch_adapter.check_window_function_support(func)
        print(f"   {func.value}: {support.value}")
    
    print()
    
    # 测试MySQL支持
    mysql_adapter = WindowDialectAdapter(DataSourceType.MYSQL)
    
    print("2. MySQL窗口函数支持：")
    for func in test_functions:
        support = mysql_adapter.check_window_function_support(func)
        print(f"   {func.value}: {support.value}")
    
    print()


def test_frame_support():
    """测试窗口框架支持检查"""
    print("=== 测试窗口框架支持 ===\n")
    
    adapters = [
        (DataSourceType.CLICKHOUSE, "ClickHouse"),
        (DataSourceType.MYSQL, "MySQL"),
        (DataSourceType.POSTGRESQL, "PostgreSQL"),
        (DataSourceType.DORIS, "Doris")
    ]
    
    frame_types = [WindowFrameType.ROWS, WindowFrameType.RANGE]
    
    for datasource, name in adapters:
        adapter = WindowDialectAdapter(datasource)
        print(f"{name}窗口框架支持：")
        
        for frame_type in frame_types:
            support = adapter.check_frame_support(frame_type)
            print(f"   {frame_type.value}: {support.value}")
        print()


def test_function_name_adaptation():
    """测试函数名称适配"""
    print("=== 测试函数名称适配 ===\n")
    
    adapters = [
        (DataSourceType.CLICKHOUSE, "ClickHouse"),
        (DataSourceType.MYSQL, "MySQL")
    ]
    
    test_functions = [
        WindowFunction.ROW_NUMBER,
        WindowFunction.DENSE_RANK,
        WindowFunction.FIRST_VALUE,
        WindowFunction.LAST_VALUE
    ]
    
    for datasource, name in adapters:
        adapter = WindowDialectAdapter(datasource)
        print(f"{name}函数名称映射：")
        
        for func in test_functions:
            adapted_name = adapter.get_adapted_function_name(func)
            print(f"   {func.value} -> {adapted_name}")
        print()


def test_window_function_validation():
    """测试窗口函数验证"""
    print("=== 测试窗口函数验证 ===\n")
    
    # 创建一个包含可能有兼容性问题的窗口函数调用
    window_call = WindowFunctionCall(
        function=WindowFunction.NTH_VALUE,  # 某些数据源部分支持
        field="amount",
        arguments=[2],
        window_spec=WindowSpec(
            partition_by=[],
            order_by=[],
            frame=WindowFrame(
                frame_type=WindowFrameType.RANGE,  # 可能有兼容性问题
                start_boundary=WindowFrameBoundary(
                    bound_type=WindowFrameBound.UNBOUNDED_PRECEDING
                )
            )
        ),
        alias="nth_amount"
    )
    
    # 测试不同数据源的验证结果
    datasources = [
        (DataSourceType.CLICKHOUSE, "ClickHouse"),
        (DataSourceType.MYSQL, "MySQL"),
        (DataSourceType.DORIS, "Doris")
    ]
    
    for datasource, name in datasources:
        adapter = WindowDialectAdapter(datasource)
        warnings = adapter.validate_window_function(window_call)
        
        print(f"{name}验证结果：")
        if warnings:
            for warning in warnings:
                print(f"   ⚠️  {warning}")
        else:
            print("   ✅ 无兼容性问题")
        print()


def test_compatibility_checker():
    """测试兼容性检查器"""
    print("=== 测试兼容性检查器 ===\n")
    
    # 测试查找兼容数据源
    print("1. 查找支持特定窗口函数的数据源：")
    
    test_functions = [
        WindowFunction.ROW_NUMBER,
        WindowFunction.NTH_VALUE,
        WindowFunction.LAG
    ]
    
    for func in test_functions:
        compatible_sources = WindowCompatibilityChecker.find_compatible_datasources(func)
        source_names = [ds.value for ds in compatible_sources]
        print(f"   {func.value}: {', '.join(source_names)}")
    
    print()
    
    # 测试获取替代实现建议
    print("2. 获取替代实现建议：")
    
    alternative_functions = [
        WindowFunction.DENSE_RANK,
        WindowFunction.FIRST_VALUE,
        WindowFunction.NTH_VALUE
    ]
    
    for func in alternative_functions:
        alternative = WindowCompatibilityChecker.get_alternative_implementations(
            func, DataSourceType.CLICKHOUSE
        )
        if alternative:
            print(f"   {func.value}: {alternative}")
        else:
            print(f"   {func.value}: 完全支持，无需替代")
    
    print()


def test_optimized_sql_generation():
    """测试优化的SQL生成"""
    print("=== 测试优化的SQL生成 ===\n")
    
    # 创建一个窗口函数
    sum_field = WindowFunctionHelper.sum_window(
        field="amount",
        partition_by=["user_id", "region", "category"],  # 多分区键
        order_by=["date"],
        alias="running_total"
    )
    
    window_call = sum_field.window_function
    
    # 获取不同数据源的优化建议
    datasources = [
        (DataSourceType.CLICKHOUSE, "ClickHouse"),
        (DataSourceType.MYSQL, "MySQL")
    ]
    
    for datasource, name in datasources:
        adapter = WindowDialectAdapter(datasource)
        hints = adapter.get_optimized_sql_hints(window_call)
        
        print(f"{name}优化建议：")
        if hints:
            for hint in hints:
                print(f"   💡 {hint}")
        else:
            print("   ✅ 无特殊优化建议")
        print()


def test_adapted_builder():
    """测试适配的构建器"""
    print("=== 测试适配的构建器 ===\n")
    
    # 创建一个可能需要函数名称适配的窗口函数
    from query_api.models.window_functions import WindowFunctionCall, WindowSpec
    from query_api.models.ordering import OrderByField
    from query_api.models.enums import SortDirection
    
    # DENSE_RANK 在某些数据源可能有不同的名称
    window_call = WindowFunctionCall(
        function=WindowFunction.DENSE_RANK,
        field="score",
        window_spec=WindowSpec(
            order_by=[OrderByField(field="score", direction=SortDirection.DESC)]
        ),
        alias="rank"
    )
    
    # 测试不同数据源的适配构建器
    datasources = [
        (DataSourceType.CLICKHOUSE, "ClickHouse"),
        (DataSourceType.MYSQL, "MySQL")
    ]
    
    for datasource, name in datasources:
        adapter = WindowDialectAdapter(datasource)
        builder = adapter.create_adapted_builder()
        
        sql = builder.build_window_function(window_call)
        print(f"{name}适配SQL: {sql}")
    
    print()


def test_compatibility_matrix():
    """测试兼容性矩阵"""
    print("=== 窗口函数兼容性矩阵 ===\n")
    
    matrix = WindowCompatibilityChecker.get_compatibility_matrix()
    
    # 显示部分矩阵（主要函数）
    main_functions = [
        WindowFunction.ROW_NUMBER,
        WindowFunction.RANK,
        WindowFunction.DENSE_RANK,
        WindowFunction.LAG,
        WindowFunction.LEAD,
        WindowFunction.NTH_VALUE
    ]
    
    datasources = [
        DataSourceType.CLICKHOUSE,
        DataSourceType.MYSQL,
        DataSourceType.POSTGRESQL,
        DataSourceType.DORIS
    ]
    
    # 打印表头
    print(f"{'Function':<15} {'ClickHouse':<12} {'MySQL':<12} {'PostgreSQL':<12} {'Doris':<12}")
    print("-" * 75)
    
    # 打印每个函数的支持情况
    for func in main_functions:
        row = f"{func.value:<15}"
        
        for ds in datasources:
            support = matrix.get(ds, {}).get(func, WindowFunctionSupport.NONE)
            # 简化显示
            display = {
                WindowFunctionSupport.FULL: "Full",
                WindowFunctionSupport.PARTIAL: "Partial",
                WindowFunctionSupport.LIMITED: "Limited",
                WindowFunctionSupport.NONE: "None"
            }
            row += f" {display[support]:<12}"
        
        print(row)
    
    print()


if __name__ == "__main__":
    print("开始测试窗口函数方言适配功能...\n")
    
    try:
        test_window_function_support()
        test_frame_support()
        test_function_name_adaptation()
        test_window_function_validation()
        test_compatibility_checker()
        test_optimized_sql_generation()
        test_adapted_builder()
        test_compatibility_matrix()
        
        print("✅ 所有方言适配测试通过！")
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()