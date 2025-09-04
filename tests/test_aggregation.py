"""
Comprehensive test suite for aggregation features (GROUP BY, HAVING, aggregates).

Tests GROUP BY, HAVING clauses, and aggregate functions with various combinations
and edge cases.
"""

import pytest
from src.query_api.models import (
    QueryObject, SelectClause, SelectField, AggregateField,
    FromClause, TableReference,
    WhereClause, WhereCondition,
    GroupByClause, GroupByField,
    HavingClause, HavingCondition, HavingGroup,
    OrderByField, OrderByClause,
    ComparisonOperator, LogicalOperator, AggregateFunction
)
from src.query_api.builders import SQLBuilder, GroupByBuilder, HavingBuilder
from src.query_api.builders.base import DatabaseDialect


class TestGroupByBuilder:
    """Test GROUP BY clause builder."""
    
    def test_single_field_group_by(self):
        """Test GROUP BY with single field."""
        builder = GroupByBuilder()
        group_by_clause = GroupByClause(fields=[
            GroupByField(field="category")
        ])
        
        result = builder.build(group_by_clause)
        assert result == "GROUP BY `category`"
    
    def test_multiple_fields_group_by(self):
        """Test GROUP BY with multiple fields."""
        builder = GroupByBuilder()
        group_by_clause = GroupByClause(fields=[
            GroupByField(field="category"),
            GroupByField(field="region"),
            GroupByField(field="year")
        ])
        
        result = builder.build(group_by_clause)
        assert result == "GROUP BY `category`, `region`, `year`"
    
    def test_qualified_field_group_by(self):
        """Test GROUP BY with table-qualified fields."""
        builder = GroupByBuilder()
        group_by_clause = GroupByClause(fields=[
            GroupByField(field="users.department"),
            GroupByField(field="orders.status")
        ])
        
        result = builder.build(group_by_clause)
        assert result == "GROUP BY `users`.`department`, `orders`.`status`"
    
    def test_expression_group_by(self):
        """Test GROUP BY with expressions."""
        builder = GroupByBuilder()
        group_by_clause = GroupByClause(fields=[
            GroupByField(field="DATE(created_at)"),
            GroupByField(field="YEAR(order_date)")
        ])
        
        result = builder.build(group_by_clause)
        assert result == "GROUP BY DATE(created_at), YEAR(order_date)"
    
    def test_empty_group_by(self):
        """Test empty GROUP BY clause."""
        builder = GroupByBuilder()
        group_by_clause = GroupByClause(fields=[])
        
        with pytest.raises(ValueError, match="At least one field must be specified"):
            builder.build(group_by_clause)


class TestHavingBuilder:
    """Test HAVING clause builder."""
    
    def test_simple_having_condition(self):
        """Test HAVING with simple condition."""
        builder = HavingBuilder()
        having_clause = HavingClause(conditions=[
            HavingCondition(
                field="COUNT(*)",
                operator=ComparisonOperator.GT,
                value=10
            )
        ])
        
        result_sql, params = builder.build(having_clause)
        assert result_sql == "HAVING COUNT(*) > :having_val_1"
        assert params == {"having_val_1": 10}
    
    def test_multiple_having_conditions(self):
        """Test HAVING with multiple conditions."""
        builder = HavingBuilder()
        having_clause = HavingClause(
            conditions=[
                HavingCondition(field="COUNT(*)", operator=ComparisonOperator.GT, value=5),
                HavingCondition(field="SUM(amount)", operator=ComparisonOperator.LTE, value=1000.0)
            ],
            operator=LogicalOperator.AND
        )
        
        result_sql, params = builder.build(having_clause)
        assert result_sql == "HAVING COUNT(*) > :having_val_1 AND SUM(amount) <= :having_val_2"
        assert params == {"having_val_1": 5, "having_val_2": 1000.0}
    
    def test_having_with_null_check(self):
        """Test HAVING with NULL checks."""
        builder = HavingBuilder()
        having_clause = HavingClause(conditions=[
            HavingCondition(
                field="AVG(price)",
                operator=ComparisonOperator.IS_NOT_NULL
            )
        ])
        
        result_sql, params = builder.build(having_clause)
        assert result_sql == "HAVING AVG(price) IS NOT NULL"
        assert params == {}
    
    def test_having_with_in_operator(self):
        """Test HAVING with IN operator."""
        builder = HavingBuilder()
        having_clause = HavingClause(conditions=[
            HavingCondition(
                field="MAX(status)",
                operator=ComparisonOperator.IN,
                value=["active", "pending", "completed"]
            )
        ])
        
        result_sql, params = builder.build(having_clause)
        assert result_sql == "HAVING MAX(status) IN (:having_in_1, :having_in_2, :having_in_3)"
        assert len(params) == 3
        assert set(params.values()) == {"active", "pending", "completed"}
    
    def test_having_with_between(self):
        """Test HAVING with BETWEEN operator."""
        builder = HavingBuilder()
        having_clause = HavingClause(conditions=[
            HavingCondition(
                field="SUM(amount)",
                operator=ComparisonOperator.BETWEEN,
                value=[1000, 5000]
            )
        ])
        
        result_sql, params = builder.build(having_clause)
        assert result_sql == "HAVING SUM(amount) BETWEEN :having_between_start_1 AND :having_between_end_2"
        assert len(params) == 2
        assert 1000 in params.values()
        assert 5000 in params.values()
    
    def test_having_group_conditions(self):
        """Test HAVING with grouped conditions."""
        builder = HavingBuilder()
        having_clause = HavingClause(conditions=[
            HavingGroup(
                conditions=[
                    HavingCondition(field="COUNT(*)", operator=ComparisonOperator.GT, value=10),
                    HavingCondition(field="AVG(price)", operator=ComparisonOperator.LT, value=100.0)
                ],
                operator=LogicalOperator.OR
            )
        ])
        
        result_sql, params = builder.build(having_clause)
        assert result_sql == "HAVING (COUNT(*) > :having_val_1 OR AVG(price) < :having_val_2)"
        assert params == {"having_val_1": 10, "having_val_2": 100.0}


class TestAggregateQueries:
    """Test complete aggregation queries."""
    
    def test_basic_group_by_with_count(self):
        """Test basic GROUP BY with COUNT."""
        query = QueryObject(
            select=SelectClause(fields=[
                SelectField(field="category"),
                AggregateField(function=AggregateFunction.COUNT, alias="total_count")
            ]),
            from_clause=FromClause(table=TableReference(name="products")),
            group_by=GroupByClause(fields=[
                GroupByField(field="category")
            ])
        )
        
        builder = SQLBuilder()
        result = builder.build_query(query)
        
        expected_sql = """SELECT `category`, COUNT(*) AS `total_count`
FROM `products`
GROUP BY `category`"""
        
        assert result.query.sql.strip() == expected_sql.strip()
    
    def test_group_by_with_multiple_aggregates(self):
        """Test GROUP BY with multiple aggregates."""
        query = QueryObject(
            select=SelectClause(fields=[
                SelectField(field="region"),
                AggregateField(function=AggregateFunction.COUNT, alias="order_count"),
                AggregateField(function=AggregateFunction.SUM, field="amount", alias="total_amount"),
                AggregateField(function=AggregateFunction.AVG, field="amount", alias="avg_amount")
            ]),
            from_clause=FromClause(table=TableReference(name="orders")),
            group_by=GroupByClause(fields=[
                GroupByField(field="region")
            ])
        )
        
        builder = SQLBuilder()
        result = builder.build_query(query)
        
        expected_sql = """SELECT `region`, COUNT(*) AS `order_count`, SUM(`amount`) AS `total_amount`, AVG(`amount`) AS `avg_amount`
FROM `orders`
GROUP BY `region`"""
        
        assert result.query.sql.strip() == expected_sql.strip()
    
    def test_group_by_with_having(self):
        """Test GROUP BY with HAVING clause."""
        query = QueryObject(
            select=SelectClause(fields=[
                SelectField(field="category"),
                AggregateField(function=AggregateFunction.COUNT, alias="product_count"),
                AggregateField(function=AggregateFunction.AVG, field="price", alias="avg_price")
            ]),
            from_clause=FromClause(table=TableReference(name="products")),
            group_by=GroupByClause(fields=[
                GroupByField(field="category")
            ]),
            having=HavingClause(conditions=[
                HavingCondition(field="COUNT(*)", operator=ComparisonOperator.GT, value=5),
                HavingCondition(field="AVG(price)", operator=ComparisonOperator.LT, value=100.0)
            ])
        )
        
        builder = SQLBuilder()
        result = builder.build_query(query)
        
        expected_sql = """SELECT `category`, COUNT(*) AS `product_count`, AVG(`price`) AS `avg_price`
FROM `products`
GROUP BY `category`
HAVING COUNT(*) > :having_val_1 AND AVG(price) < :having_val_2"""
        
        assert result.query.sql.strip() == expected_sql.strip()
        assert result.query.parameters == {"having_val_1": 5, "having_val_2": 100.0}
    
    def test_complex_aggregation_query(self):
        """Test complex aggregation with WHERE, GROUP BY, HAVING, and ORDER BY."""
        query = QueryObject(
            select=SelectClause(fields=[
                SelectField(field="category"),
                SelectField(field="region"),
                AggregateField(function=AggregateFunction.COUNT, alias="order_count"),
                AggregateField(function=AggregateFunction.SUM, field="amount", alias="total_revenue")
            ]),
            from_clause=FromClause(table=TableReference(name="orders")),
            where=WhereClause(conditions=[
                WhereCondition(field="status", operator=ComparisonOperator.EQ, value="completed")
            ]),
            group_by=GroupByClause(fields=[
                GroupByField(field="category"),
                GroupByField(field="region")
            ]),
            having=HavingClause(conditions=[
                HavingCondition(field="COUNT(*)", operator=ComparisonOperator.GTE, value=10),
                HavingCondition(field="SUM(amount)", operator=ComparisonOperator.GT, value=1000.0)
            ]),
            order_by=OrderByClause(fields=[
                OrderByField(field="total_revenue", direction="desc")
            ])
        )
        
        builder = SQLBuilder()
        result = builder.build_query(query)
        
        # Verify SQL structure contains all expected clauses
        sql = result.query.sql
        assert "SELECT" in sql
        assert "FROM" in sql
        assert "WHERE" in sql
        assert "GROUP BY" in sql
        assert "HAVING" in sql
        assert "ORDER BY" in sql
        
        # Verify parameters
        assert "where_1" in result.query.parameters  # WHERE parameter
        assert "having_val_1" in result.query.parameters  # HAVING parameters
        assert "having_val_2" in result.query.parameters
    
    def test_distinct_aggregate(self):
        """Test DISTINCT aggregates."""
        query = QueryObject(
            select=SelectClause(fields=[
                SelectField(field="category"),
                AggregateField(function=AggregateFunction.COUNT, field="user_id", distinct=True, alias="unique_users")
            ]),
            from_clause=FromClause(table=TableReference(name="orders")),
            group_by=GroupByClause(fields=[
                GroupByField(field="category")
            ])
        )
        
        builder = SQLBuilder()
        result = builder.build_query(query)
        
        expected_sql = """SELECT `category`, COUNT(DISTINCT `user_id`) AS `unique_users`
FROM `orders`
GROUP BY `category`"""
        
        assert result.query.sql.strip() == expected_sql.strip()
    
    def test_expression_in_group_by(self):
        """Test GROUP BY with date expressions."""
        query = QueryObject(
            select=SelectClause(fields=[
                SelectField(field="DATE(created_at)", alias="order_date"),
                AggregateField(function=AggregateFunction.COUNT, alias="daily_orders")
            ]),
            from_clause=FromClause(table=TableReference(name="orders")),
            group_by=GroupByClause(fields=[
                GroupByField(field="DATE(created_at)")
            ])
        )
        
        builder = SQLBuilder()
        result = builder.build_query(query)
        
        expected_sql = """SELECT DATE(created_at) AS `order_date`, COUNT(*) AS `daily_orders`
FROM `orders`
GROUP BY DATE(created_at)"""
        
        assert result.query.sql.strip() == expected_sql.strip()


class TestAggregationValidation:
    """Test aggregation validation and edge cases."""
    
    def test_group_by_field_validation(self):
        """Test GROUP BY field validation."""
        with pytest.raises(ValueError):
            GroupByField(field="")
        
        with pytest.raises(ValueError):
            GroupByField(field="   ")
    
    def test_having_condition_validation(self):
        """Test HAVING condition validation."""
        # Test NULL operators don't need values
        condition = HavingCondition(field="COUNT(*)", operator=ComparisonOperator.IS_NULL)
        assert condition.value is None
        
        # Test IN operator needs list
        with pytest.raises(ValueError):
            HavingCondition(
                field="MAX(status)", 
                operator=ComparisonOperator.IN, 
                value="not_a_list"
            )
        
        # Test BETWEEN needs exactly 2 values
        with pytest.raises(ValueError):
            HavingCondition(
                field="SUM(amount)", 
                operator=ComparisonOperator.BETWEEN, 
                value=[100]  # Only one value
            )
    
    def test_query_validation_with_group_by(self):
        """Test query validation includes GROUP BY fields."""
        # This should pass validation
        query = QueryObject(
            select=SelectClause(fields=[
                SelectField(field="category"),
                AggregateField(function=AggregateFunction.COUNT, alias="count")
            ]),
            from_clause=FromClause(table=TableReference(name="products")),
            group_by=GroupByClause(fields=[
                GroupByField(field="category")
            ])
        )
        
        # Should not raise validation errors
        assert query.group_by is not None
        assert len(query.group_by.fields) == 1