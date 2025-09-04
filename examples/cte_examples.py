"""
CTE (Common Table Expression) 使用示例

展示如何使用WITH子句和CTE功能，包括普通CTE、递归CTE和高级用法。
"""

from src.query_api.models.cte import CteDefinition, WithClause, CteColumnSpec
from src.query_api.models.query import QueryObject
from src.query_api.models.select import SelectClause, SelectField
from src.query_api.models.from_clause import FromClause, CteReference
from src.query_api.builders.cte_builder import CteBuilder
from src.query_api.builders.sql_builder import SQLBuilder
from src.query_api.builders.recursive_cte_helper import RecursiveCteHelper, RecursivePattern
from src.query_api.builders.base import DatabaseDialect


class CteExamples:
    """CTE使用示例集合"""
    
    def __init__(self):
        """初始化示例环境"""
        self.cte_builder = CteBuilder()
        self.sql_builder = SQLBuilder()
        self.recursive_helper = RecursiveCteHelper()
    
    def example_01_simple_cte(self):
        """
        示例1: 简单CTE用法
        
        展示基础的WITH子句使用，定义一个计算用户订单统计的CTE。
        """
        print("=== 示例1: 简单CTE用法 ===")
        
        # 创建CTE定义
        user_stats_cte = CteDefinition(
            name="user_stats",
            query="SELECT user_id, COUNT(*) as order_count, SUM(amount) as total_amount FROM orders GROUP BY user_id"
        )
        
        # 创建WITH子句
        with_clause = WithClause(ctes=[user_stats_cte])
        
        # 生成SQL
        sql, params = self.cte_builder.build(with_clause)
        print("生成的CTE SQL:")
        print(sql)
        print()
        
        # 创建完整查询
        query = QueryObject(
            with_clause=with_clause,
            select=SelectClause(fields=[
                SelectField(field="user_id"),
                SelectField(field="order_count"),
                SelectField(field="total_amount")
            ]),
            from_clause=FromClause(source=CteReference(name="user_stats"))
        )
        
        # 生成完整查询SQL
        result = self.sql_builder.build_query(query)
        print("完整查询SQL:")
        print(result.query.sql)
        print(f"查询复杂度: {result.estimated_complexity}/10")
        print()
    
    def example_02_multiple_ctes(self):
        """
        示例2: 多个CTE的使用
        
        展示如何定义多个CTE，并在后续CTE中引用前面定义的CTE。
        """
        print("=== 示例2: 多个CTE的使用 ===")
        
        # 第一个CTE：活跃用户
        active_users_cte = CteDefinition(
            name="active_users",
            query="SELECT user_id, name, email FROM users WHERE active = true AND last_login > '2023-01-01'"
        )
        
        # 第二个CTE：用户订单统计（引用第一个CTE）
        user_order_stats_cte = CteDefinition(
            name="user_order_stats",
            query="""
                SELECT 
                    au.user_id, 
                    au.name, 
                    COUNT(o.id) as order_count,
                    COALESCE(SUM(o.amount), 0) as total_spent
                FROM active_users au
                LEFT JOIN orders o ON au.user_id = o.user_id
                GROUP BY au.user_id, au.name
            """
        )
        
        # 第三个CTE：高价值用户
        high_value_users_cte = CteDefinition(
            name="high_value_users",
            query="SELECT * FROM user_order_stats WHERE total_spent > 1000 AND order_count > 5"
        )
        
        # 创建WITH子句
        with_clause = WithClause(ctes=[active_users_cte, user_order_stats_cte, high_value_users_cte])
        
        # 生成SQL
        sql, params = self.cte_builder.build(with_clause)
        print("多个CTE的SQL:")
        print(sql)
        print()
        
        # 分析CTE依赖关系
        dependencies = self.cte_builder.get_cte_dependencies(with_clause)
        print("CTE依赖关系:")
        for cte_name, deps in dependencies.items():
            print(f"  {cte_name} 依赖: {deps if deps else '无'}")
        print()
    
    def example_03_cte_with_explicit_columns(self):
        """
        示例3: 带显式列定义的CTE
        
        展示如何为CTE指定明确的列名。
        """
        print("=== 示例3: 带显式列定义的CTE ===")
        
        # 带显式列定义的CTE
        monthly_sales_cte = CteDefinition(
            name="monthly_sales",
            columns=[
                CteColumnSpec(name="year_month"),
                CteColumnSpec(name="total_orders"),
                CteColumnSpec(name="total_revenue"),
                CteColumnSpec(name="avg_order_value")
            ],
            query="""
                SELECT 
                    DATE_FORMAT(order_date, '%Y-%m'),
                    COUNT(*),
                    SUM(amount),
                    AVG(amount)
                FROM orders 
                GROUP BY DATE_FORMAT(order_date, '%Y-%m')
                ORDER BY year_month
            """
        )
        
        with_clause = WithClause(ctes=[monthly_sales_cte])
        sql, params = self.cte_builder.build(with_clause)
        
        print("带显式列定义的CTE SQL:")
        print(sql)
        print(f"CTE列名: {monthly_sales_cte.get_column_names()}")
        print()
    
    def example_04_recursive_cte_tree_traversal(self):
        """
        示例4: 递归CTE - 树遍历
        
        展示如何使用递归CTE遍历树形结构，如组织架构或分类体系。
        """
        print("=== 示例4: 递归CTE - 树遍历 ===")
        
        # 使用递归CTE助手生成树遍历
        tree_sql = self.recursive_helper.generate_tree_traversal_cte(
            cte_name="category_hierarchy",
            table_name="categories",
            max_depth=5
        )
        
        print("递归CTE - 分类层次结构遍历:")
        print(tree_sql)
        print()
        
        # 手动创建递归CTE
        recursive_cte = CteDefinition(
            name="org_structure",
            recursive=True,
            columns=[
                CteColumnSpec(name="emp_id"),
                CteColumnSpec(name="manager_id"),
                CteColumnSpec(name="name"),
                CteColumnSpec(name="level"),
                CteColumnSpec(name="path")
            ],
            query="""
                -- 锚定查询：顶级管理者
                SELECT emp_id, manager_id, name, 1 as level, name as path
                FROM employees 
                WHERE manager_id IS NULL
                
                UNION ALL
                
                -- 递归查询：下级员工
                SELECT e.emp_id, e.manager_id, e.name, os.level + 1, 
                       os.path || ' -> ' || e.name
                FROM employees e
                JOIN org_structure os ON e.manager_id = os.emp_id
                WHERE os.level < 5
            """
        )
        
        with_clause = WithClause(ctes=[recursive_cte])
        sql, params = self.cte_builder.build(with_clause)
        
        print("递归CTE - 组织架构:")
        print(sql)
        print()
    
    def example_05_recursive_cte_sequence_generation(self):
        """
        示例5: 递归CTE - 序列生成
        
        展示如何使用递归CTE生成数字序列或日期序列。
        """
        print("=== 示例5: 递归CTE - 序列生成 ===")
        
        # 生成数字序列
        number_sequence_sql = self.recursive_helper.generate_sequence_cte(
            cte_name="number_series",
            start_value=1,
            end_value=100,
            increment=1
        )
        
        print("递归CTE - 数字序列（1到100）:")
        print(number_sequence_sql)
        print()
        
        # 生成日期序列的CTE
        date_sequence_cte = CteDefinition(
            name="date_range",
            recursive=True,
            query="""
                SELECT DATE('2023-01-01') as report_date
                UNION ALL
                SELECT DATE(report_date, '+1 day')
                FROM date_range
                WHERE report_date < DATE('2023-12-31')
            """
        )
        
        with_clause = WithClause(ctes=[date_sequence_cte])
        sql, params = self.cte_builder.build(with_clause)
        
        print("递归CTE - 日期序列（2023年全年）:")
        print(sql)
        print()
    
    def example_06_materialized_cte(self):
        """
        示例6: 物化CTE（PostgreSQL）
        
        展示如何使用物化提示优化CTE性能。
        """
        print("=== 示例6: 物化CTE（PostgreSQL特性） ===")
        
        # 创建PostgreSQL方言的构建器
        pg_builder = CteBuilder(dialect=DatabaseDialect.POSTGRESQL)
        
        # 昂贵计算的物化CTE
        expensive_calc_cte = CteDefinition(
            name="expensive_calculations",
            materialized=True,  # 强制物化
            query="""
                SELECT 
                    product_id,
                    complex_score_function(data) as score,
                    expensive_aggregation(metrics) as agg_value
                FROM large_product_table
                WHERE active = true
            """
        )
        
        # 简单查询的非物化CTE
        simple_filter_cte = CteDefinition(
            name="simple_filter",
            materialized=False,  # 不物化
            query="SELECT user_id, name FROM users WHERE status = 'active'"
        )
        
        with_clause = WithClause(ctes=[expensive_calc_cte, simple_filter_cte])
        sql, params = pg_builder.build(with_clause)
        
        print("PostgreSQL物化CTE:")
        print(sql)
        print()
    
    def example_07_cte_validation_and_optimization(self):
        """
        示例7: CTE验证和优化建议
        
        展示CTE验证功能和优化建议。
        """
        print("=== 示例7: CTE验证和优化建议 ===")
        
        # 创建一个有问题的递归CTE（缺少终止条件）
        problematic_cte = CteDefinition(
            name="infinite_loop",
            recursive=True,
            query="""
                SELECT id, parent_id FROM tree WHERE id = 1
                UNION ALL
                SELECT t.id, t.parent_id 
                FROM tree t 
                JOIN infinite_loop il ON t.parent_id = il.id
            """
        )
        
        # 验证递归CTE
        warnings = self.recursive_helper.validate_recursive_cte(problematic_cte)
        print("递归CTE验证警告:")
        for warning in warnings:
            print(f"  ⚠️  {warning}")
        print()
        
        # 获取优化建议
        suggestions = self.recursive_helper.suggest_optimizations(problematic_cte)
        print("优化建议:")
        for suggestion in suggestions:
            print(f"  💡 {suggestion}")
        print()
        
        # 分析递归深度
        analysis = self.recursive_helper.analyze_recursion_depth(problematic_cte.query)
        print("递归深度分析:")
        print(f"  有深度限制: {analysis['has_depth_limit']}")
        print(f"  风险级别: {analysis['risk_level']}")
        print(f"  终止条件: {analysis['termination_conditions']}")
        print()
    
    def example_08_complex_business_scenario(self):
        """
        示例8: 复杂业务场景
        
        展示在实际业务中如何组合使用多种CTE技术。
        """
        print("=== 示例8: 复杂业务场景 - 客户价值分析 ===")
        
        # CTE 1: 客户基础信息
        customer_base = CteDefinition(
            name="customer_base",
            query="""
                SELECT 
                    customer_id, 
                    name, 
                    registration_date,
                    DATEDIFF(CURRENT_DATE, registration_date) as days_since_registration
                FROM customers 
                WHERE status = 'active'
            """
        )
        
        # CTE 2: 客户订单历史
        customer_orders = CteDefinition(
            name="customer_orders",
            query="""
                SELECT 
                    cb.customer_id,
                    cb.name,
                    cb.days_since_registration,
                    COUNT(o.order_id) as total_orders,
                    SUM(o.amount) as total_spent,
                    AVG(o.amount) as avg_order_value,
                    MAX(o.order_date) as last_order_date
                FROM customer_base cb
                LEFT JOIN orders o ON cb.customer_id = o.customer_id
                GROUP BY cb.customer_id, cb.name, cb.days_since_registration
            """
        )
        
        # CTE 3: 客户RFM分析
        customer_rfm = CteDefinition(
            name="customer_rfm",
            query="""
                SELECT 
                    *,
                    DATEDIFF(CURRENT_DATE, last_order_date) as recency_days,
                    CASE 
                        WHEN total_orders >= 10 THEN 'High'
                        WHEN total_orders >= 5 THEN 'Medium'
                        ELSE 'Low'
                    END as frequency_segment,
                    CASE 
                        WHEN total_spent >= 1000 THEN 'High'
                        WHEN total_spent >= 500 THEN 'Medium'
                        ELSE 'Low'
                    END as monetary_segment
                FROM customer_orders
            """
        )
        
        # CTE 4: 最终客户分级
        customer_segments = CteDefinition(
            name="customer_segments",
            query="""
                SELECT 
                    *,
                    CASE 
                        WHEN recency_days <= 30 AND frequency_segment = 'High' AND monetary_segment = 'High' 
                        THEN 'VIP'
                        WHEN recency_days <= 60 AND frequency_segment IN ('Medium', 'High') 
                        THEN 'Loyal'
                        WHEN recency_days <= 90 
                        THEN 'Active'
                        WHEN recency_days <= 365 
                        THEN 'At Risk'
                        ELSE 'Lost'
                    END as customer_segment
                FROM customer_rfm
            """
        )
        
        # 创建完整的WITH子句
        with_clause = WithClause(ctes=[
            customer_base, 
            customer_orders, 
            customer_rfm, 
            customer_segments
        ])
        
        # 生成SQL
        sql, params = self.cte_builder.build(with_clause)
        print("复杂业务场景 - 客户价值分析CTE:")
        print(sql)
        
        # 分析复杂度
        complexity = self.cte_builder.estimate_cte_complexity(with_clause)
        print(f"\nCTE复杂度评分: {complexity}/10")
        
        # 分析依赖关系
        dependencies = self.cte_builder.get_cte_dependencies(with_clause)
        print("\nCTE依赖关系图:")
        for cte_name, deps in dependencies.items():
            print(f"  {cte_name} ← {deps if deps else '(基础数据)'}")
        print()
    
    def run_all_examples(self):
        """运行所有CTE示例"""
        print("🚀 CTE功能演示 - 开始运行所有示例")
        print("=" * 60)
        
        try:
            self.example_01_simple_cte()
            self.example_02_multiple_ctes()
            self.example_03_cte_with_explicit_columns()
            self.example_04_recursive_cte_tree_traversal()
            self.example_05_recursive_cte_sequence_generation()
            self.example_06_materialized_cte()
            self.example_07_cte_validation_and_optimization()
            self.example_08_complex_business_scenario()
            
            print("✅ 所有CTE示例运行完成！")
            print("=" * 60)
            
        except Exception as e:
            print(f"❌ 示例运行出错: {e}")
            import traceback
            traceback.print_exc()


def main():
    """主函数 - 运行CTE示例"""
    print("CTE (Common Table Expression) 功能演示")
    print("Universal Query Server - Epic 3 Story 3.4")
    print()
    
    examples = CteExamples()
    examples.run_all_examples()
    
    print("\n📚 更多信息:")
    print("- CTE功能测试: tests/test_cte.py")
    print("- CTE模型定义: src/query_api/models/cte.py")
    print("- CTE构建器: src/query_api/builders/cte_builder.py")
    print("- 递归CTE助手: src/query_api/builders/recursive_cte_helper.py")
    print()
    print("🎉 CTE功能开发完成，支持普通CTE、递归CTE、物化提示等高级特性！")


if __name__ == "__main__":
    main()