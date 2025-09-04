"""
窗口函数基础功能测试

测试基础窗口函数的模型创建和SQL生成功能
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from query_api.models.window_functions import (
    WindowFunctionCall, WindowSpec, PartitionByField, WindowSelectField
)
from query_api.models.ordering import OrderByField
from query_api.models.enums import WindowFunction, SortDirection
from query_api.builders.window_functions import WindowFunctionBuilder
from query_api.builders.window_helpers import WindowFunctionHelper
from query_api.builders.select import SelectBuilder
from query_api.models.select import SelectClause


def test_basic_window_functions():
    """测试基础窗口函数：ROW_NUMBER, RANK, DENSE_RANK"""
    print("=== 测试基础窗口函数 ===\n")
    
    builder = WindowFunctionBuilder(quote_identifiers=True)
    
    # 测试 ROW_NUMBER()
    print("1. 测试 ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY created_at)")
    
    window_spec = WindowSpec(
        partition_by=[PartitionByField(field="user_id")],
        order_by=[OrderByField(field="created_at", direction=SortDirection.ASC)]
    )
    
    row_number_call = WindowFunctionCall(
        function=WindowFunction.ROW_NUMBER,
        window_spec=window_spec,
        alias="row_num"
    )
    
    sql = builder.build_window_function(row_number_call)
    print(f"生成SQL: {sql}")
    print()
    
    # 测试 RANK()
    print("2. 测试 RANK(salary) OVER (PARTITION BY department ORDER BY salary DESC)")
    
    rank_spec = WindowSpec(
        partition_by=[PartitionByField(field="department")],
        order_by=[OrderByField(field="salary", direction=SortDirection.DESC)]
    )
    
    rank_call = WindowFunctionCall(
        function=WindowFunction.RANK,
        field="salary",
        window_spec=rank_spec,
        alias="salary_rank"
    )
    
    sql = builder.build_window_function(rank_call)
    print(f"生成SQL: {sql}")
    print()
    
    # 测试 DENSE_RANK()
    print("3. 测试 DENSE_RANK(score) OVER (ORDER BY score DESC)")
    
    dense_rank_spec = WindowSpec(
        order_by=[OrderByField(field="score", direction=SortDirection.DESC)]
    )
    
    dense_rank_call = WindowFunctionCall(
        function=WindowFunction.DENSE_RANK,
        field="score",
        window_spec=dense_rank_spec,
        alias="score_dense_rank"
    )
    
    sql = builder.build_window_function(dense_rank_call)
    print(f"生成SQL: {sql}")
    print()


def test_analytical_window_functions():
    """测试分析窗口函数：LAG, LEAD, FIRST_VALUE, LAST_VALUE"""
    print("=== 测试分析窗口函数 ===\n")
    
    builder = WindowFunctionBuilder(quote_identifiers=True)
    
    # 测试 LAG()
    print("1. 测试 LAG(amount, 1, 0) OVER (PARTITION BY account_id ORDER BY date)")
    
    lag_spec = WindowSpec(
        partition_by=[PartitionByField(field="account_id")],
        order_by=[OrderByField(field="date", direction=SortDirection.ASC)]
    )
    
    lag_call = WindowFunctionCall(
        function=WindowFunction.LAG,
        field="amount",
        arguments=[1, 0],
        window_spec=lag_spec,
        alias="prev_amount"
    )
    
    sql = builder.build_window_function(lag_call)
    print(f"生成SQL: {sql}")
    print()
    
    # 测试 LEAD()
    print("2. 测试 LEAD(price, 2) OVER (ORDER BY date)")
    
    lead_spec = WindowSpec(
        order_by=[OrderByField(field="date", direction=SortDirection.ASC)]
    )
    
    lead_call = WindowFunctionCall(
        function=WindowFunction.LEAD,
        field="price",
        arguments=[2],
        window_spec=lead_spec,
        alias="next_price"
    )
    
    sql = builder.build_window_function(lead_call)
    print(f"生成SQL: {sql}")
    print()
    
    # 测试 FIRST_VALUE()
    print("3. 测试 FIRST_VALUE(name) OVER (PARTITION BY group_id ORDER BY priority)")
    
    first_value_spec = WindowSpec(
        partition_by=[PartitionByField(field="group_id")],
        order_by=[OrderByField(field="priority", direction=SortDirection.ASC)]
    )
    
    first_value_call = WindowFunctionCall(
        function=WindowFunction.FIRST_VALUE,
        field="name",
        window_spec=first_value_spec,
        alias="first_name"
    )
    
    sql = builder.build_window_function(first_value_call)
    print(f"生成SQL: {sql}")
    print()


def test_window_helpers():
    """测试窗口函数辅助工具"""
    print("=== 测试窗口函数辅助工具 ===\n")
    
    select_builder = SelectBuilder(quote_identifiers=True)
    
    # 使用辅助工具创建 ROW_NUMBER
    print("1. 使用辅助工具创建 ROW_NUMBER")
    
    row_number_field = WindowFunctionHelper.row_number(
        partition_by=["user_id"],
        order_by=[("created_at", "ASC")],
        alias="row_num"
    )
    
    # 创建完整的 SELECT 子句
    select_clause = SelectClause(fields=[row_number_field])
    sql = select_builder.build(select_clause)
    print(f"生成SQL: {sql}")
    print()
    
    # 使用辅助工具创建 LAG
    print("2. 使用辅助工具创建 LAG")
    
    lag_field = WindowFunctionHelper.lag(
        field="amount",
        offset=1,
        default_value=0,
        partition_by=["account_id"],
        order_by=["date"],
        alias="prev_amount"
    )
    
    select_clause = SelectClause(fields=[lag_field])
    sql = select_builder.build(select_clause)
    print(f"生成SQL: {sql}")
    print()
    
    # 使用辅助工具创建 SUM 窗口函数
    print("3. 使用辅助工具创建累计求和")
    
    sum_field = WindowFunctionHelper.sum_window(
        field="amount",
        partition_by=["account_id"],
        order_by=["date"],
        alias="running_total"
    )
    
    select_clause = SelectClause(fields=[sum_field])
    sql = select_builder.build(select_clause)
    print(f"生成SQL: {sql}")
    print()


def test_multiple_window_functions():
    """测试多个窗口函数在同一SELECT中的使用"""
    print("=== 测试多个窗口函数组合 ===\n")
    
    from query_api.models.select import SelectField
    
    select_builder = SelectBuilder(quote_identifiers=True)
    
    # 创建多个字段：普通字段 + 多个窗口函数
    fields = [
        # 普通字段
        SelectField(field="user_id"),
        SelectField(field="amount"),
        SelectField(field="created_at"),
        
        # 窗口函数字段
        WindowFunctionHelper.row_number(
            partition_by=["user_id"],
            order_by=["created_at"],
            alias="row_num"
        ),
        
        WindowFunctionHelper.lag(
            field="amount",
            offset=1,
            partition_by=["user_id"],
            order_by=["created_at"],
            alias="prev_amount"
        ),
        
        WindowFunctionHelper.sum_window(
            field="amount",
            partition_by=["user_id"],
            order_by=["created_at"],
            alias="running_total"
        )
    ]
    
    select_clause = SelectClause(fields=fields)
    sql = select_builder.build(select_clause)
    
    print("完整的SELECT语句：")
    print(sql)
    print()


if __name__ == "__main__":
    print("开始测试窗口函数功能...\n")
    
    try:
        test_basic_window_functions()
        test_analytical_window_functions()
        test_window_helpers()
        test_multiple_window_functions()
        
        print("✅ 所有窗口函数测试通过！")
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()