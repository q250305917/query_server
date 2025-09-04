"""
GROUP BY clause models for query building
"""

from typing import List, Optional, Union, Any
from pydantic import Field, field_validator

from .base import BaseModel


class GroupByField(BaseModel):
    """
    Represents a field in GROUP BY clause.
    
    Examples:
        - GROUP BY user_id
        - GROUP BY users.category
        - GROUP BY DATE(created_at)
    """
    
    field: str = Field(
        ...,
        description="Field name or expression to group by",
        examples=["user_id", "users.category", "DATE(created_at)"]
    )
    
    @field_validator('field')
    @classmethod
    def validate_field(cls, v: str) -> str:
        """Validate field name format."""
        if not v or not v.strip():
            raise ValueError("Group by field cannot be empty")
        return v.strip()


class GroupByClause(BaseModel):
    """
    Complete GROUP BY clause definition.
    
    Supports grouping by multiple fields and expressions.
    """
    
    fields: List[GroupByField] = Field(
        ...,
        min_length=1,
        description="List of fields to group by",
        examples=[
            [{"field": "user_id"}],
            [{"field": "category"}, {"field": "DATE(created_at)"}]
        ]
    )
    
    @field_validator('fields')
    @classmethod 
    def validate_fields_not_empty(cls, v: List[GroupByField]) -> List[GroupByField]:
        """Ensure at least one field is specified for grouping."""
        if not v:
            raise ValueError("At least one field must be specified for GROUP BY")
        return v
    
    def get_referenced_fields(self) -> List[str]:
        """
        Get all field names referenced in this GROUP BY clause.
        
        Returns:
            List of field names
        """
        return [field.field for field in self.fields]