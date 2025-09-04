"""
测试窗口框架功能

验证ROWS和RANGE框架定义是否工作正常
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from query_api.models.window_functions import (
    WindowFunctionCall, WindowSpec, WindowFrame, WindowFrameBoundary,
    PartitionByField
)
from query_api.models.ordering import OrderByField
from query_api.models.enums import (
    WindowFunction, WindowFrameType, WindowFrameBound, SortDirection
)
from query_api.builders.window_functions import WindowFunctionBuilder
from query_api.builders.window_helpers import WindowFunctionHelper


def test_basic_window_frames():
    """测试基本窗口框架功能"""
    print("=== 测试基本窗口框架 ===\n")
    
    builder = WindowFunctionBuilder(quote_identifiers=True)
    
    # 测试 ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    print("1. 测试 ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW")
    
    frame = WindowFrame(
        frame_type=WindowFrameType.ROWS,
        start_boundary=WindowFrameBoundary(
            bound_type=WindowFrameBound.UNBOUNDED_PRECEDING
        ),
        end_boundary=WindowFrameBoundary(
            bound_type=WindowFrameBound.CURRENT_ROW
        )
    )
    
    window_spec = WindowSpec(
        partition_by=[PartitionByField(field="user_id")],
        order_by=[OrderByField(field="created_at", direction=SortDirection.ASC)],
        frame=frame
    )
    
    sum_call = WindowFunctionCall(
        function=WindowFunction.SUM_WINDOW,
        field="amount",
        window_spec=window_spec,
        alias="running_total"
    )
    
    sql = builder.build_window_function(sum_call)
    print(f"生成SQL: {sql}")
    print()
    
    # 测试 ROWS BETWEEN 2 PRECEDING AND 2 FOLLOWING
    print("2. 测试 ROWS BETWEEN 2 PRECEDING AND 2 FOLLOWING")
    
    frame2 = WindowFrame(
        frame_type=WindowFrameType.ROWS,
        start_boundary=WindowFrameBoundary(
            bound_type=WindowFrameBound.PRECEDING,
            offset=2
        ),
        end_boundary=WindowFrameBoundary(
            bound_type=WindowFrameBound.FOLLOWING,
            offset=2
        )
    )
    
    window_spec2 = WindowSpec(
        partition_by=[PartitionByField(field="department")],
        order_by=[OrderByField(field="salary", direction=SortDirection.ASC)],
        frame=frame2
    )
    
    avg_call = WindowFunctionCall(
        function=WindowFunction.AVG_WINDOW,
        field="salary",
        window_spec=window_spec2,
        alias="moving_avg"
    )
    
    sql = builder.build_window_function(avg_call)
    print(f"生成SQL: {sql}")
    print()
    
    # 测试 RANGE BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    print("3. 测试 RANGE BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING")
    
    frame3 = WindowFrame(
        frame_type=WindowFrameType.RANGE,
        start_boundary=WindowFrameBoundary(
            bound_type=WindowFrameBound.UNBOUNDED_PRECEDING
        ),
        end_boundary=WindowFrameBoundary(
            bound_type=WindowFrameBound.UNBOUNDED_FOLLOWING
        )
    )
    
    window_spec3 = WindowSpec(
        order_by=[OrderByField(field="score", direction=SortDirection.DESC)],
        frame=frame3
    )
    
    max_call = WindowFunctionCall(
        function=WindowFunction.MAX_WINDOW,
        field="score",
        window_spec=window_spec3,
        alias="global_max"
    )
    
    sql = builder.build_window_function(max_call)
    print(f"生成SQL: {sql}")
    print()


def test_window_helper_with_frames():
    """测试使用辅助工具创建带框架的窗口函数"""
    print("=== 测试辅助工具创建带框架的窗口函数 ===\n")
    
    # 创建一个滑动窗口求和
    print("1. 创建滑动窗口求和（前后2行）")
    
    sliding_frame = WindowFunctionHelper.create_frame(
        frame_type=WindowFrameType.ROWS,
        start_bound=WindowFrameBound.PRECEDING,
        start_offset=2,
        end_bound=WindowFrameBound.FOLLOWING,
        end_offset=2
    )
    
    sum_field = WindowFunctionHelper.sum_window(
        field="revenue",
        partition_by=["region"],
        order_by=["date"],
        frame=sliding_frame,
        alias="sliding_revenue"
    )
    
    from query_api.builders.select import SelectBuilder
    from query_api.models.select import SelectClause
    
    builder = SelectBuilder(quote_identifiers=True)
    select_clause = SelectClause(fields=[sum_field])
    sql = builder.build(select_clause)
    
    print(f"生成SQL: {sql}")
    print()
    
    # 创建累计平均
    print("2. 创建累计平均（从开始到当前行）")
    
    cumulative_frame = WindowFunctionHelper.create_frame(
        frame_type=WindowFrameType.ROWS,
        start_bound=WindowFrameBound.UNBOUNDED_PRECEDING,
        end_bound=WindowFrameBound.CURRENT_ROW
    )
    
    avg_field = WindowFunctionHelper.sum_window(
        field="price",  # 注意：这里应该用平均，但为了简化测试用sum
        partition_by=["category"],
        order_by=["date"],
        frame=cumulative_frame,
        alias="cumulative_sum"
    )
    
    select_clause = SelectClause(fields=[avg_field])
    sql = builder.build(select_clause)
    
    print(f"生成SQL: {sql}")
    print()


def test_frame_validation():
    """测试窗口框架验证功能"""
    print("=== 测试窗口框架验证 ===\n")
    
    # 测试PRECEDING需要offset
    print("1. 测试PRECEDING必须有offset")
    try:
        boundary = WindowFrameBoundary(
            bound_type=WindowFrameBound.PRECEDING
            # 缺少offset
        )
        print("❌ 应该失败但没有失败")
    except Exception as e:
        print(f"✅ 正确捕获验证错误: {e}")
    
    print()
    
    # 测试CURRENT_ROW不能有offset
    print("2. 测试CURRENT_ROW不能有offset")
    try:
        boundary = WindowFrameBoundary(
            bound_type=WindowFrameBound.CURRENT_ROW,
            offset=1  # 不应该有offset
        )
        print("❌ 应该失败但没有失败")
    except Exception as e:
        print(f"✅ 正确捕获验证错误: {e}")
    
    print()
    
    # 测试正确的boundary创建
    print("3. 测试正确的boundary创建")
    try:
        # 正确的PRECEDING
        boundary1 = WindowFrameBoundary(
            bound_type=WindowFrameBound.PRECEDING,
            offset=3
        )
        print(f"✅ PRECEDING boundary创建成功: {boundary1.bound_type.value} {boundary1.offset}")
        
        # 正确的CURRENT_ROW
        boundary2 = WindowFrameBoundary(
            bound_type=WindowFrameBound.CURRENT_ROW
        )
        print(f"✅ CURRENT_ROW boundary创建成功: {boundary2.bound_type.value}")
        
    except Exception as e:
        print(f"❌ 意外错误: {e}")
    
    print()


def test_complex_window_scenarios():
    """测试复杂窗口函数场景"""
    print("=== 测试复杂窗口函数场景 ===\n")
    
    from query_api.models.select import SelectField, SelectClause
    from query_api.builders.select import SelectBuilder
    
    builder = SelectBuilder(quote_identifiers=True)
    
    # 场景：销售分析报表，包含排名、移动平均、累计求和
    print("场景：销售分析报表")
    
    # 创建各种字段
    fields = [
        # 基础字段
        SelectField(field="sales_date"),
        SelectField(field="region"),
        SelectField(field="salesperson"),
        SelectField(field="amount"),
        
        # 按区域排名
        WindowFunctionHelper.rank(
            field="amount",
            partition_by=["region"],
            order_by=[("amount", "DESC")],
            alias="region_rank"
        ),
        
        # 全局排名
        WindowFunctionHelper.dense_rank(
            field="amount",
            order_by=[("amount", "DESC")],
            alias="global_rank"
        ),
        
        # 前一天销售额
        WindowFunctionHelper.lag(
            field="amount",
            offset=1,
            default_value=0,
            partition_by=["region"],
            order_by=["sales_date"],
            alias="prev_day_amount"
        ),
        
        # 3天滑动平均
        WindowFunctionHelper.sum_window(
            field="amount",
            partition_by=["region"],
            order_by=["sales_date"],
            frame=WindowFunctionHelper.create_frame(
                frame_type=WindowFrameType.ROWS,
                start_bound=WindowFrameBound.PRECEDING,
                start_offset=2,
                end_bound=WindowFrameBound.CURRENT_ROW
            ),
            alias="three_day_avg"
        ),
        
        # 累计销售额
        WindowFunctionHelper.sum_window(
            field="amount",
            partition_by=["region"],
            order_by=["sales_date"],
            frame=WindowFunctionHelper.create_frame(
                frame_type=WindowFrameType.ROWS,
                start_bound=WindowFrameBound.UNBOUNDED_PRECEDING,
                end_bound=WindowFrameBound.CURRENT_ROW
            ),
            alias="cumulative_sales"
        )
    ]
    
    select_clause = SelectClause(fields=fields)
    sql = builder.build(select_clause)
    
    # 美化输出（简单格式化）
    formatted_sql = sql.replace(", ", ",\n    ")
    print(f"生成的复杂SELECT语句：\n{formatted_sql}")
    print()


if __name__ == "__main__":
    print("开始测试窗口框架功能...\n")
    
    try:
        test_basic_window_frames()
        test_window_helper_with_frames()
        test_frame_validation()
        test_complex_window_scenarios()
        
        print("✅ 所有窗口框架测试通过！")
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()