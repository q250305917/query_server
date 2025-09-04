"""
JOIN clause models for query building

Epic 3 Story 3.1: 复杂JOIN查询支持
"""

from typing import List, Optional, Union, Dict, Any
from pydantic import Field, field_validator, model_validator

from .base import BaseModel
from .enums import JoinType, ComparisonOperator
from .from_clause import FromSource
from .conditions import WhereCondition


class JoinCondition(BaseModel):
    """
    Represents a join condition (ON clause).
    
    Supports both simple equality joins and complex expression joins.
    
    Examples:
        - users.id = orders.user_id
        - u.department_id = d.id AND d.active = true
        - COALESCE(u.region, 'default') = r.name
    """
    
    left_field: str = Field(
        ...,
        description="Field or expression from the left table",
        examples=["users.id", "u.id", "id", "COALESCE(u.region, 'default')"]
    )
    
    right_field: str = Field(
        ...,
        description="Field or expression from the right table",
        examples=["orders.user_id", "o.user_id", "user_id", "UPPER(r.name)"]
    )
    
    operator: ComparisonOperator = Field(
        ComparisonOperator.EQ,
        description="Comparison operator for the join condition"
    )
    
    @field_validator('left_field', 'right_field')
    @classmethod
    def validate_field_name(cls, v: str) -> str:
        """Validate field name format."""
        if not v or not v.strip():
            raise ValueError("Field name cannot be empty")
        return v.strip()


class JoinClause(BaseModel):
    """
    Represents a JOIN operation.
    
    Supports standard SQL joins and ClickHouse-specific GLOBAL joins.
    
    Examples:
        - INNER JOIN orders ON users.id = orders.user_id
        - LEFT JOIN profiles p ON users.id = p.user_id AND p.active = true
        - CROSS JOIN categories
        - GLOBAL INNER JOIN distributed_orders ON users.id = distributed_orders.user_id
    """
    
    join_type: JoinType = Field(
        ...,
        description="Type of join operation"
    )
    
    source: FromSource = Field(
        ...,
        description="Table, subquery, or CTE to join"
    )
    
    conditions: Optional[List[JoinCondition]] = Field(
        None,
        description="Join conditions (ON clause). Not required for CROSS JOIN",
        examples=[
            [{"left_field": "users.id", "right_field": "orders.user_id"}],
            [
                {"left_field": "u.id", "right_field": "p.user_id", "operator": "eq"},
                {"left_field": "p.region", "right_field": "u.region", "operator": "eq"}
            ]
        ]
    )
    
    additional_conditions: Optional[List[WhereCondition]] = Field(
        None,
        description="Additional WHERE-style conditions in the ON clause",
        examples=[
            [{"field": "profiles.active", "operator": "eq", "value": True}]
        ]
    )
    
    is_global: bool = Field(
        False,
        description="ClickHouse GLOBAL JOIN flag for distributed tables"
    )
    
    join_hints: Optional[Dict[str, Any]] = Field(
        None,
        description="Database-specific join hints or optimizations",
        examples=[
            {"broadcast": True},
            {"merge": True},
            {"hash": True}
        ]
    )
    
    @model_validator(mode='after')
    def validate_join_consistency(self) -> 'JoinClause':
        """Validate join clause consistency."""
        # CROSS JOIN should not have conditions
        if self.join_type == JoinType.CROSS:
            if self.conditions:
                raise ValueError("CROSS JOIN should not have ON conditions")
            if self.additional_conditions:
                raise ValueError("CROSS JOIN should not have additional conditions")
        
        # Other join types should have conditions
        elif not self.conditions and not self.additional_conditions:
            if self.join_type != JoinType.CROSS:
                raise ValueError(f"{self.join_type.value} JOIN requires at least one condition")
        
        return self
    
    def get_target_alias(self) -> str:
        """
        Get the alias or table name that this join introduces.
        
        Returns:
            The name that can be used to reference this joined table
        """
        from .from_clause import TableReference, SubqueryReference, CteReference
        
        if isinstance(self.source, TableReference):
            return self.source.alias or self.source.table.split('.')[-1]
        elif isinstance(self.source, SubqueryReference):
            return self.source.alias
        elif isinstance(self.source, CteReference):
            return self.source.name
        else:
            raise ValueError(f"Unknown source type: {type(self.source)}")


class JoinsClause(BaseModel):
    """
    Collection of JOIN operations for a query.
    
    Represents the complete set of joins that will be applied to the main FROM table.
    """
    
    joins: List[JoinClause] = Field(
        default_factory=list,
        description="List of JOIN operations in execution order"
    )
    
    def get_joined_tables(self) -> List[str]:
        """
        Get list of all table aliases/names introduced by joins.
        
        Returns:
            List of table identifiers that can be referenced in SELECT, WHERE, etc.
        """
        return [join.get_target_alias() for join in self.joins]
    
    def has_joins(self) -> bool:
        """
        Check if any joins are defined.
        
        Returns:
            True if there are any JOIN clauses
        """
        return len(self.joins) > 0
    
    def add_join(self, join: JoinClause) -> None:
        """
        Add a new JOIN clause.
        
        Args:
            join: JOIN clause to add
        """
        self.joins.append(join)