"""
Comprehensive test suite for SQL query builders.

Tests all query builder components including SELECT, FROM, WHERE, ORDER BY,
and LIMIT clauses with security validation and parameterized queries.
"""

import pytest
from src.query_api.models import (
    QueryObject, SelectClause, SelectField, SelectExpression, AggregateField,
    FromClause, TableReference, SubqueryReference,
    WhereClause, WhereCondition, WhereGroup,
    OrderByField, OrderByClause, PaginationClause,
    ComparisonOperator, LogicalOperator, SortDirection, AggregateFunction
)
from src.query_api.builders import SQLBuilder, SelectBuilder, WhereBuilder, FromBuilder
from src.query_api.builders.base import DatabaseDialect, ParameterizedQuery


class TestSelectBuilder:
    """Test SELECT clause builder."""
    
    def test_simple_field_selection(self):
        """Test basic field selection."""
        builder = SelectBuilder()
        select_clause = SelectClause(fields=[
            SelectField(field="id"),
            SelectField(field="name")
        ])
        
        result = builder.build(select_clause)
        assert result == "SELECT `id`, `name`"
    
    def test_field_with_alias(self):
        """Test field selection with alias."""
        builder = SelectBuilder()
        select_clause = SelectClause(fields=[
            SelectField(field="users.name", alias="user_name")
        ])
        
        result = builder.build(select_clause)
        assert result == "SELECT `users`.`name` AS `user_name`"
    
    def test_distinct_select(self):
        """Test DISTINCT selection."""
        builder = SelectBuilder()
        select_clause = SelectClause(
            fields=[SelectField(field="category")],
            distinct=True
        )
        
        result = builder.build(select_clause)
        assert result == "SELECT DISTINCT `category`"
    
    def test_aggregate_functions(self):
        """Test aggregate function selection."""
        builder = SelectBuilder()
        select_clause = SelectClause(fields=[
            AggregateField(function=AggregateFunction.COUNT, alias="total"),
            AggregateField(function=AggregateFunction.SUM, field="amount", alias="total_amount"),
            AggregateField(function=AggregateFunction.AVG, field="price", distinct=True, alias="avg_price")
        ])
        
        result = builder.build(select_clause)
        assert "COUNT(*) AS `total`" in result
        assert "SUM(`amount`) AS `total_amount`" in result
        assert "AVG(DISTINCT `price`) AS `avg_price`" in result
    
    def test_expression_selection(self):
        """Test expression selection."""
        builder = SelectBuilder()
        select_clause = SelectClause(fields=[
            SelectExpression(expression="COUNT(*) + 1", alias="count_plus_one")
        ])
        
        result = builder.build(select_clause)
        assert result == "SELECT (COUNT(*) + 1) AS `count_plus_one`"


class TestFromBuilder:
    """Test FROM clause builder."""
    
    def test_simple_table(self):
        """Test simple table reference."""
        builder = FromBuilder()
        from_clause = FromClause(source=TableReference(table="users"))
        
        result = builder.build(from_clause)
        assert result == "FROM `users`"
    
    def test_table_with_alias(self):
        """Test table with alias."""
        builder = FromBuilder()
        from_clause = FromClause(source=TableReference(table="users", alias="u"))
        
        result = builder.build(from_clause)
        assert result == "FROM `users` AS `u`"
    
    def test_schema_qualified_table(self):
        """Test schema-qualified table name."""
        builder = FromBuilder()
        from_clause = FromClause(source=TableReference(table="public.users", alias="u"))
        
        result = builder.build(from_clause)
        assert result == "FROM `public`.`users` AS `u`"
    
    def test_subquery_reference(self):
        """Test subquery in FROM clause."""
        builder = FromBuilder()
        from_clause = FromClause(source=SubqueryReference(
            subquery="SELECT * FROM active_users",
            alias="au"
        ))
        
        result = builder.build(from_clause)
        assert result == "FROM (SELECT * FROM active_users) AS `au`"


class TestWhereBuilder:
    """Test WHERE clause builder."""
    
    def test_simple_condition(self):
        """Test simple WHERE condition."""
        builder = WhereBuilder()
        where_clause = WhereClause(condition=WhereCondition(
            field="age",
            operator=ComparisonOperator.GT,
            value=18
        ))
        
        where_sql, params = builder.build(where_clause)
        
        assert "WHERE `age` > :param_1" == where_sql
        assert params["param_1"] == 18
    
    def test_in_operator(self):
        """Test IN operator."""
        builder = WhereBuilder()
        where_clause = WhereClause(condition=WhereCondition(
            field="status",
            operator=ComparisonOperator.IN,
            value=["active", "pending"]
        ))
        
        where_sql, params = builder.build(where_clause)
        
        assert "`status` IN (:param_1, :param_2)" in where_sql
        assert params["param_1"] == "active"
        assert params["param_2"] == "pending"
    
    def test_null_operators(self):
        """Test IS NULL and IS NOT NULL operators."""
        builder = WhereBuilder()
        
        # Test IS NULL
        where_clause = WhereClause(condition=WhereCondition(
            field="deleted_at",
            operator=ComparisonOperator.IS_NULL,
            value=None
        ))
        
        where_sql, params = builder.build(where_clause)
        assert where_sql == "WHERE `deleted_at` IS NULL"
        assert len(params) == 0
    
    def test_between_operator(self):
        """Test BETWEEN operator."""
        builder = WhereBuilder()
        where_clause = WhereClause(condition=WhereCondition(
            field="created_at",
            operator=ComparisonOperator.BETWEEN,
            value=["2024-01-01", "2024-12-31"]
        ))
        
        where_sql, params = builder.build(where_clause)
        
        assert "`created_at` BETWEEN :param_1 AND :param_2" in where_sql
        assert params["param_1"] == "2024-01-01"
        assert params["param_2"] == "2024-12-31"
    
    def test_logical_and_group(self):
        """Test AND logical group."""
        builder = WhereBuilder()
        where_clause = WhereClause(condition=WhereGroup(
            operator=LogicalOperator.AND,
            conditions=[
                WhereCondition(field="age", operator=ComparisonOperator.GTE, value=18),
                WhereCondition(field="status", operator=ComparisonOperator.EQ, value="active")
            ]
        ))
        
        where_sql, params = builder.build(where_clause)
        
        assert "(`age` >= :param_1 AND `status` = :param_2)" in where_sql
        assert params["param_1"] == 18
        assert params["param_2"] == "active"
    
    def test_logical_or_group(self):
        """Test OR logical group.""" 
        builder = WhereBuilder()
        where_clause = WhereClause(condition=WhereGroup(
            operator=LogicalOperator.OR,
            conditions=[
                WhereCondition(field="vip", operator=ComparisonOperator.EQ, value=True),
                WhereCondition(field="priority", operator=ComparisonOperator.GT, value=5)
            ]
        ))
        
        where_sql, params = builder.build(where_clause)
        
        assert "(`vip` = :param_1 OR `priority` > :param_2)" in where_sql
        assert params["param_1"] is True
        assert params["param_2"] == 5
    
    def test_not_operator(self):
        """Test NOT logical operator."""
        builder = WhereBuilder()
        where_clause = WhereClause(condition=WhereGroup(
            operator=LogicalOperator.NOT,
            conditions=[
                WhereCondition(field="deleted", operator=ComparisonOperator.EQ, value=True)
            ]
        ))
        
        where_sql, params = builder.build(where_clause)
        
        assert "WHERE NOT (`deleted` = :param_1)" == where_sql
        assert params["param_1"] is True


class TestSQLBuilder:
    """Test complete SQL builder."""
    
    def test_simple_query(self):
        """Test simple SELECT query."""
        builder = SQLBuilder()
        query = QueryObject(
            select=SelectClause(fields=[
                SelectField(field="id"),
                SelectField(field="name")
            ]),
            from_clause=FromClause(source=TableReference(table="users"))
        )
        
        result = builder.build_query(query)
        
        sql = result.query.sql
        assert "SELECT `id`, `name`" in sql
        assert "FROM `users`" in sql
        assert result.dialect == DatabaseDialect.STANDARD
        assert "users" in result.tables_referenced
    
    def test_complex_query(self):
        """Test complex query with all clauses."""
        builder = SQLBuilder()
        query = QueryObject(
            select=SelectClause(fields=[
                SelectField(field="u.name", alias="user_name"),
                AggregateField(function=AggregateFunction.COUNT, field="o.id", alias="order_count")
            ]),
            from_clause=FromClause(source=TableReference(table="users", alias="u")),
            where=WhereClause(condition=WhereGroup(
                operator=LogicalOperator.AND,
                conditions=[
                    WhereCondition(field="u.active", operator=ComparisonOperator.EQ, value=True),
                    WhereCondition(field="u.age", operator=ComparisonOperator.GTE, value=18)
                ]
            )),
            order_by=OrderByClause(fields=[
                OrderByField(field="u.name", direction=SortDirection.ASC)
            ]),
            pagination=PaginationClause(limit=10, offset=20)
        )
        
        result = builder.build_query(query)
        sql = result.query.sql
        params = result.query.parameters
        
        # Verify SQL structure
        assert "SELECT `u`.`name` AS `user_name`, COUNT(`o`.`id`) AS `order_count`" in sql
        assert "FROM `users` AS `u`" in sql
        assert "WHERE (`u`.`active` = :param_1 AND `u`.`age` >= :param_2)" in sql
        assert "ORDER BY `u`.`name` ASC" in sql
        assert "LIMIT :limit_1" in sql
        assert "OFFSET :offset_1" in sql
        
        # Verify parameters
        assert params["param_1"] is True
        assert params["param_2"] == 18
        assert params["limit_1"] == 10
        assert params["offset_1"] == 20
        
        # Verify metadata
        assert result.estimated_complexity >= 1
        assert len(result.tables_referenced) >= 1


class TestSecurityValidation:
    """Test SQL injection prevention and security features."""
    
    def test_parameterized_queries(self):
        """Test that all user input is parameterized."""
        builder = SQLBuilder()
        query = QueryObject(
            select=SelectClause(fields=[SelectField(field="*")]),
            from_clause=FromClause(source=TableReference(table="users")),
            where=WhereClause(condition=WhereCondition(
                field="name",
                operator=ComparisonOperator.EQ,
                value="'; DROP TABLE users; --"  # SQL injection attempt
            ))
        )
        
        result = builder.build_query(query)
        sql = result.query.sql
        params = result.query.parameters
        
        # Verify that malicious input is parameterized
        assert "DROP TABLE" not in sql
        assert ":param_1" in sql
        assert "'; DROP TABLE users; --" in params.values()
    
    def test_identifier_validation(self):
        """Test SQL identifier validation."""
        builder = SQLBuilder()
        
        # Test valid identifiers
        assert builder.validate_identifier("users") is True
        assert builder.validate_identifier("user_name") is True
        assert builder.validate_identifier("table123") is True
        
        # Test invalid identifiers
        assert builder.validate_identifier("users; DROP TABLE") is False
        assert builder.validate_identifier("users--") is False
        assert builder.validate_identifier("/*comment*/") is False
    
    def test_parameter_placeholder_generation(self):
        """Test parameter placeholder generation for different dialects."""
        # Standard/SQLite dialect
        builder = SQLBuilder(DatabaseDialect.STANDARD)
        assert builder.get_parameter_placeholder("param1") == ":param1"
        
        # MySQL dialect
        builder = SQLBuilder(DatabaseDialect.MYSQL)
        assert builder.get_parameter_placeholder("param1") == "%(param1)s"
        
        # PostgreSQL dialect
        builder = SQLBuilder(DatabaseDialect.POSTGRESQL)
        assert builder.get_parameter_placeholder("param1") == "%(param1)s"


class TestComplexScenarios:
    """Test complex query scenarios and edge cases."""
    
    def test_nested_conditions(self):
        """Test deeply nested WHERE conditions."""
        builder = SQLBuilder()
        query = QueryObject(
            select=SelectClause(fields=[SelectField(field="*")]),
            from_clause=FromClause(source=TableReference(table="users")),
            where=WhereClause(condition=WhereGroup(
                operator=LogicalOperator.AND,
                conditions=[
                    WhereCondition(field="active", operator=ComparisonOperator.EQ, value=True),
                    WhereGroup(
                        operator=LogicalOperator.OR,
                        conditions=[
                            WhereCondition(field="vip", operator=ComparisonOperator.EQ, value=True),
                            WhereCondition(field="age", operator=ComparisonOperator.GT, value=65)
                        ]
                    )
                ]
            ))
        )
        
        result = builder.build_query(query)
        sql = result.query.sql
        
        # Should contain nested parentheses for proper logical grouping
        assert "(`active` = :param_1 AND (`vip` = :param_2 OR `age` > :param_3))" in sql
    
    def test_multiple_aggregate_functions(self):
        """Test query with multiple different aggregate functions."""
        builder = SQLBuilder()
        query = QueryObject(
            select=SelectClause(fields=[
                SelectField(field="category"),
                AggregateField(function=AggregateFunction.COUNT, alias="total_products"),
                AggregateField(function=AggregateFunction.MIN, field="price", alias="min_price"),
                AggregateField(function=AggregateFunction.MAX, field="price", alias="max_price"),
                AggregateField(function=AggregateFunction.AVG, field="price", alias="avg_price")
            ]),
            from_clause=FromClause(source=TableReference(table="products"))
        )
        
        result = builder.build_query(query)
        sql = result.query.sql
        
        assert "COUNT(*) AS `total_products`" in sql
        assert "MIN(`price`) AS `min_price`" in sql
        assert "MAX(`price`) AS `max_price`" in sql
        assert "AVG(`price`) AS `avg_price`" in sql
    
    def test_query_complexity_estimation(self):
        """Test query complexity estimation."""
        builder = SQLBuilder()
        
        # Simple query should have low complexity
        simple_query = QueryObject(
            select=SelectClause(fields=[SelectField(field="id")]),
            from_clause=FromClause(source=TableReference(table="users"))
        )
        
        complexity = builder.estimate_query_complexity(simple_query)
        assert complexity <= 3
        
        # Complex query should have higher complexity
        complex_query = QueryObject(
            select=SelectClause(fields=[
                SelectField(field=f"field_{i}") for i in range(10)
            ] + [
                AggregateField(function=AggregateFunction.COUNT, alias="count"),
                AggregateField(function=AggregateFunction.SUM, field="amount", alias="total")
            ]),
            from_clause=FromClause(source=TableReference(table="large_table")),
            where=WhereClause(condition=WhereGroup(
                operator=LogicalOperator.AND,
                conditions=[
                    WhereCondition(field=f"field_{i}", operator=ComparisonOperator.GT, value=i)
                    for i in range(5)
                ]
            )),
            order_by=OrderByClause(fields=[
                OrderByField(field=f"field_{i}") for i in range(3)
            ])
        )
        
        complexity = builder.estimate_query_complexity(complex_query)
        assert complexity >= 5
    
    def test_edge_case_empty_in_list(self):
        """Test edge case with empty IN list."""
        builder = WhereBuilder()
        
        with pytest.raises(ValueError, match="IN operator requires non-empty list"):
            WhereCondition(
                field="status",
                operator=ComparisonOperator.IN,
                value=[]
            )
    
    def test_malformed_between_values(self):
        """Test malformed BETWEEN values."""
        builder = WhereBuilder()
        
        with pytest.raises(ValueError, match="BETWEEN operator requires a 2-element"):
            builder._build_operator_expression(
                "field", 
                ComparisonOperator.BETWEEN, 
                [1, 2, 3]  # Too many values
            )