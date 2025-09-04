"""
ORDER BY clause models for query building
"""

from typing import List, Optional
from pydantic import Field, field_validator

from .base import BaseModel
from .enums import SortDirection


class OrderByField(BaseModel):
    """
    Represents a single field in ORDER BY clause.
    
    Examples:
        - ORDER BY name ASC
        - ORDER BY users.created_at DESC
        - ORDER BY CASE WHEN vip THEN 0 ELSE 1 END, name ASC
    """
    
    field: str = Field(
        ...,
        description="Field name or expression to sort by",
        examples=["name", "users.created_at", "COUNT(*)", "price * quantity"]
    )
    
    direction: SortDirection = Field(
        SortDirection.ASC,
        description="Sort direction (ascending or descending)"
    )
    
    nulls_first: Optional[bool] = Field(
        None,
        description="Whether NULL values should appear first (database-dependent feature)"
    )
    
    @field_validator('field')
    @classmethod
    def validate_field(cls, v: str) -> str:
        """Validate field name or expression."""
        if not v or not v.strip():
            raise ValueError("Order field cannot be empty")
        return v.strip()


class OrderByClause(BaseModel):
    """
    Complete ORDER BY clause definition.
    
    Examples:
        - ORDER BY name ASC
        - ORDER BY priority DESC, created_at ASC  
        - ORDER BY CASE WHEN vip THEN 0 ELSE 1 END, name
    """
    
    fields: List[OrderByField] = Field(
        ...,
        min_length=1,
        description="List of fields to order by, in priority order",
        examples=[
            [{"field": "name", "direction": "asc"}],
            [
                {"field": "priority", "direction": "desc"},
                {"field": "created_at", "direction": "asc"}
            ]
        ]
    )
    
    @field_validator('fields')
    @classmethod
    def validate_fields_not_empty(cls, v: List[OrderByField]) -> List[OrderByField]:
        """Ensure at least one field for ordering."""
        if not v:
            raise ValueError("ORDER BY requires at least one field")
        return v
    
    def get_referenced_fields(self) -> List[str]:
        """
        Get all field names referenced in ORDER BY.
        
        Note: This is a simple implementation that returns the field strings.
        A more sophisticated version would parse expressions to extract actual field names.
        
        Returns:
            List of field names/expressions
        """
        return [field.field for field in self.fields]
    
    def add_field(self, field: str, direction: SortDirection = SortDirection.ASC) -> None:
        """
        Add a field to the ORDER BY clause.
        
        Args:
            field: Field name or expression
            direction: Sort direction
        """
        self.fields.append(OrderByField(field=field, direction=direction))