"""
Comprehensive test suite for Universal Query API models.

Tests all Pydantic models for validation, serialization, and business logic.
"""

import pytest
from datetime import datetime
from typing import Any, Dict

from query_api.models import (
    # Base and enums
    BaseModel, 
    ComparisonOperator,
    JoinType,
    SortDirection,
    LogicalOperator,
    
    # Query components
    SelectField,
    SelectExpression,
    AggregateField,
    SelectClause,
    TableReference,
    FromClause,
    WhereCondition,
    WhereGroup,
    WhereClause,
    JoinCondition,
    JoinClause,
    OrderByField,
    OrderByClause,
    PaginationClause,
    
    # Main models
    QueryObject,
    QueryRequest,
    QueryResult,
    QueryMetadata,
    ErrorDetail,
    APIResponse,
    ErrorResponse,
    SuccessResponse,
)


class TestBaseModel:
    """Test the base model functionality."""
    
    def test_base_model_json_schema(self):
        """Test JSON schema generation."""
        class TestModel(BaseModel):
            name: str
            count: int = 10
        
        schema = TestModel.model_json_schema()
        assert "$schema" not in schema  # Added by model_dump_json_schema
        
        # Test enhanced schema
        enhanced = TestModel(name="test").model_dump_json_schema()
        assert enhanced["$schema"] == "https://json-schema.org/draft/2020-12/schema"
        assert enhanced["additionalProperties"] is False


class TestEnums:
    """Test enumeration values and behavior."""
    
    def test_comparison_operators(self):
        """Test all comparison operators."""
        assert ComparisonOperator.EQ.value == "eq"
        assert ComparisonOperator.IN.value == "in"
        assert ComparisonOperator.IS_NULL.value == "isNull"
        assert ComparisonOperator.BETWEEN.value == "between"
    
    def test_join_types(self):
        """Test join type values."""
        assert JoinType.INNER.value == "inner"
        assert JoinType.LEFT.value == "left"
        assert JoinType.CROSS.value == "cross"
    
    def test_sort_directions(self):
        """Test sort direction values."""
        assert SortDirection.ASC.value == "asc"
        assert SortDirection.DESC.value == "desc"


class TestSelectModels:
    """Test SELECT clause models."""
    
    def test_select_field_basic(self):
        """Test basic field selection."""
        field = SelectField(field="user_id")
        assert field.field == "user_id"
        assert field.alias is None
    
    def test_select_field_with_alias(self):
        """Test field selection with alias."""
        field = SelectField(field="users.name", alias="user_name")
        assert field.field == "users.name"
        assert field.alias == "user_name"
    
    def test_select_field_validation(self):
        """Test field validation errors."""
        with pytest.raises(ValueError, match="Field name cannot be empty"):
            SelectField(field="")
        
        with pytest.raises(ValueError, match="Alias cannot be empty string"):
            SelectField(field="name", alias="")
    
    def test_select_expression(self):
        """Test expression selection."""
        expr = SelectExpression(
            expression="COUNT(*)",
            alias="total_count"
        )
        assert expr.expression == "COUNT(*)"
        assert expr.alias == "total_count"
    
    def test_aggregate_field(self):
        """Test aggregate function field."""
        from query_api.models.enums import AggregateFunction
        
        agg = AggregateField(
            function=AggregateFunction.SUM,
            field="amount",
            alias="total_amount"
        )
        assert agg.function == AggregateFunction.SUM
        assert agg.field == "amount"
        assert agg.alias == "total_amount"
    
    def test_select_clause(self):
        """Test complete SELECT clause."""
        clause = SelectClause(
            fields=[
                SelectField(field="id"),
                SelectField(field="name", alias="user_name")
            ],
            distinct=True
        )
        assert len(clause.fields) == 2
        assert clause.distinct is True


class TestFromModels:
    """Test FROM clause models."""
    
    def test_table_reference(self):
        """Test basic table reference."""
        table = TableReference(table="users")
        assert table.table == "users"
        assert table.alias is None
    
    def test_table_reference_with_alias(self):
        """Test table reference with alias."""
        table = TableReference(table="public.users", alias="u")
        assert table.table == "public.users"
        assert table.alias == "u"
    
    def test_table_reference_validation(self):
        """Test table name validation."""
        with pytest.raises(ValueError, match="Table name cannot be empty"):
            TableReference(table="")
    
    def test_from_clause(self):
        """Test FROM clause."""
        table_ref = TableReference(table="users", alias="u")
        from_clause = FromClause(source=table_ref)
        
        assert from_clause.get_table_name() == "u"
        assert from_clause.get_source_identifier() == "users AS u"


class TestWhereModels:
    """Test WHERE clause models."""
    
    def test_where_condition_basic(self):
        """Test basic WHERE condition."""
        condition = WhereCondition(
            field="age",
            operator=ComparisonOperator.GT,
            value=18
        )
        assert condition.field == "age"
        assert condition.operator == ComparisonOperator.GT
        assert condition.value == 18
    
    def test_where_condition_in_operator(self):
        """Test IN operator validation."""
        condition = WhereCondition(
            field="status", 
            operator=ComparisonOperator.IN,
            value=["active", "pending"]
        )
        assert condition.value == ["active", "pending"]
    
    def test_where_condition_null_operator(self):
        """Test NULL operator validation."""
        condition = WhereCondition(
            field="deleted_at",
            operator=ComparisonOperator.IS_NULL,
            value=None
        )
        assert condition.value is None
    
    def test_where_condition_validation_errors(self):
        """Test WHERE condition validation errors."""
        # IN operator requires list
        with pytest.raises(ValueError, match="Value must be a list"):
            WhereCondition(
                field="status",
                operator=ComparisonOperator.IN,
                value="active"
            )
        
        # IS_NULL requires None value
        with pytest.raises(ValueError, match="Value must be None"):
            WhereCondition(
                field="deleted_at",
                operator=ComparisonOperator.IS_NULL,
                value="something"
            )
    
    def test_where_group(self):
        """Test WHERE condition grouping."""
        group = WhereGroup(
            operator=LogicalOperator.AND,
            conditions=[
                WhereCondition(field="age", operator=ComparisonOperator.GT, value=18),
                WhereCondition(field="active", operator=ComparisonOperator.EQ, value=True)
            ]
        )
        assert group.operator == LogicalOperator.AND
        assert len(group.conditions) == 2
    
    def test_where_clause_field_extraction(self):
        """Test field extraction from WHERE clause."""
        condition = WhereCondition(field="users.age", operator=ComparisonOperator.GT, value=18)
        clause = WhereClause(condition=condition)
        
        fields = clause.get_referenced_fields()
        assert "users.age" in fields


class TestJoinModels:
    """Test JOIN clause models."""
    
    def test_join_condition(self):
        """Test JOIN condition."""
        condition = JoinCondition(
            left_field="users.id",
            right_field="orders.user_id"
        )
        assert condition.left_field == "users.id"
        assert condition.right_field == "orders.user_id"
    
    def test_join_clause(self):
        """Test JOIN clause."""
        join = JoinClause(
            join_type=JoinType.INNER,
            source=TableReference(table="orders", alias="o"),
            conditions=[
                JoinCondition(left_field="users.id", right_field="o.user_id")
            ]
        )
        assert join.join_type == JoinType.INNER
        assert join.get_target_alias() == "o"
    
    def test_cross_join_validation(self):
        """Test CROSS JOIN validation (no conditions allowed)."""
        with pytest.raises(ValueError, match="CROSS JOIN should not have join conditions"):
            JoinClause(
                join_type=JoinType.CROSS,
                source=TableReference(table="categories"),
                conditions=[
                    JoinCondition(left_field="a", right_field="b")
                ]
            )


class TestOrderingModels:
    """Test ORDER BY clause models."""
    
    def test_order_by_field(self):
        """Test ORDER BY field."""
        field = OrderByField(
            field="created_at",
            direction=SortDirection.DESC
        )
        assert field.field == "created_at"
        assert field.direction == SortDirection.DESC
    
    def test_order_by_clause(self):
        """Test ORDER BY clause."""
        clause = OrderByClause(
            fields=[
                OrderByField(field="priority", direction=SortDirection.DESC),
                OrderByField(field="name", direction=SortDirection.ASC)
            ]
        )
        assert len(clause.fields) == 2
        
        fields = clause.get_referenced_fields()
        assert "priority" in fields
        assert "name" in fields


class TestPaginationModels:
    """Test pagination models."""
    
    def test_pagination_basic(self):
        """Test basic pagination."""
        pagination = PaginationClause(limit=10, offset=20)
        assert pagination.limit == 10
        assert pagination.offset == 20
        assert pagination.has_pagination() is True
    
    def test_pagination_from_page(self):
        """Test creating pagination from page number."""
        pagination = PaginationClause.from_page(page=3, page_size=20)
        assert pagination.limit == 20
        assert pagination.offset == 40
        
        page_info = pagination.get_page_info()
        assert page_info["page"] == 3
        assert page_info["page_size"] == 20
    
    def test_pagination_validation(self):
        """Test pagination validation."""
        with pytest.raises(ValueError, match="LIMIT must be greater than 0"):
            PaginationClause(limit=0)
        
        with pytest.raises(ValueError, match="OFFSET must be greater than or equal to 0"):
            PaginationClause(offset=-1)


class TestQueryModels:
    """Test complete query models."""
    
    def test_query_object_basic(self):
        """Test basic query object."""
        query = QueryObject(
            select=SelectClause(
                fields=[SelectField(field="id"), SelectField(field="name")]
            ),
            from_clause=FromClause(
                source=TableReference(table="users")
            )
        )
        
        assert len(query.select.fields) == 2
        tables = query.get_referenced_tables()
        assert "users" in tables
    
    def test_query_request(self):
        """Test complete query request."""
        query_obj = QueryObject(
            select=SelectClause(fields=[SelectField(field="*")]),
            from_clause=FromClause(source=TableReference(table="users"))
        )
        
        request = QueryRequest(
            query=query_obj,
            data_source="clickhouse_main",
            dry_run=True,
            timeout_seconds=60
        )
        
        assert request.data_source == "clickhouse_main"
        assert request.dry_run is True
        assert request.get_effective_timeout() == 60
        assert request.is_read_only() is True


class TestResponseModels:
    """Test response models."""
    
    def test_query_metadata(self):
        """Test query metadata."""
        metadata = QueryMetadata(
            execution_time_ms=156.7,
            rows_returned=100,
            data_source="clickhouse_main",
            cache_hit=False
        )
        assert metadata.execution_time_ms == 156.7
        assert metadata.rows_returned == 100
        assert metadata.cache_hit is False
    
    def test_query_result(self):
        """Test query result."""
        result = QueryResult(
            columns=["id", "name", "email"],
            rows=[
                [1, "John", "john@example.com"],
                [2, "Jane", "jane@example.com"]
            ],
            row_count=2
        )
        
        assert result.columns == ["id", "name", "email"]
        assert len(result.rows) == 2
        assert result.row_count == 2
        
        dict_rows = result.to_dict_rows()
        assert dict_rows[0]["name"] == "John"
        assert dict_rows[1]["email"] == "jane@example.com"
    
    def test_error_response(self):
        """Test error response creation."""
        error_response = ErrorResponse.create(
            error_code="INVALID_QUERY",
            message="Invalid field name in SELECT clause",
            field="query.select.fields[0].field"
        )
        
        assert error_response.success is False
        assert error_response.data is None
        assert error_response.error.error_code == "INVALID_QUERY"
        assert error_response.error.field == "query.select.fields[0].field"
    
    def test_success_response(self):
        """Test success response creation."""
        result = QueryResult(
            columns=["count"],
            rows=[[42]],
            row_count=1
        )
        
        metadata = QueryMetadata(
            execution_time_ms=89.1,
            rows_returned=1,
            data_source="clickhouse_main"
        )
        
        response = SuccessResponse.create(
            data=result,
            meta=metadata
        )
        
        assert response.success is True
        assert response.error is None
        assert response.data.row_count == 1
        assert response.meta.execution_time_ms == 89.1


class TestValidationScenarios:
    """Test complex validation scenarios."""
    
    def test_complex_query_validation(self):
        """Test validation of a complex query."""
        # This would fail validation due to unknown table reference
        # but for now we have basic validation
        query = QueryObject(
            select=SelectClause(
                fields=[
                    SelectField(field="u.name", alias="user_name"),
                    SelectField(field="COUNT(o.id)", alias="order_count")
                ]
            ),
            from_clause=FromClause(
                source=TableReference(table="users", alias="u")
            )
        )
        
        # Should not raise validation errors for now
        assert query is not None
        assert len(query.get_referenced_tables()) == 1
    
    def test_json_serialization(self):
        """Test JSON serialization of models."""
        condition = WhereCondition(
            field="age",
            operator=ComparisonOperator.GT,
            value=18
        )
        
        # Test serialization
        json_data = condition.model_dump()
        assert json_data["field"] == "age"
        assert json_data["operator"] == "gt"  # enum value
        assert json_data["value"] == 18
        
        # Test deserialization
        restored = WhereCondition.model_validate(json_data)
        assert restored.field == condition.field
        assert restored.operator == condition.operator
        assert restored.value == condition.value