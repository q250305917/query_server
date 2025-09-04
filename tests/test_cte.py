"""
CTE (Common Table Expression) 功能测试

测试WITH子句、普通CTE、递归CTE的各种功能和场景。
"""

import pytest
from pydantic import ValidationError

from src.query_api.models.cte import (
    CteColumnSpec, CteDefinition, WithClause, CteReference
)
from src.query_api.models.query import QueryObject
from src.query_api.models.select import SelectClause, SelectField
from src.query_api.models.from_clause import FromClause
from src.query_api.builders.cte_builder import CteBuilder
from src.query_api.builders.sql_builder import SQLBuilder
from src.query_api.builders.recursive_cte_helper import RecursiveCteHelper, RecursivePattern
from src.query_api.builders.base import DatabaseDialect


class TestCteColumnSpec:
    """测试CTE列规格定义"""
    
    def test_valid_column_spec(self):
        """测试有效的列规格"""
        spec = CteColumnSpec(name="user_id")
        assert spec.name == "user_id"
        
        spec = CteColumnSpec(name="order_count")
        assert spec.name == "order_count"
    
    def test_invalid_column_names(self):
        """测试无效的列名"""
        with pytest.raises(ValidationError):
            CteColumnSpec(name="")
        
        with pytest.raises(ValidationError):
            CteColumnSpec(name="   ")
        
        with pytest.raises(ValidationError):
            CteColumnSpec(name="user-id")  # 包含连字符
        
        with pytest.raises(ValidationError):
            CteColumnSpec(name="user@id")  # 包含特殊字符


class TestCteDefinition:
    """测试CTE定义"""
    
    def test_simple_cte_definition(self):
        """测试简单CTE定义"""
        cte = CteDefinition(
            name="user_stats",
            query="SELECT user_id, COUNT(*) as order_count FROM orders GROUP BY user_id"
        )
        
        assert cte.name == "user_stats"
        assert isinstance(cte.query, str)
        assert not cte.recursive
        assert cte.materialized is None
        assert not cte.has_explicit_columns()
    
    def test_cte_with_explicit_columns(self):
        """测试带显式列定义的CTE"""
        cte = CteDefinition(
            name="user_stats",
            columns=[
                CteColumnSpec(name="user_id"),
                CteColumnSpec(name="order_count")
            ],
            query="SELECT user_id, COUNT(*) FROM orders GROUP BY user_id"
        )
        
        assert cte.has_explicit_columns()
        assert cte.get_column_names() == ["user_id", "order_count"]
    
    def test_recursive_cte_definition(self):
        """测试递归CTE定义"""
        cte = CteDefinition(
            name="category_tree",
            recursive=True,
            query="""
                SELECT id, parent_id, name, 1 as level
                FROM categories WHERE parent_id IS NULL
                UNION ALL
                SELECT c.id, c.parent_id, c.name, ct.level + 1
                FROM categories c JOIN category_tree ct ON c.parent_id = ct.id
            """
        )
        
        assert cte.recursive
        assert "UNION ALL" in cte.query
    
    def test_materialized_cte(self):
        """测试物化CTE"""
        cte = CteDefinition(
            name="expensive_calculation",
            query="SELECT id, expensive_function(data) as result FROM big_table",
            materialized=True
        )
        
        assert cte.materialized is True
        
        cte_not_materialized = CteDefinition(
            name="simple_query",
            query="SELECT * FROM small_table",
            materialized=False
        )
        
        assert cte_not_materialized.materialized is False
    
    def test_invalid_cte_names(self):
        """测试无效的CTE名称"""
        with pytest.raises(ValidationError):
            CteDefinition(name="", query="SELECT 1")
        
        with pytest.raises(ValidationError):
            CteDefinition(name="select", query="SELECT 1")  # SQL保留字
        
        with pytest.raises(ValidationError):
            CteDefinition(name="user-stats", query="SELECT 1")  # 包含连字符
    
    def test_invalid_queries(self):
        """测试无效的查询"""
        with pytest.raises(ValidationError):
            CteDefinition(name="test_cte", query="")
        
        with pytest.raises(ValidationError):
            CteDefinition(name="test_cte", query="INSERT INTO table VALUES (1)")  # 非SELECT


class TestWithClause:
    """测试WITH子句"""
    
    def test_single_cte(self):
        """测试单个CTE"""
        cte = CteDefinition(
            name="user_stats",
            query="SELECT user_id, COUNT(*) as order_count FROM orders GROUP BY user_id"
        )
        
        with_clause = WithClause(ctes=[cte])
        assert len(with_clause.ctes) == 1
        assert not with_clause.recursive
        assert with_clause.get_cte_names() == ["user_stats"]
    
    def test_multiple_ctes(self):
        """测试多个CTE"""
        cte1 = CteDefinition(
            name="active_users",
            query="SELECT * FROM users WHERE active = true"
        )
        
        cte2 = CteDefinition(
            name="user_orders", 
            query="""
                SELECT u.id, u.name, COUNT(o.id) as order_count
                FROM active_users u 
                LEFT JOIN orders o ON u.id = o.user_id 
                GROUP BY u.id, u.name
            """
        )
        
        with_clause = WithClause(ctes=[cte1, cte2])
        assert len(with_clause.ctes) == 2
        assert with_clause.get_cte_names() == ["active_users", "user_orders"]
        assert with_clause.get_cte_by_name("active_users") == cte1
        assert with_clause.get_cte_by_name("nonexistent") is None
    
    def test_recursive_with_clause(self):
        """测试递归WITH子句"""
        recursive_cte = CteDefinition(
            name="category_hierarchy",
            recursive=True,
            query="""
                SELECT id, parent_id, name, 1 as level FROM categories WHERE parent_id IS NULL
                UNION ALL
                SELECT c.id, c.parent_id, c.name, ch.level + 1
                FROM categories c JOIN category_hierarchy ch ON c.parent_id = ch.id
            """
        )
        
        with_clause = WithClause(ctes=[recursive_cte])
        assert with_clause.has_recursive_cte()
        assert with_clause.recursive  # 应该自动设置为True
    
    def test_cte_name_uniqueness(self):
        """测试CTE名称唯一性"""
        cte1 = CteDefinition(name="duplicate", query="SELECT 1")
        cte2 = CteDefinition(name="duplicate", query="SELECT 2")
        
        with pytest.raises(ValidationError, match="CTE名称必须唯一"):
            WithClause(ctes=[cte1, cte2])
    
    def test_forward_reference_validation(self):
        """测试前向引用验证"""
        # 这个测试检查CTE不能引用后面定义的CTE
        cte1 = CteDefinition(
            name="first_cte",
            query="SELECT * FROM second_cte"  # 引用后面定义的CTE
        )
        
        cte2 = CteDefinition(
            name="second_cte",
            query="SELECT 1 as value"
        )
        
        with pytest.raises(ValidationError, match="不能引用后面定义的CTE"):
            WithClause(ctes=[cte1, cte2])


class TestCteBuilder:
    """测试CTE构建器"""
    
    def setup_method(self):
        """设置测试环境"""
        self.builder = CteBuilder()
    
    def test_simple_cte_build(self):
        """测试简单CTE构建"""
        cte = CteDefinition(
            name="user_stats",
            query="SELECT user_id, COUNT(*) as count FROM orders GROUP BY user_id"
        )
        
        with_clause = WithClause(ctes=[cte])
        sql, params = self.builder.build(with_clause)
        
        assert sql.startswith("WITH\n")
        assert "user_stats" in sql
        assert "AS (" in sql
        assert cte.query in sql
    
    def test_multiple_cte_build(self):
        """测试多个CTE构建"""
        cte1 = CteDefinition(
            name="active_users",
            query="SELECT * FROM users WHERE active = true"
        )
        
        cte2 = CteDefinition(
            name="user_summary",
            query="SELECT id, name FROM active_users"
        )
        
        with_clause = WithClause(ctes=[cte1, cte2])
        sql, params = self.builder.build(with_clause)
        
        assert sql.startswith("WITH\n")
        assert "active_users" in sql
        assert "user_summary" in sql
        assert sql.count("AS (") == 2  # 两个CTE定义
    
    def test_recursive_cte_build(self):
        """测试递归CTE构建"""
        recursive_cte = CteDefinition(
            name="tree_traverse",
            recursive=True,
            query="""
                SELECT id, parent_id, name, 1 as level FROM tree WHERE parent_id IS NULL
                UNION ALL
                SELECT t.id, t.parent_id, t.name, tt.level + 1
                FROM tree t JOIN tree_traverse tt ON t.parent_id = tt.id
                WHERE tt.level < 5
            """
        )
        
        with_clause = WithClause(ctes=[recursive_cte])
        sql, params = self.builder.build(with_clause)
        
        assert sql.startswith("WITH RECURSIVE\n")
        assert "tree_traverse" in sql
        assert "UNION ALL" in sql
    
    def test_cte_with_explicit_columns(self):
        """测试带显式列的CTE构建"""
        cte = CteDefinition(
            name="calculated_stats",
            columns=[
                CteColumnSpec(name="user_id"),
                CteColumnSpec(name="total_orders"),
                CteColumnSpec(name="avg_amount")
            ],
            query="SELECT user_id, COUNT(*), AVG(amount) FROM orders GROUP BY user_id"
        )
        
        with_clause = WithClause(ctes=[cte])
        sql, params = self.builder.build(with_clause)
        
        assert "calculated_stats (user_id, total_orders, avg_amount)" in sql
    
    def test_materialized_hint_postgresql(self):
        """测试PostgreSQL的物化提示"""
        builder = CteBuilder(dialect=DatabaseDialect.POSTGRESQL)
        
        cte = CteDefinition(
            name="expensive_calc",
            query="SELECT id, expensive_function(data) FROM big_table",
            materialized=True
        )
        
        with_clause = WithClause(ctes=[cte])
        sql, params = builder.build(with_clause)
        
        assert "MATERIALIZED" in sql
    
    def test_complexity_estimation(self):
        """测试复杂度估算"""
        # 简单CTE
        simple_cte = CteDefinition(
            name="simple",
            query="SELECT * FROM table1"
        )
        simple_with = WithClause(ctes=[simple_cte])
        simple_complexity = self.builder.estimate_cte_complexity(simple_with)
        
        # 复杂递归CTE  
        complex_cte = CteDefinition(
            name="complex",
            recursive=True,
            query="SELECT id FROM table1 UNION ALL SELECT t.id FROM table1 t JOIN complex c ON t.parent_id = c.id"
        )
        complex_with = WithClause(ctes=[complex_cte])
        complex_complexity = self.builder.estimate_cte_complexity(complex_with)
        
        assert complex_complexity > simple_complexity
    
    def test_dependency_analysis(self):
        """测试CTE依赖分析"""
        cte1 = CteDefinition(
            name="base_data",
            query="SELECT * FROM users WHERE active = true"
        )
        
        cte2 = CteDefinition(
            name="processed_data",
            query="SELECT id, name FROM base_data WHERE id > 100"
        )
        
        with_clause = WithClause(ctes=[cte1, cte2])
        dependencies = self.builder.get_cte_dependencies(with_clause)
        
        assert "base_data" in dependencies
        assert "processed_data" in dependencies
        assert len(dependencies["base_data"]) == 0  # 无依赖
        assert "base_data" in dependencies["processed_data"]  # 依赖base_data


class TestRecursiveCteHelper:
    """测试递归CTE助手"""
    
    def setup_method(self):
        """设置测试环境"""
        self.helper = RecursiveCteHelper()
    
    def test_tree_traversal_template(self):
        """测试树遍历模板"""
        template = self.helper.get_template(RecursivePattern.TREE_TRAVERSAL)
        assert template is not None
        assert template.pattern == RecursivePattern.TREE_TRAVERSAL
        assert "parent_id" in template.anchor_template
        assert "level" in template.recursive_template
    
    def test_generate_tree_traversal(self):
        """测试生成树遍历CTE"""
        sql = self.helper.generate_tree_traversal_cte(
            cte_name="category_tree",
            table_name="categories",
            max_depth=5
        )
        
        assert "WITH RECURSIVE category_tree" in sql
        assert "parent_id IS NULL" in sql
        assert "level < 5" in sql
        assert "UNION ALL" in sql
    
    def test_generate_sequence(self):
        """测试生成序列CTE"""
        sql = self.helper.generate_sequence_cte(
            cte_name="numbers",
            start_value=1,
            end_value=100,
            increment=1
        )
        
        assert "WITH RECURSIVE numbers" in sql
        assert "SELECT 1 as value" in sql
        assert "value + 1 <= 100" in sql
    
    def test_validate_recursive_cte(self):
        """测试递归CTE验证"""
        # 有效的递归CTE
        good_cte = CteDefinition(
            name="tree_traverse",
            recursive=True,
            query="""
                SELECT id, parent_id FROM tree WHERE parent_id IS NULL
                UNION ALL
                SELECT t.id, t.parent_id FROM tree t JOIN tree_traverse tt ON t.parent_id = tt.id
                WHERE tt.level < 10
            """
        )
        
        warnings = self.helper.validate_recursive_cte(good_cte)
        assert len(warnings) < 3  # 应该有很少的警告
        
        # 有问题的递归CTE（无终止条件）
        bad_cte = CteDefinition(
            name="infinite_loop",
            recursive=True,
            query="""
                SELECT id FROM table1
                UNION ALL  
                SELECT t.id FROM table1 t JOIN infinite_loop il ON t.parent_id = il.id
            """
        )
        
        warnings = self.helper.validate_recursive_cte(bad_cte)
        assert any("终止条件" in w for w in warnings)
    
    def test_recursion_depth_analysis(self):
        """测试递归深度分析"""
        query_with_limit = """
            WITH RECURSIVE tree AS (
                SELECT id, parent_id, 1 as level FROM categories WHERE parent_id IS NULL
                UNION ALL
                SELECT c.id, c.parent_id, t.level + 1 
                FROM categories c JOIN tree t ON c.parent_id = t.id
                WHERE t.level < 5
            )
        """
        
        analysis = self.helper.analyze_recursion_depth(query_with_limit)
        assert analysis["has_depth_limit"] is True
        assert analysis["risk_level"] == "low"
        
        query_without_limit = """
            WITH RECURSIVE infinite AS (
                SELECT 1 as n
                UNION ALL
                SELECT n + 1 FROM infinite
            )
        """
        
        analysis = self.helper.analyze_recursion_depth(query_without_limit)
        assert analysis["risk_level"] in ["medium", "high"]


class TestSQLBuilderWithCTE:
    """测试集成了CTE的SQL构建器"""
    
    def setup_method(self):
        """设置测试环境"""
        self.builder = SQLBuilder()
    
    def test_query_with_simple_cte(self):
        """测试带简单CTE的查询"""
        # 创建CTE
        cte = CteDefinition(
            name="user_stats",
            query="SELECT user_id, COUNT(*) as order_count FROM orders GROUP BY user_id"
        )
        with_clause = WithClause(ctes=[cte])
        
        # 创建主查询
        query = QueryObject(
            with_clause=with_clause,
            select=SelectClause(fields=[SelectField(field="*")]),
            from_clause=FromClause(source=CteReference(name="user_stats"))
        )
        
        result = self.builder.build_query(query)
        
        assert "WITH\n" in result.query.sql
        assert "user_stats" in result.query.sql
        assert "FROM user_stats" in result.query.sql
        assert "user_stats" in result.tables_referenced
    
    def test_query_with_recursive_cte(self):
        """测试带递归CTE的查询"""
        recursive_cte = CteDefinition(
            name="org_hierarchy",
            recursive=True,
            query="""
                SELECT emp_id, manager_id, name, 1 as level FROM employees WHERE manager_id IS NULL
                UNION ALL
                SELECT e.emp_id, e.manager_id, e.name, oh.level + 1
                FROM employees e JOIN org_hierarchy oh ON e.manager_id = oh.emp_id
                WHERE oh.level < 10
            """
        )
        with_clause = WithClause(ctes=[recursive_cte])
        
        query = QueryObject(
            with_clause=with_clause,
            select=SelectClause(fields=[SelectField(field="*")]),
            from_clause=FromClause(source=CteReference(name="org_hierarchy"))
        )
        
        result = self.builder.build_query(query)
        
        assert "WITH RECURSIVE\n" in result.query.sql
        assert "org_hierarchy" in result.query.sql
        assert "UNION ALL" in result.query.sql
        assert result.estimated_complexity > 1  # 递归CTE应该增加复杂度
    
    def test_multiple_ctes_with_dependencies(self):
        """测试有依赖关系的多个CTE"""
        cte1 = CteDefinition(
            name="active_users",
            query="SELECT * FROM users WHERE active = true AND last_login > '2023-01-01'"
        )
        
        cte2 = CteDefinition(
            name="user_stats",
            query="""
                SELECT u.id, u.name, COUNT(o.id) as order_count
                FROM active_users u
                LEFT JOIN orders o ON u.id = o.user_id
                GROUP BY u.id, u.name
            """
        )
        
        with_clause = WithClause(ctes=[cte1, cte2])
        
        query = QueryObject(
            with_clause=with_clause,
            select=SelectClause(fields=[
                SelectField(field="name"),
                SelectField(field="order_count")
            ]),
            from_clause=FromClause(source=CteReference(name="user_stats"))
        )
        
        result = self.builder.build_query(query)
        
        assert "active_users" in result.query.sql
        assert "user_stats" in result.query.sql
        assert result.query.sql.find("active_users") < result.query.sql.find("user_stats")  # CTE顺序正确
        assert len(result.tables_referenced) >= 2  # 应该包含两个CTE
    
    def test_cte_complexity_in_query(self):
        """测试CTE对查询复杂度的影响"""
        # 不带CTE的简单查询
        simple_query = QueryObject(
            select=SelectClause(fields=[SelectField(field="*")]),
            from_clause=FromClause(source=CteReference(name="users"))
        )
        simple_result = self.builder.build_query(simple_query)
        
        # 带递归CTE的复杂查询
        recursive_cte = CteDefinition(
            name="complex_tree",
            recursive=True,
            query="SELECT id FROM tree UNION ALL SELECT t.id FROM tree t JOIN complex_tree ct ON t.parent = ct.id"
        )
        with_clause = WithClause(ctes=[recursive_cte])
        
        complex_query = QueryObject(
            with_clause=with_clause,
            select=SelectClause(fields=[SelectField(field="*")]),
            from_clause=FromClause(source=CteReference(name="complex_tree"))
        )
        complex_result = self.builder.build_query(complex_query)
        
        assert complex_result.estimated_complexity > simple_result.estimated_complexity


if __name__ == "__main__":
    pytest.main([__file__, "-v"])