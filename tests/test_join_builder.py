"""
Tests for JOIN clause builder.

Epic 3 Story 3.1: 复杂JOIN查询支持
"""

import pytest
from src.query_api.models import (
    JoinClause, JoinsClause, JoinCondition, JoinType,
    TableReference, SubqueryReference,
    ComparisonOperator, DatabaseDialect
)
from src.query_api.builders.join_builder import JoinBuilder, JoinOptimizer


class TestJoinCondition:
    """Test JoinCondition model."""
    
    def test_simple_join_condition(self):
        """Test simple equality join condition."""
        condition = JoinCondition(
            left_field="users.id",
            right_field="orders.user_id",
            operator=ComparisonOperator.EQ
        )
        
        assert condition.left_field == "users.id"
        assert condition.right_field == "orders.user_id"
        assert condition.operator == ComparisonOperator.EQ
    
    def test_complex_expression_join_condition(self):
        """Test join condition with expressions."""
        condition = JoinCondition(
            left_field="COALESCE(u.region, 'default')",
            right_field="UPPER(r.name)",
            operator=ComparisonOperator.EQ
        )
        
        assert "COALESCE" in condition.left_field
        assert "UPPER" in condition.right_field
    
    def test_non_equality_join_condition(self):
        """Test join condition with non-equality operator."""
        condition = JoinCondition(
            left_field="o.order_date",
            right_field="p.valid_from",
            operator=ComparisonOperator.GTE
        )
        
        assert condition.operator == ComparisonOperator.GTE


class TestJoinClause:
    """Test JoinClause model."""
    
    def test_inner_join_clause(self):
        """Test INNER JOIN clause creation."""
        join = JoinClause(
            join_type=JoinType.INNER,
            source=TableReference(table="orders", alias="o"),
            conditions=[
                JoinCondition(
                    left_field="u.id",
                    right_field="o.user_id"
                )
            ]
        )
        
        assert join.join_type == JoinType.INNER
        assert join.get_target_alias() == "o"
    
    def test_left_join_with_multiple_conditions(self):
        """Test LEFT JOIN with multiple conditions."""
        join = JoinClause(
            join_type=JoinType.LEFT,
            source=TableReference(table="profiles", alias="p"),
            conditions=[
                JoinCondition(
                    left_field="u.id",
                    right_field="p.user_id"
                ),
                JoinCondition(
                    left_field="u.region",
                    right_field="p.region"
                )
            ]
        )
        
        assert join.join_type == JoinType.LEFT
        assert len(join.conditions) == 2
    
    def test_cross_join_validation(self):
        """Test that CROSS JOIN cannot have conditions."""
        with pytest.raises(ValueError, match="CROSS JOIN should not have ON conditions"):
            JoinClause(
                join_type=JoinType.CROSS,
                source=TableReference(table="categories"),
                conditions=[
                    JoinCondition(left_field="1", right_field="1")
                ]
            )
    
    def test_global_join_flag(self):
        """Test ClickHouse GLOBAL JOIN flag."""
        join = JoinClause(
            join_type=JoinType.INNER,
            source=TableReference(table="distributed_orders"),
            conditions=[
                JoinCondition(
                    left_field="u.id",
                    right_field="distributed_orders.user_id"
                )
            ],
            is_global=True
        )
        
        assert join.is_global is True
    
    def test_join_hints(self):
        """Test database-specific join hints."""
        join = JoinClause(
            join_type=JoinType.INNER,
            source=TableReference(table="small_table"),
            conditions=[
                JoinCondition(left_field="id", right_field="ref_id")
            ],
            join_hints={"broadcast": True}
        )
        
        assert join.join_hints["broadcast"] is True


class TestJoinBuilder:
    """Test JoinBuilder SQL generation."""
    
    @pytest.fixture
    def builder(self):
        """Create JoinBuilder instance."""
        return JoinBuilder(quote_identifiers=True)
    
    @pytest.fixture
    def clickhouse_builder(self):
        """Create JoinBuilder for ClickHouse dialect."""
        return JoinBuilder(quote_identifiers=True, dialect=DatabaseDialect.CLICKHOUSE)
    
    def test_simple_inner_join(self, builder):
        """Test simple INNER JOIN SQL generation."""
        joins = JoinsClause(joins=[
            JoinClause(
                join_type=JoinType.INNER,
                source=TableReference(table="orders", alias="o"),
                conditions=[
                    JoinCondition(
                        left_field="users.id",
                        right_field="o.user_id"
                    )
                ]
            )
        ])
        
        sql, params = builder.build(joins)
        
        assert "INNER JOIN" in sql
        assert "`orders` AS `o`" in sql
        assert "`users`.`id` = `o`.`user_id`" in sql
        assert params == {}
    
    def test_left_outer_join(self, builder):
        """Test LEFT OUTER JOIN SQL generation."""
        joins = JoinsClause(joins=[
            JoinClause(
                join_type=JoinType.LEFT,
                source=TableReference(table="profiles", alias="p"),
                conditions=[
                    JoinCondition(
                        left_field="u.id",
                        right_field="p.user_id"
                    )
                ]
            )
        ])
        
        sql, params = builder.build(joins)
        
        assert "LEFT OUTER JOIN" in sql
        assert "`profiles` AS `p`" in sql
    
    def test_multiple_joins(self, builder):
        """Test multiple JOINs in sequence."""
        joins = JoinsClause(joins=[
            JoinClause(
                join_type=JoinType.INNER,
                source=TableReference(table="orders", alias="o"),
                conditions=[
                    JoinCondition(left_field="u.id", right_field="o.user_id")
                ]
            ),
            JoinClause(
                join_type=JoinType.LEFT,
                source=TableReference(table="order_items", alias="oi"),
                conditions=[
                    JoinCondition(left_field="o.id", right_field="oi.order_id")
                ]
            ),
            JoinClause(
                join_type=JoinType.INNER,
                source=TableReference(table="products", alias="p"),
                conditions=[
                    JoinCondition(left_field="oi.product_id", right_field="p.id")
                ]
            )
        ])
        
        sql, params = builder.build(joins)
        
        assert sql.count("INNER JOIN") == 2
        assert sql.count("LEFT OUTER JOIN") == 1
        assert "`orders` AS `o`" in sql
        assert "`order_items` AS `oi`" in sql
        assert "`products` AS `p`" in sql
    
    def test_cross_join(self, builder):
        """Test CROSS JOIN SQL generation."""
        joins = JoinsClause(joins=[
            JoinClause(
                join_type=JoinType.CROSS,
                source=TableReference(table="categories", alias="c")
            )
        ])
        
        sql, params = builder.build(joins)
        
        assert "CROSS JOIN" in sql
        assert "`categories` AS `c`" in sql
        assert " ON " not in sql  # CROSS JOIN has no ON clause
    
    def test_complex_join_conditions(self, builder):
        """Test JOIN with complex conditions."""
        joins = JoinsClause(joins=[
            JoinClause(
                join_type=JoinType.INNER,
                source=TableReference(table="sales", alias="s"),
                conditions=[
                    JoinCondition(
                        left_field="p.id",
                        right_field="s.product_id"
                    ),
                    JoinCondition(
                        left_field="s.sale_date",
                        right_field="CURRENT_DATE",
                        operator=ComparisonOperator.LTE
                    )
                ]
            )
        ])
        
        sql, params = builder.build(joins)
        
        assert "`p`.`id` = `s`.`product_id`" in sql
        assert "`s`.`sale_date` <= CURRENT_DATE" in sql
        assert " AND " in sql
    
    def test_expression_join_conditions(self, builder):
        """Test JOIN with expression-based conditions."""
        joins = JoinsClause(joins=[
            JoinClause(
                join_type=JoinType.INNER,
                source=TableReference(table="regions", alias="r"),
                conditions=[
                    JoinCondition(
                        left_field="COALESCE(u.region, 'default')",
                        right_field="UPPER(r.name)"
                    )
                ]
            )
        ])
        
        sql, params = builder.build(joins)
        
        assert "COALESCE(u.region, 'default')" in sql
        assert "UPPER(r.name)" in sql
        # Expressions should not be quoted
        assert "`COALESCE`" not in sql
    
    def test_clickhouse_global_join(self, clickhouse_builder):
        """Test ClickHouse GLOBAL JOIN SQL generation."""
        joins = JoinsClause(joins=[
            JoinClause(
                join_type=JoinType.INNER,
                source=TableReference(table="distributed_orders", alias="do"),
                conditions=[
                    JoinCondition(left_field="u.id", right_field="do.user_id")
                ],
                is_global=True
            )
        ])
        
        sql, params = clickhouse_builder.build(joins)
        
        assert "GLOBAL INNER JOIN" in sql
        assert "`distributed_orders` AS `do`" in sql
    
    def test_full_outer_join(self, builder):
        """Test FULL OUTER JOIN SQL generation."""
        joins = JoinsClause(joins=[
            JoinClause(
                join_type=JoinType.FULL,
                source=TableReference(table="table_a", alias="a"),
                conditions=[
                    JoinCondition(left_field="a.key", right_field="b.key")
                ]
            )
        ])
        
        sql, params = builder.build(joins)
        
        assert "FULL OUTER JOIN" in sql


class TestJoinOptimizer:
    """Test JOIN optimization strategies."""
    
    def test_join_order_optimization(self):
        """Test JOIN order optimization."""
        optimizer = JoinOptimizer(statistics={
            "small_table": {"row_count": 100},
            "medium_table": {"row_count": 10000},
            "large_table": {"row_count": 1000000}
        })
        
        joins = [
            JoinClause(
                join_type=JoinType.LEFT,
                source=TableReference(table="large_table"),
                conditions=[JoinCondition(left_field="id", right_field="ref_id")]
            ),
            JoinClause(
                join_type=JoinType.INNER,
                source=TableReference(table="small_table"),
                conditions=[JoinCondition(left_field="id", right_field="ref_id")]
            ),
            JoinClause(
                join_type=JoinType.INNER,
                source=TableReference(table="medium_table"),
                conditions=[JoinCondition(left_field="id", right_field="ref_id")]
            )
        ]
        
        optimized = optimizer.optimize_join_order(joins)
        
        # INNER joins should come before OUTER joins
        assert optimized[0].join_type == JoinType.INNER
        assert optimized[1].join_type == JoinType.INNER
        assert optimized[2].join_type == JoinType.LEFT
        
        # Within INNER joins, smaller tables should come first
        assert optimized[0].source.table == "small_table"
        assert optimized[1].source.table == "medium_table"
    
    def test_join_hint_suggestions(self):
        """Test JOIN hint suggestions based on statistics."""
        optimizer = JoinOptimizer(statistics={
            "tiny_table": {"row_count": 500},
            "huge_table": {"row_count": 10000000}
        })
        
        # Small table should get broadcast hint
        small_join = JoinClause(
            join_type=JoinType.INNER,
            source=TableReference(table="tiny_table"),
            conditions=[JoinCondition(left_field="id", right_field="ref_id")]
        )
        hints = optimizer.suggest_join_hints(small_join)
        assert hints.get("broadcast") is True
        
        # Large table should get merge hint
        large_join = JoinClause(
            join_type=JoinType.INNER,
            source=TableReference(table="huge_table"),
            conditions=[JoinCondition(left_field="id", right_field="ref_id")]
        )
        hints = optimizer.suggest_join_hints(large_join)
        assert hints.get("merge") is True


class TestIntegrationWithSQLBuilder:
    """Test integration of JOIN builder with main SQL builder."""
    
    def test_complete_query_with_joins(self):
        """Test complete query generation with JOINs."""
        from src.query_api.models import (
            QueryObject, SelectClause, SelectField,
            FromClause, TableReference
        )
        from src.query_api.builders.sql_builder import SQLBuilder
        
        # Create a query with JOINs
        query = QueryObject(
            select=SelectClause(fields=[
                SelectField(field="u.name"),
                SelectField(field="o.order_id"),
                SelectField(field="p.product_name")
            ]),
            from_clause=FromClause(
                source=TableReference(table="users", alias="u")
            ),
            joins=JoinsClause(joins=[
                JoinClause(
                    join_type=JoinType.INNER,
                    source=TableReference(table="orders", alias="o"),
                    conditions=[
                        JoinCondition(left_field="u.id", right_field="o.user_id")
                    ]
                ),
                JoinClause(
                    join_type=JoinType.LEFT,
                    source=TableReference(table="products", alias="p"),
                    conditions=[
                        JoinCondition(left_field="o.product_id", right_field="p.id")
                    ]
                )
            ])
        )
        
        builder = SQLBuilder()
        result = builder.build_query(query)
        
        sql = result.query.sql
        
        # Check that all parts are present
        assert "SELECT" in sql
        assert "`u`.`name`" in sql
        assert "`o`.`order_id`" in sql
        assert "`p`.`product_name`" in sql
        assert "FROM `users` AS `u`" in sql
        assert "INNER JOIN `orders` AS `o`" in sql
        assert "LEFT OUTER JOIN `products` AS `p`" in sql
        assert "`u`.`id` = `o`.`user_id`" in sql
        assert "`o`.`product_id` = `p`.`id`" in sql