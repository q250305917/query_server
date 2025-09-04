"""
窗口函数性能测试和跨数据源兼容性验证

测试窗口函数的性能表现和不同数据源的兼容性
"""

import sys
import os
import time
from typing import List, Dict, Any

sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from query_api.models.window_functions import WindowFunctionCall, WindowSpec
from query_api.models.ordering import OrderByField
from query_api.models.enums import WindowFunction, SortDirection, DataSourceType, WindowFrameType, WindowFrameBound
from query_api.builders.window_functions import WindowFunctionBuilder
from query_api.builders.window_helpers import WindowFunctionHelper
from query_api.builders.select import SelectBuilder
from query_api.models.select import SelectClause, SelectField
from query_api.dialect.window_dialect_adapter import (
    WindowDialectAdapter, WindowCompatibilityChecker
)


def performance_test_sql_generation():
    """测试SQL生成性能"""
    print("=== 窗口函数SQL生成性能测试 ===\n")
    
    builder = WindowFunctionBuilder(quote_identifiers=True)
    
    # 创建一个复杂的窗口函数列表
    window_functions = []
    
    # 生成100个不同的窗口函数
    for i in range(100):
        window_call = WindowFunctionCall(
            function=WindowFunction.ROW_NUMBER if i % 4 == 0 
                     else WindowFunction.RANK if i % 4 == 1
                     else WindowFunction.LAG if i % 4 == 2
                     else WindowFunction.SUM_WINDOW,
            field="amount" if i % 4 != 0 else None,
            arguments=[1] if i % 4 == 2 else None,
            window_spec=WindowSpec(
                partition_by=WindowFunctionHelper._build_window_spec(
                    partition_by=[f"field_{j}" for j in range(i % 3 + 1)]
                ).partition_by,
                order_by=WindowFunctionHelper._build_window_spec(
                    order_by=[f"order_field_{j}" for j in range(i % 2 + 1)]
                ).order_by
            ),
            alias=f"window_func_{i}"
        )
        window_functions.append(window_call)
    
    # 测试SQL生成性能
    start_time = time.time()
    
    sql_results = []
    for window_call in window_functions:
        sql = builder.build_window_function(window_call)
        sql_results.append(sql)
    
    end_time = time.time()
    generation_time = end_time - start_time
    
    print(f"生成了 {len(window_functions)} 个窗口函数SQL")
    print(f"总耗时: {generation_time:.4f} 秒")
    print(f"平均每个SQL生成耗时: {generation_time/len(window_functions)*1000:.2f} 毫秒")
    print(f"生成速度: {len(window_functions)/generation_time:.0f} SQL/秒")
    
    # 显示几个生成的SQL示例
    print(f"\n示例生成的SQL（前3个）:")
    for i, sql in enumerate(sql_results[:3]):
        print(f"{i+1}. {sql}")
    
    print()


def performance_test_select_building():
    """测试复杂SELECT语句构建性能"""
    print("=== 复杂SELECT构建性能测试 ===\n")
    
    select_builder = SelectBuilder(quote_identifiers=True)
    
    # 创建包含多种字段类型的复杂SELECT
    start_time = time.time()
    
    for iteration in range(50):  # 50次构建测试
        fields = []
        
        # 普通字段
        for i in range(5):
            fields.append(SelectField(field=f"field_{iteration}_{i}"))
        
        # 窗口函数字段
        for i in range(10):
            window_field = WindowFunctionHelper.row_number(
                partition_by=[f"partition_{iteration}_{i%3}"],
                order_by=[f"order_{iteration}_{i%2}"],
                alias=f"window_{iteration}_{i}"
            )
            fields.append(window_field)
        
        select_clause = SelectClause(fields=fields)
        sql = select_builder.build(select_clause)
    
    end_time = time.time()
    build_time = end_time - start_time
    
    print(f"构建了 50 个复杂SELECT语句（每个包含15个字段）")
    print(f"总耗时: {build_time:.4f} 秒")
    print(f"平均每个SELECT构建耗时: {build_time/50*1000:.2f} 毫秒")
    print(f"构建速度: {50/build_time:.0f} SELECT/秒")
    print()


def compatibility_validation():
    """跨数据源兼容性验证"""
    print("=== 跨数据源兼容性验证 ===\n")
    
    # 测试所有数据源的兼容性
    datasources = [
        DataSourceType.CLICKHOUSE,
        DataSourceType.MYSQL,
        DataSourceType.POSTGRESQL,
        DataSourceType.DORIS
    ]
    
    # 测试函数列表
    test_functions = [
        WindowFunction.ROW_NUMBER,
        WindowFunction.RANK,
        WindowFunction.DENSE_RANK,
        WindowFunction.LAG,
        WindowFunction.LEAD,
        WindowFunction.FIRST_VALUE,
        WindowFunction.LAST_VALUE,
        WindowFunction.NTH_VALUE,
        WindowFunction.SUM_WINDOW,
        WindowFunction.AVG_WINDOW,
        WindowFunction.COUNT_WINDOW,
        WindowFunction.MIN_WINDOW,
        WindowFunction.MAX_WINDOW
    ]
    
    compatibility_results = {}
    
    for datasource in datasources:
        adapter = WindowDialectAdapter(datasource)
        compatibility_results[datasource] = {}
        
        print(f"{datasource.value.upper()} 兼容性:")
        
        full_support = 0
        partial_support = 0
        limited_support = 0
        no_support = 0
        
        for func in test_functions:
            support = adapter.check_window_function_support(func)
            compatibility_results[datasource][func] = support
            
            if support.value == "full":
                full_support += 1
                status = "✅"
            elif support.value == "partial":
                partial_support += 1
                status = "🔸"
            elif support.value == "limited":
                limited_support += 1
                status = "⚠️"
            else:
                no_support += 1
                status = "❌"
            
            print(f"  {status} {func.value:<15} - {support.value}")
        
        print(f"  汇总: 完全支持={full_support}, 部分支持={partial_support}, 有限支持={limited_support}, 不支持={no_support}")
        print()
    
    return compatibility_results


def test_cross_datasource_sql_generation():
    """测试跨数据源SQL生成"""
    print("=== 跨数据源SQL生成测试 ===\n")
    
    # 创建一个测试窗口函数
    test_functions = [
        (WindowFunction.ROW_NUMBER, None, [], "row_num"),
        (WindowFunction.DENSE_RANK, "score", [], "score_rank"),
        (WindowFunction.LAG, "amount", [1, 0], "prev_amount"),
        (WindowFunction.FIRST_VALUE, "name", [], "first_name")
    ]
    
    datasources = [DataSourceType.CLICKHOUSE, DataSourceType.MYSQL]
    
    for func, field, args, alias in test_functions:
        print(f"测试函数: {func.value}")
        
        window_call = WindowFunctionCall(
            function=func,
            field=field,
            arguments=args if args else None,
            window_spec=WindowSpec(
                partition_by=WindowFunctionHelper._build_window_spec(
                    partition_by=["user_id"]
                ).partition_by,
                order_by=WindowFunctionHelper._build_window_spec(
                    order_by=["created_at"]
                ).order_by
            ),
            alias=alias
        )
        
        for datasource in datasources:
            adapter = WindowDialectAdapter(datasource)
            adapted_builder = adapter.create_adapted_builder()
            
            sql = adapted_builder.build_window_function(window_call)
            print(f"  {datasource.value}: {sql}")
        
        print()


def performance_bottleneck_analysis():
    """性能瓶颈分析"""
    print("=== 性能瓶颈分析 ===\n")
    
    # 测试不同复杂度的窗口函数性能
    complexity_tests = [
        ("简单窗口函数", 1, 1, 0),  # 1个分区字段，1个排序字段，0个框架
        ("中等复杂度", 3, 2, 0),   # 3个分区字段，2个排序字段，0个框架
        ("高复杂度", 5, 3, 1),     # 5个分区字段，3个排序字段，1个框架
        ("极高复杂度", 10, 5, 1),   # 10个分区字段，5个排序字段，1个框架
    ]
    
    builder = WindowFunctionBuilder(quote_identifiers=True)
    
    for test_name, partition_count, order_count, frame_count in complexity_tests:
        print(f"{test_name} (分区字段:{partition_count}, 排序字段:{order_count}, 框架:{frame_count}):")
        
        # 创建测试窗口函数
        partition_by = [f"partition_{i}" for i in range(partition_count)]
        order_by = [(f"order_{i}", "ASC") for i in range(order_count)]
        
        frame = None
        if frame_count > 0:
            frame = WindowFunctionHelper.create_frame(
                frame_type=WindowFrameType.ROWS,
                start_bound=WindowFrameBound.UNBOUNDED_PRECEDING,
                end_bound=WindowFrameBound.CURRENT_ROW
            )
        
        window_field = WindowFunctionHelper.sum_window(
            field="amount",
            partition_by=partition_by,
            order_by=order_by,
            frame=frame,
            alias="test_sum"
        )
        
        # 性能测试
        iterations = 1000
        start_time = time.time()
        
        for _ in range(iterations):
            sql = builder.build_window_function(window_field.window_function)
        
        end_time = time.time()
        avg_time = (end_time - start_time) / iterations * 1000  # 毫秒
        
        print(f"  平均生成时间: {avg_time:.3f} 毫秒")
        print(f"  示例SQL: {sql[:100]}...")
        print()


def memory_usage_test():
    """内存使用测试"""
    print("=== 内存使用测试 ===\n")
    
    import gc
    import tracemalloc
    
    # 开始内存跟踪
    tracemalloc.start()
    
    # 创建大量窗口函数对象
    window_functions = []
    
    print("创建1000个窗口函数对象...")
    
    for i in range(1000):
        window_field = WindowFunctionHelper.sum_window(
            field=f"amount_{i}",
            partition_by=[f"partition_{j}" for j in range(i % 5 + 1)],
            order_by=[f"order_{j}" for j in range(i % 3 + 1)],
            alias=f"sum_{i}"
        )
        window_functions.append(window_field)
    
    # 获取内存使用情况
    current, peak = tracemalloc.get_traced_memory()
    
    print(f"当前内存使用: {current / 1024 / 1024:.2f} MB")
    print(f"峰值内存使用: {peak / 1024 / 1024:.2f} MB")
    print(f"平均每个对象内存: {current / 1000 / 1024:.2f} KB")
    
    # 清理
    del window_functions
    gc.collect()
    
    current_after, _ = tracemalloc.get_traced_memory()
    print(f"清理后内存使用: {current_after / 1024 / 1024:.2f} MB")
    print(f"释放内存: {(current - current_after) / 1024 / 1024:.2f} MB")
    
    tracemalloc.stop()
    print()


def generate_performance_report(compatibility_results: Dict):
    """生成性能报告"""
    print("=== 性能和兼容性报告 ===\n")
    
    print("1. 兼容性总结:")
    
    for datasource, functions in compatibility_results.items():
        full_count = sum(1 for support in functions.values() if support.value == "full")
        total_count = len(functions)
        compatibility_rate = full_count / total_count * 100
        
        print(f"   {datasource.value}: {full_count}/{total_count} 函数完全支持 ({compatibility_rate:.1f}%)")
    
    print("\n2. 推荐的优化策略:")
    print("   - 对于ClickHouse: 避免使用RANGE框架，优先使用ROWS框架")
    print("   - 对于MySQL: 限制分区字段数量以提升性能")
    print("   - 对于所有数据源: 在大数据集上使用窗口函数时考虑适当的索引")
    print("   - 建议按查询复杂度分级使用窗口函数")
    
    print("\n3. 最佳实践:")
    print("   - 优先使用标准窗口函数（ROW_NUMBER, RANK等）获得最好的跨平台兼容性")
    print("   - 在使用高级功能（如NTH_VALUE）前检查目标数据源的支持情况")
    print("   - 使用窗口函数辅助工具简化代码并减少错误")
    print("   - 在生产环境中验证窗口函数的性能表现")
    
    print()


def main():
    """主测试函数"""
    print("开始窗口函数性能测试和兼容性验证...\n")
    
    try:
        # 性能测试
        performance_test_sql_generation()
        performance_test_select_building()
        
        # 兼容性验证
        compatibility_results = compatibility_validation()
        test_cross_datasource_sql_generation()
        
        # 高级性能分析
        performance_bottleneck_analysis()
        memory_usage_test()
        
        # 生成报告
        generate_performance_report(compatibility_results)
        
        print("✅ 所有性能测试和兼容性验证完成！")
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()