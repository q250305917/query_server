"""
窗口函数使用示例

展示如何使用新实现的窗口函数功能进行各种数据分析查询
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from query_api.models.select import SelectField, SelectClause
from query_api.builders.select import SelectBuilder
from query_api.builders.window_helpers import WindowFunctionHelper
from query_api.models.enums import WindowFrameType, WindowFrameBound


def example_1_basic_ranking():
    """示例1: 基本排名功能"""
    print("=== 示例1: 员工薪资排名 ===")
    
    # 构建查询：为每个部门的员工按薪资排名
    fields = [
        SelectField(field="employee_id"),
        SelectField(field="name"),
        SelectField(field="department"),
        SelectField(field="salary"),
        
        # 部门内薪资排名
        WindowFunctionHelper.rank(
            field="salary",
            partition_by=["department"],
            order_by=[("salary", "DESC")],
            alias="dept_salary_rank"
        ),
        
        # 全公司薪资排名
        WindowFunctionHelper.dense_rank(
            field="salary",
            order_by=[("salary", "DESC")],
            alias="company_salary_rank"
        ),
        
        # 部门内序号
        WindowFunctionHelper.row_number(
            partition_by=["department"],
            order_by=[("hire_date", "ASC")],
            alias="dept_seniority"
        )
    ]
    
    select_clause = SelectClause(fields=fields)
    builder = SelectBuilder(quote_identifiers=True)
    sql = builder.build(select_clause)
    
    print("生成的SQL:")
    print(sql)
    print("\n" + "="*60 + "\n")


def example_2_time_series_analysis():
    """示例2: 时间序列分析"""
    print("=== 示例2: 销售数据时间序列分析 ===")
    
    fields = [
        SelectField(field="date"),
        SelectField(field="product_id"),
        SelectField(field="sales_amount"),
        
        # 获取前一天的销售额
        WindowFunctionHelper.lag(
            field="sales_amount",
            offset=1,
            default_value=0,
            partition_by=["product_id"],
            order_by=["date"],
            alias="previous_day_sales"
        ),
        
        # 获取后一天的销售额
        WindowFunctionHelper.lead(
            field="sales_amount",
            offset=1,
            partition_by=["product_id"], 
            order_by=["date"],
            alias="next_day_sales"
        ),
        
        # 7天移动平均
        WindowFunctionHelper.sum_window(
            field="sales_amount",
            partition_by=["product_id"],
            order_by=["date"],
            frame=WindowFunctionHelper.create_frame(
                frame_type=WindowFrameType.ROWS,
                start_bound=WindowFrameBound.PRECEDING,
                start_offset=6,  # 前6天
                end_bound=WindowFrameBound.CURRENT_ROW
            ),
            alias="seven_day_total"
        ),
        
        # 累计销售额
        WindowFunctionHelper.sum_window(
            field="sales_amount",
            partition_by=["product_id"],
            order_by=["date"],
            frame=WindowFunctionHelper.create_frame(
                frame_type=WindowFrameType.ROWS,
                start_bound=WindowFrameBound.UNBOUNDED_PRECEDING,
                end_bound=WindowFrameBound.CURRENT_ROW
            ),
            alias="cumulative_sales"
        )
    ]
    
    select_clause = SelectClause(fields=fields)
    builder = SelectBuilder(quote_identifiers=True)
    sql = builder.build(select_clause)
    
    print("生成的SQL:")
    print(sql.replace(", ", ",\n    "))  # 格式化输出
    print("\n" + "="*60 + "\n")


def example_3_advanced_analytics():
    """示例3: 高级分析场景"""
    print("=== 示例3: 用户行为分析 ===")
    
    fields = [
        SelectField(field="user_id"),
        SelectField(field="session_start"),
        SelectField(field="page_views"),
        SelectField(field="session_duration"),
        
        # 用户的第一次会话信息
        WindowFunctionHelper.first_value(
            field="session_start",
            partition_by=["user_id"],
            order_by=["session_start"],
            alias="first_session_date"
        ),
        
        # 用户的最新会话页面浏览数
        WindowFunctionHelper.last_value(
            field="page_views",
            partition_by=["user_id"],
            order_by=["session_start"],
            alias="latest_page_views"
        ),
        
        # 滑动窗口：最近3次会话的平均时长
        WindowFunctionHelper.sum_window(
            field="session_duration",
            partition_by=["user_id"],
            order_by=["session_start"],
            frame=WindowFunctionHelper.create_frame(
                frame_type=WindowFrameType.ROWS,
                start_bound=WindowFrameBound.PRECEDING,
                start_offset=2,
                end_bound=WindowFrameBound.CURRENT_ROW
            ),
            alias="recent_3_sessions_duration"
        ),
        
        # 会话序号（按时间排序）
        WindowFunctionHelper.row_number(
            partition_by=["user_id"],
            order_by=["session_start"],
            alias="session_number"
        )
    ]
    
    select_clause = SelectClause(fields=fields)
    builder = SelectBuilder(quote_identifiers=True)
    sql = builder.build(select_clause)
    
    print("生成的SQL:")
    print(sql.replace(", ", ",\n    "))
    print("\n" + "="*60 + "\n")


def example_4_business_metrics():
    """示例4: 业务指标计算"""
    print("=== 示例4: 月度业务指标 ===")
    
    fields = [
        SelectField(field="year_month"),
        SelectField(field="region"),
        SelectField(field="revenue"),
        SelectField(field="costs"),
        
        # 环比增长率计算基础：上月收入
        WindowFunctionHelper.lag(
            field="revenue",
            offset=1,
            partition_by=["region"],
            order_by=["year_month"],
            alias="last_month_revenue"
        ),
        
        # 年初至今累计收入
        WindowFunctionHelper.sum_window(
            field="revenue",
            partition_by=["region"],
            order_by=["year_month"],
            frame=WindowFunctionHelper.create_frame(
                frame_type=WindowFrameType.ROWS,
                start_bound=WindowFrameBound.UNBOUNDED_PRECEDING,
                end_bound=WindowFrameBound.CURRENT_ROW
            ),
            alias="ytd_revenue"
        ),
        
        # 区域收入排名（当月）
        WindowFunctionHelper.rank(
            field="revenue",
            order_by=[("revenue", "DESC")],
            alias="revenue_rank_all_regions"
        ),
        
        # 12个月移动平均
        WindowFunctionHelper.sum_window(
            field="revenue",
            partition_by=["region"],
            order_by=["year_month"],
            frame=WindowFunctionHelper.create_frame(
                frame_type=WindowFrameType.ROWS,
                start_bound=WindowFrameBound.PRECEDING,
                start_offset=11,  # 前11个月 + 当前月 = 12个月
                end_bound=WindowFrameBound.CURRENT_ROW
            ),
            alias="twelve_month_total"
        )
    ]
    
    select_clause = SelectClause(fields=fields)
    builder = SelectBuilder(quote_identifiers=True)
    sql = builder.build(select_clause)
    
    print("生成的SQL:")
    print(sql.replace(", ", ",\n    "))
    print("\n" + "="*60 + "\n")


def example_5_cross_datasource_compatibility():
    """示例5: 跨数据源兼容性展示"""
    print("=== 示例5: 跨数据源兼容性 ===")
    
    from query_api.dialect.window_dialect_adapter import WindowDialectAdapter
    from query_api.models.enums import DataSourceType
    
    # 创建一个包含可能有兼容性问题的窗口函数
    window_field = WindowFunctionHelper.dense_rank(
        field="score",
        order_by=[("score", "DESC")],
        alias="score_rank"
    )
    
    # 测试不同数据源的SQL生成
    datasources = [
        (DataSourceType.MYSQL, "MySQL"),
        (DataSourceType.CLICKHOUSE, "ClickHouse"),
        (DataSourceType.POSTGRESQL, "PostgreSQL"),
        (DataSourceType.DORIS, "Doris")
    ]
    
    for datasource, name in datasources:
        print(f"{name}:")
        
        # 创建适配器
        adapter = WindowDialectAdapter(datasource)
        
        # 检查兼容性
        warnings = adapter.validate_window_function(window_field.window_function)
        if warnings:
            print(f"  ⚠️  兼容性警告: {'; '.join(warnings)}")
        
        # 生成适配的SQL
        adapted_builder = adapter.create_adapted_builder()
        sql = adapted_builder.build_window_function(window_field.window_function)
        print(f"  SQL: {sql}")
        
        # 获取优化建议
        hints = adapter.get_optimized_sql_hints(window_field.window_function)
        if hints:
            print(f"  💡 优化建议: {'; '.join(hints)}")
        
        print()


def main():
    """运行所有示例"""
    print("窗口函数使用示例\n")
    print("本示例展示了如何使用新实现的窗口函数功能进行各种数据分析查询")
    print("="*80 + "\n")
    
    example_1_basic_ranking()
    example_2_time_series_analysis()
    example_3_advanced_analytics()
    example_4_business_metrics()
    example_5_cross_datasource_compatibility()
    
    print("🎉 所有示例展示完成！")
    print("\n使用建议:")
    print("1. 从简单的排名函数开始，逐步使用更复杂的功能")
    print("2. 注意窗口框架的使用，ROWS框架通常比RANGE框架兼容性更好")
    print("3. 在生产环境使用前，先在目标数据源上测试兼容性")
    print("4. 利用WindowFunctionHelper辅助工具简化开发")


if __name__ == "__main__":
    main()