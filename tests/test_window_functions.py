"""
窗口函数完整测试套件

包括单元测试、集成测试和边界情况测试，确保窗口函数功能的正确性和可靠性
"""

import unittest
import sys
import os
from typing import List

# 添加项目根目录到Python路径
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from query_api.models.window_functions import (
    WindowFunctionCall, WindowSpec, WindowFrame, WindowFrameBoundary,
    PartitionByField, WindowSelectField
)
from query_api.models.ordering import OrderByField
from query_api.models.enums import (
    WindowFunction, WindowFrameType, WindowFrameBound, SortDirection
)
from query_api.builders.window_functions import WindowFunctionBuilder
from query_api.builders.window_helpers import WindowFunctionHelper
from query_api.builders.select import SelectBuilder
from query_api.models.select import SelectClause, SelectField
from query_api.dialect.window_dialect_adapter import (
    WindowDialectAdapter, WindowFunctionSupport
)
from query_api.models.enums import DataSourceType


class TestWindowFunctionModels(unittest.TestCase):
    """测试窗口函数数据模型"""
    
    def test_window_frame_boundary_creation(self):
        """测试窗口框架边界创建"""
        # 测试UNBOUNDED_PRECEDING
        boundary1 = WindowFrameBoundary(
            bound_type=WindowFrameBound.UNBOUNDED_PRECEDING
        )
        self.assertEqual(boundary1.bound_type, WindowFrameBound.UNBOUNDED_PRECEDING)
        self.assertIsNone(boundary1.offset)
        
        # 测试PRECEDING with offset
        boundary2 = WindowFrameBoundary(
            bound_type=WindowFrameBound.PRECEDING,
            offset=3
        )
        self.assertEqual(boundary2.bound_type, WindowFrameBound.PRECEDING)
        self.assertEqual(boundary2.offset, 3)
    
    def test_window_frame_boundary_validation(self):
        """测试窗口框架边界验证"""
        # PRECEDING需要offset
        with self.assertRaises(Exception):
            WindowFrameBoundary(bound_type=WindowFrameBound.PRECEDING)
        
        # CURRENT_ROW不应该有offset
        with self.assertRaises(Exception):
            WindowFrameBoundary(
                bound_type=WindowFrameBound.CURRENT_ROW,
                offset=1
            )
    
    def test_window_spec_creation(self):
        """测试窗口规范创建"""
        window_spec = WindowSpec(
            partition_by=[PartitionByField(field="user_id")],
            order_by=[OrderByField(field="created_at", direction=SortDirection.ASC)]
        )
        
        self.assertEqual(len(window_spec.partition_by), 1)
        self.assertEqual(window_spec.partition_by[0].field, "user_id")
        self.assertEqual(len(window_spec.order_by), 1)
        self.assertEqual(window_spec.order_by[0].field, "created_at")
    
    def test_window_function_call_validation(self):
        """测试窗口函数调用验证"""
        window_spec = WindowSpec()
        
        # ROW_NUMBER不需要field参数
        row_number_call = WindowFunctionCall(
            function=WindowFunction.ROW_NUMBER,
            window_spec=window_spec
        )
        self.assertIsNone(row_number_call.field)
        
        # LAG需要field参数
        lag_call = WindowFunctionCall(
            function=WindowFunction.LAG,
            field="amount",
            window_spec=window_spec
        )
        self.assertEqual(lag_call.field, "amount")
        
        # LAG参数验证
        lag_with_args = WindowFunctionCall(
            function=WindowFunction.LAG,
            field="amount",
            arguments=[1, 0],
            window_spec=window_spec
        )
        self.assertEqual(lag_with_args.arguments, [1, 0])


class TestWindowFunctionBuilder(unittest.TestCase):
    """测试窗口函数构建器"""
    
    def setUp(self):
        """设置测试"""
        self.builder = WindowFunctionBuilder(quote_identifiers=True)
    
    def test_row_number_sql(self):
        """测试ROW_NUMBER SQL生成"""
        window_spec = WindowSpec(
            partition_by=[PartitionByField(field="user_id")],
            order_by=[OrderByField(field="created_at", direction=SortDirection.ASC)]
        )
        
        window_call = WindowFunctionCall(
            function=WindowFunction.ROW_NUMBER,
            window_spec=window_spec,
            alias="row_num"
        )
        
        sql = self.builder.build_window_function(window_call)
        expected = "ROW_NUMBER() OVER (PARTITION BY `user_id` ORDER BY `created_at` ASC) AS `row_num`"
        self.assertEqual(sql, expected)
    
    def test_lag_with_arguments_sql(self):
        """测试LAG带参数的SQL生成"""
        window_spec = WindowSpec(
            partition_by=[PartitionByField(field="account_id")],
            order_by=[OrderByField(field="date", direction=SortDirection.ASC)]
        )
        
        window_call = WindowFunctionCall(
            function=WindowFunction.LAG,
            field="amount",
            arguments=[1, 0],
            window_spec=window_spec,
            alias="prev_amount"
        )
        
        sql = self.builder.build_window_function(window_call)
        expected = "LAG(`amount`, 1, 0) OVER (PARTITION BY `account_id` ORDER BY `date` ASC) AS `prev_amount`"
        self.assertEqual(sql, expected)
    
    def test_window_frame_sql(self):
        """测试窗口框架SQL生成"""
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
            order_by=[OrderByField(field="date", direction=SortDirection.ASC)],
            frame=frame
        )
        
        window_call = WindowFunctionCall(
            function=WindowFunction.SUM_WINDOW,
            field="amount",
            window_spec=window_spec,
            alias="running_total"
        )
        
        sql = self.builder.build_window_function(window_call)
        expected = "SUM(`amount`) OVER (PARTITION BY `user_id` ORDER BY `date` ASC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS `running_total`"
        self.assertEqual(sql, expected)
    
    def test_no_partition_no_order(self):
        """测试没有分区和排序的窗口函数"""
        window_spec = WindowSpec()
        
        window_call = WindowFunctionCall(
            function=WindowFunction.RANK,
            field="score",
            window_spec=window_spec,
            alias="global_rank"
        )
        
        sql = self.builder.build_window_function(window_call)
        expected = "RANK(`score`) OVER () AS `global_rank`"
        self.assertEqual(sql, expected)


class TestWindowFunctionHelper(unittest.TestCase):
    """测试窗口函数辅助工具"""
    
    def test_row_number_helper(self):
        """测试ROW_NUMBER辅助方法"""
        window_field = WindowFunctionHelper.row_number(
            partition_by=["user_id"],
            order_by=[("created_at", "ASC")],
            alias="row_num"
        )
        
        self.assertIsInstance(window_field, WindowSelectField)
        self.assertEqual(window_field.window_function.function, WindowFunction.ROW_NUMBER)
        self.assertEqual(window_field.window_function.alias, "row_num")
    
    def test_lag_helper(self):
        """测试LAG辅助方法"""
        window_field = WindowFunctionHelper.lag(
            field="amount",
            offset=2,
            default_value="NULL",
            partition_by=["account_id"],
            order_by=["date"],
            alias="prev_amount"
        )
        
        self.assertEqual(window_field.window_function.function, WindowFunction.LAG)
        self.assertEqual(window_field.window_function.field, "amount")
        self.assertEqual(window_field.window_function.arguments, [2, "NULL"])
    
    def test_sum_window_helper(self):
        """测试SUM窗口函数辅助方法"""
        frame = WindowFunctionHelper.create_frame(
            frame_type=WindowFrameType.ROWS,
            start_bound=WindowFrameBound.PRECEDING,
            start_offset=2,
            end_bound=WindowFrameBound.CURRENT_ROW
        )
        
        window_field = WindowFunctionHelper.sum_window(
            field="amount",
            partition_by=["region"],
            order_by=["date"],
            frame=frame,
            alias="moving_sum"
        )
        
        self.assertEqual(window_field.window_function.function, WindowFunction.SUM_WINDOW)
        self.assertIsNotNone(window_field.window_function.window_spec.frame)
        self.assertEqual(
            window_field.window_function.window_spec.frame.frame_type,
            WindowFrameType.ROWS
        )


class TestWindowDialectAdapter(unittest.TestCase):
    """测试窗口函数方言适配器"""
    
    def test_clickhouse_support_check(self):
        """测试ClickHouse支持检查"""
        adapter = WindowDialectAdapter(DataSourceType.CLICKHOUSE)
        
        # 完全支持的函数
        self.assertEqual(
            adapter.check_window_function_support(WindowFunction.ROW_NUMBER),
            WindowFunctionSupport.FULL
        )
        
        # 部分支持的函数
        self.assertEqual(
            adapter.check_window_function_support(WindowFunction.NTH_VALUE),
            WindowFunctionSupport.PARTIAL
        )
    
    def test_function_name_adaptation(self):
        """测试函数名称适配"""
        ch_adapter = WindowDialectAdapter(DataSourceType.CLICKHOUSE)
        mysql_adapter = WindowDialectAdapter(DataSourceType.MYSQL)
        
        # ClickHouse可能有特殊的函数名
        ch_name = ch_adapter.get_adapted_function_name(WindowFunction.DENSE_RANK)
        mysql_name = mysql_adapter.get_adapted_function_name(WindowFunction.DENSE_RANK)
        
        # 验证不同数据源可能有不同的函数名
        self.assertIsInstance(ch_name, str)
        self.assertIsInstance(mysql_name, str)
    
    def test_window_function_validation(self):
        """测试窗口函数验证"""
        adapter = WindowDialectAdapter(DataSourceType.CLICKHOUSE)
        
        window_call = WindowFunctionCall(
            function=WindowFunction.NTH_VALUE,  # 部分支持
            field="amount",
            arguments=[2],
            window_spec=WindowSpec(
                frame=WindowFrame(
                    frame_type=WindowFrameType.RANGE,  # 有限支持
                    start_boundary=WindowFrameBoundary(
                        bound_type=WindowFrameBound.UNBOUNDED_PRECEDING
                    )
                )
            )
        )
        
        warnings = adapter.validate_window_function(window_call)
        self.assertGreater(len(warnings), 0)  # 应该有警告
        
        # 检查是否包含相关警告
        warning_text = " ".join(warnings)
        self.assertIn("partial", warning_text.lower())


class TestWindowFunctionIntegration(unittest.TestCase):
    """窗口函数集成测试"""
    
    def setUp(self):
        """设置测试"""
        self.select_builder = SelectBuilder(quote_identifiers=True)
    
    def test_single_window_function_select(self):
        """测试单个窗口函数的SELECT"""
        window_field = WindowFunctionHelper.row_number(
            partition_by=["department"],
            order_by=["salary"],
            alias="rank_in_dept"
        )
        
        select_clause = SelectClause(fields=[window_field])
        sql = self.select_builder.build(select_clause)
        
        expected = "SELECT ROW_NUMBER() OVER (PARTITION BY `department` ORDER BY `salary` ASC) AS `rank_in_dept`"
        self.assertEqual(sql, expected)
    
    def test_mixed_fields_select(self):
        """测试混合字段类型的SELECT"""
        fields = [
            SelectField(field="employee_id"),
            SelectField(field="name"),
            SelectField(field="salary"),
            WindowFunctionHelper.rank(
                field="salary",
                partition_by=["department"],
                order_by=[("salary", "DESC")],
                alias="salary_rank"
            ),
            WindowFunctionHelper.lag(
                field="salary",
                offset=1,
                partition_by=["department"],
                order_by=["hire_date"],
                alias="prev_hire_salary"
            )
        ]
        
        select_clause = SelectClause(fields=fields)
        sql = self.select_builder.build(select_clause)
        
        # 验证SQL包含所有期望的部分
        self.assertIn("SELECT `employee_id`", sql)
        self.assertIn("`name`", sql)
        self.assertIn("`salary`", sql)
        self.assertIn("RANK(`salary`) OVER", sql)
        self.assertIn("LAG(`salary`, 1) OVER", sql)
        self.assertIn("AS `salary_rank`", sql)
        self.assertIn("AS `prev_hire_salary`", sql)
    
    def test_complex_window_scenario(self):
        """测试复杂窗口函数场景"""
        # 创建一个包含多种窗口函数的复杂查询
        fields = [
            SelectField(field="date"),
            SelectField(field="region"),
            SelectField(field="sales"),
            
            # 行号
            WindowFunctionHelper.row_number(
                partition_by=["region"],
                order_by=["date"],
                alias="row_num"
            ),
            
            # 排名
            WindowFunctionHelper.rank(
                field="sales",
                partition_by=["region"],
                order_by=[("sales", "DESC")],
                alias="sales_rank"
            ),
            
            # 滑动平均（3天）
            WindowFunctionHelper.sum_window(
                field="sales",
                partition_by=["region"],
                order_by=["date"],
                frame=WindowFunctionHelper.create_frame(
                    frame_type=WindowFrameType.ROWS,
                    start_bound=WindowFrameBound.PRECEDING,
                    start_offset=2,
                    end_bound=WindowFrameBound.CURRENT_ROW
                ),
                alias="three_day_sum"
            ),
            
            # 累计销售
            WindowFunctionHelper.sum_window(
                field="sales",
                partition_by=["region"],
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
        sql = self.select_builder.build(select_clause)
        
        # 验证包含所有期望的窗口函数
        self.assertIn("ROW_NUMBER()", sql)
        self.assertIn("RANK(`sales`)", sql)
        self.assertIn("2 PRECEDING AND CURRENT ROW", sql)
        self.assertIn("UNBOUNDED PRECEDING AND CURRENT ROW", sql)


class TestWindowFunctionEdgeCases(unittest.TestCase):
    """窗口函数边界情况测试"""
    
    def setUp(self):
        """设置测试"""
        self.builder = WindowFunctionBuilder(quote_identifiers=True)
    
    def test_empty_over_clause(self):
        """测试空的OVER子句"""
        window_spec = WindowSpec()
        
        window_call = WindowFunctionCall(
            function=WindowFunction.COUNT_WINDOW,
            field="id",
            window_spec=window_spec,
            alias="total_count"
        )
        
        sql = self.builder.build_window_function(window_call)
        expected = "COUNT(`id`) OVER () AS `total_count`"
        self.assertEqual(sql, expected)
    
    def test_multiple_partition_fields(self):
        """测试多个分区字段"""
        window_spec = WindowSpec(
            partition_by=[
                PartitionByField(field="region"),
                PartitionByField(field="category"),
                PartitionByField(field="year")
            ],
            order_by=[OrderByField(field="month", direction=SortDirection.ASC)]
        )
        
        window_call = WindowFunctionCall(
            function=WindowFunction.SUM_WINDOW,
            field="sales",
            window_spec=window_spec,
            alias="monthly_sum"
        )
        
        sql = self.builder.build_window_function(window_call)
        self.assertIn("PARTITION BY `region`, `category`, `year`", sql)
    
    def test_no_alias(self):
        """测试没有别名的窗口函数"""
        window_spec = WindowSpec(
            order_by=[OrderByField(field="score", direction=SortDirection.DESC)]
        )
        
        window_call = WindowFunctionCall(
            function=WindowFunction.RANK,
            field="score",
            window_spec=window_spec
            # 没有alias
        )
        
        sql = self.builder.build_window_function(window_call)
        expected = "RANK(`score`) OVER (ORDER BY `score` DESC)"
        self.assertEqual(sql, expected)
    
    def test_string_default_value_in_lag(self):
        """测试LAG函数中的字符串默认值"""
        window_spec = WindowSpec(
            partition_by=[PartitionByField(field="user_id")],
            order_by=[OrderByField(field="date", direction=SortDirection.ASC)]
        )
        
        window_call = WindowFunctionCall(
            function=WindowFunction.LAG,
            field="status",
            arguments=[1, "unknown"],
            window_spec=window_spec,
            alias="prev_status"
        )
        
        sql = self.builder.build_window_function(window_call)
        expected = "LAG(`status`, 1, 'unknown') OVER (PARTITION BY `user_id` ORDER BY `date` ASC) AS `prev_status`"
        self.assertEqual(sql, expected)


if __name__ == '__main__':
    # 创建测试套件
    test_suite = unittest.TestSuite()
    
    # 添加所有测试类
    test_classes = [
        TestWindowFunctionModels,
        TestWindowFunctionBuilder,
        TestWindowFunctionHelper,
        TestWindowDialectAdapter,
        TestWindowFunctionIntegration,
        TestWindowFunctionEdgeCases
    ]
    
    for test_class in test_classes:
        tests = unittest.TestLoader().loadTestsFromTestCase(test_class)
        test_suite.addTests(tests)
    
    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)
    
    # 打印测试结果摘要
    print(f"\n{'='*60}")
    print(f"窗口函数测试套件结果摘要:")
    print(f"运行测试数量: {result.testsRun}")
    print(f"失败数量: {len(result.failures)}")
    print(f"错误数量: {len(result.errors)}")
    print(f"跳过数量: {len(result.skipped) if hasattr(result, 'skipped') else 0}")
    
    if result.failures:
        print(f"\n失败的测试:")
        for failure in result.failures:
            print(f"- {failure[0]}")
    
    if result.errors:
        print(f"\n错误的测试:")
        for error in result.errors:
            print(f"- {error[0]}")
    
    if result.wasSuccessful():
        print(f"\n✅ 所有测试通过！")
    else:
        print(f"\n❌ 测试套件中有失败或错误的测试")
    
    print(f"{'='*60}")
    
    # 返回退出代码
    exit(0 if result.wasSuccessful() else 1)