"""
SELECT clause models for query building
"""

from typing import Optional, Union, List, Dict, Any
from pydantic import Field, field_validator

from .base import BaseModel
from .enums import AggregateFunction


class SelectField(BaseModel):
    """
    Represents a simple field selection in SELECT clause.
    
    Examples:
        - SELECT user_id
        - SELECT users.name AS user_name
        - SELECT COUNT(*) AS total_count
    """
    
    field: str = Field(
        ...,
        description="Field name to select",
        examples=["user_id", "users.name", "*"]
    )
    
    alias: Optional[str] = Field(
        None,
        description="Optional alias for the selected field",
        examples=["user_name", "total_count"]
    )
    
    @field_validator('field')
    @classmethod
    def validate_field(cls, v: str) -> str:
        """Validate field name format."""
        if not v or not v.strip():
            raise ValueError("Field name cannot be empty")
        return v.strip()
    
    @field_validator('alias') 
    @classmethod
    def validate_alias(cls, v: Optional[str]) -> Optional[str]:
        """Validate alias format."""
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError("Alias cannot be empty string")
        return v


class SelectExpression(BaseModel):
    """
    Represents a complex expression in SELECT clause.
    
    Supports:
    - Aggregate functions: COUNT, SUM, AVG, MIN, MAX
    - Mathematical expressions: field + 1, field * 2
    - String functions: CONCAT, SUBSTRING
    - Case expressions: CASE WHEN ... THEN ... END
    """
    
    expression: str = Field(
        ...,
        description="SQL expression or function call",
        examples=[
            "COUNT(*)",
            "SUM(amount)",
            "AVG(price)",
            "CASE WHEN age > 18 THEN 'adult' ELSE 'minor' END",
            "CONCAT(first_name, ' ', last_name)"
        ]
    )
    
    alias: Optional[str] = Field(
        None,
        description="Alias for the expression result",
        examples=["total_count", "average_price", "full_name"]
    )
    
    @field_validator('expression')
    @classmethod
    def validate_expression(cls, v: str) -> str:
        """Validate expression format."""
        if not v or not v.strip():
            raise ValueError("Expression cannot be empty")
        return v.strip()


class AggregateField(BaseModel):
    """
    Represents an aggregate function call in SELECT clause.
    
    Provides type-safe aggregate function definitions with field validation.
    """
    
    function: AggregateFunction = Field(
        ...,
        description="Aggregate function type"
    )
    
    field: Optional[str] = Field(
        None,
        description="Field to aggregate (None for COUNT(*))",
        examples=["amount", "price", "user_id"]
    )
    
    distinct: bool = Field(
        False,
        description="Whether to use DISTINCT in aggregation"
    )
    
    alias: Optional[str] = Field(
        None,
        description="Alias for the aggregate result",
        examples=["total_amount", "unique_users"]
    )
    
    @field_validator('field')
    @classmethod
    def validate_field_for_function(cls, v: Optional[str]) -> Optional[str]:
        """Validate field requirements based on function type."""
        # Note: In Pydantic v2, we can't easily access other field values in field validators
        # This validation could be moved to a model validator if cross-field validation is needed
        
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError("Field name cannot be empty")
        
        return v


# Import window function models (imported here to avoid circular imports)
try:
    from .window_functions import WindowSelectField
    _WINDOW_SUPPORT = True
except ImportError:
    _WINDOW_SUPPORT = False

# Union type for all possible SELECT items
if _WINDOW_SUPPORT:
    SelectItem = Union[SelectField, SelectExpression, AggregateField, WindowSelectField]
else:
    SelectItem = Union[SelectField, SelectExpression, AggregateField]


class SelectClause(BaseModel):
    """
    Complete SELECT clause definition supporting multiple selection types.
    
    Can contain a mix of:
    - Simple fields: user_id, name
    - Expressions: COUNT(*), SUM(amount)  
    - Aliased selections: name AS user_name
    """
    
    fields: List[SelectItem] = Field(
        ...,
        min_length=1,
        description="List of fields, expressions, or aggregates to select",
        examples=[
            [{"field": "user_id"}, {"field": "name", "alias": "user_name"}],
            [{"function": "count", "alias": "total_rows"}],
            [{"expression": "COUNT(*)", "alias": "count"}]
        ]
    )
    
    distinct: bool = Field(
        False,
        description="Whether to use SELECT DISTINCT"
    )
    
    @field_validator('fields')
    @classmethod 
    def validate_fields_not_empty(cls, v: List[SelectItem]) -> List[SelectItem]:
        """Ensure at least one field is selected."""
        if not v:
            raise ValueError("At least one field must be selected")
        return v