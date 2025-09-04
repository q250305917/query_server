"""
WHERE clause condition models for query building
Enhanced with nested conditions support and validation
"""

from typing import Any, List, Optional, Union
from pydantic import Field, field_validator, model_validator

from .base import BaseModel  
from .enums import ComparisonOperator, LogicalOperator


class WhereCondition(BaseModel):
    """
    Represents a single WHERE condition.
    
    Examples:
        - age > 18
        - name = 'John'
        - status IN ('active', 'pending')
        - created_at IS NOT NULL
    """
    
    field: str = Field(
        ...,
        description="Field name to filter on",
        examples=["age", "users.name", "created_at"]
    )
    
    operator: ComparisonOperator = Field(
        ...,
        description="Comparison operator"
    )
    
    value: Optional[Any] = Field(
        None,
        description="Value to compare against (None for IS NULL/IS NOT NULL)",
        examples=[18, "John", ["active", "pending"], None]
    )
    
    @field_validator('field')
    @classmethod
    def validate_field(cls, v: str) -> str:
        """Validate field name."""
        if not v or not v.strip():
            raise ValueError("Field name cannot be empty")
        return v.strip()
    
    @model_validator(mode='after')
    def validate_operator_value_combination(self):
        """Validate that operator and value are compatible."""
        null_ops = {ComparisonOperator.IS_NULL, ComparisonOperator.IS_NOT_NULL}
        list_ops = {ComparisonOperator.IN, ComparisonOperator.NOT_IN}
        range_ops = {ComparisonOperator.BETWEEN, ComparisonOperator.NOT_BETWEEN}
        
        if self.operator in null_ops and self.value is not None:
            raise ValueError(f"{self.operator} operator should not have a value")
        elif self.operator not in null_ops and self.value is None:
            raise ValueError(f"{self.operator} operator requires a value")
        elif self.operator in list_ops and not isinstance(self.value, (list, tuple)):
            raise ValueError(f"{self.operator} operator requires a list or tuple value")
        elif self.operator in range_ops and (not isinstance(self.value, (list, tuple)) or len(self.value) != 2):
            raise ValueError(f"{self.operator} operator requires a 2-element list or tuple")
        
        return self


class WhereGroup(BaseModel):
    """
    Represents a group of WHERE conditions combined with logical operators.
    
    Supports arbitrary nesting depth with enhanced validation.
    
    Examples:
        - (age > 18 AND status = 'active')
        - (name LIKE 'John%' OR email LIKE '%@gmail.com')
        - NOT (deleted = true)
        - ((age > 18 AND status = 'active') OR (vip = true AND premium = true))
    """
    
    operator: LogicalOperator = Field(
        ...,
        description="Logical operator combining the conditions"
    )
    
    conditions: List[Union["WhereCondition", "WhereGroup"]] = Field(
        ...,
        min_length=1,
        description="List of conditions or nested groups"
    )
    
    comment: Optional[str] = Field(
        None,
        description="Optional comment describing this condition group",
        examples=["User permissions check", "Date range filter"]
    )
    
    @model_validator(mode='after')
    def validate_logical_operator_conditions(self):
        """Validate logical operator and conditions combination."""
        if self.operator == LogicalOperator.NOT and len(self.conditions) != 1:
            raise ValueError("NOT operator requires exactly one condition")
        elif self.operator in (LogicalOperator.AND, LogicalOperator.OR) and len(self.conditions) < 2:
            raise ValueError(f"{self.operator} operator requires at least two conditions")
        
        return self
    
    def get_nesting_depth(self) -> int:
        """Get the maximum nesting depth of this group."""
        max_depth = 1
        for condition in self.conditions:
            if isinstance(condition, WhereGroup):
                depth = 1 + condition.get_nesting_depth()
                max_depth = max(max_depth, depth)
        return max_depth
    
    def count_conditions(self) -> int:
        """Count total number of leaf conditions in this group."""
        count = 0
        for condition in self.conditions:
            if isinstance(condition, WhereCondition):
                count += 1
            else:
                count += condition.count_conditions()
        return count


# Update the forward reference after class definition
WhereGroup.model_rebuild()


class WhereClause(BaseModel):
    """
    Complete WHERE clause definition with enhanced nesting support.
    
    Can contain:
    - Simple conditions: age > 18
    - Grouped conditions: (age > 18 AND status = 'active') 
    - Nested groups: ((age > 18) OR (vip = true)) AND (active = true)
    - Deeply nested structures: (((a = 1 OR b = 2) AND c = 3) OR (d = 4 AND e = 5))
    """
    
    condition: Union[WhereCondition, WhereGroup] = Field(
        ...,
        description="Root condition or group of conditions"
    )
    
    def flatten_conditions(self) -> List[WhereCondition]:
        """
        Extract all leaf conditions from nested structure.
        
        Returns:
            List of all WhereCondition objects in this clause
        """
        def _extract_conditions(item: Union[WhereCondition, WhereGroup]) -> List[WhereCondition]:
            if isinstance(item, WhereCondition):
                return [item]
            else:
                conditions = []
                for sub_item in item.conditions:
                    conditions.extend(_extract_conditions(sub_item))
                return conditions
        
        return _extract_conditions(self.condition)
    
    def get_referenced_fields(self) -> List[str]:
        """
        Get all field names referenced in this WHERE clause.
        
        Returns:
            List of unique field names
        """
        fields = []
        for condition in self.flatten_conditions():
            if condition.field not in fields:
                fields.append(condition.field)
        return fields
    
    def get_nesting_depth(self) -> int:
        """
        Get the maximum nesting depth of this WHERE clause.
        
        Returns:
            Maximum nesting depth (1 for simple conditions)
        """
        if isinstance(self.condition, WhereCondition):
            return 1
        return self.condition.get_nesting_depth()
    
    def count_conditions(self) -> int:
        """
        Count total number of leaf conditions in this WHERE clause.
        
        Returns:
            Total number of WhereCondition objects
        """
        if isinstance(self.condition, WhereCondition):
            return 1
        return self.condition.count_conditions()
    
    def validate_structure(self) -> bool:
        """
        Validate the structure of nested conditions.
        
        Returns:
            True if structure is valid
            
        Raises:
            ValueError: If structure validation fails
        """
        max_depth = self.get_nesting_depth()
        max_conditions = self.count_conditions()
        
        if max_depth > 10:
            raise ValueError(f"Nesting depth {max_depth} exceeds maximum allowed depth of 10")
        
        if max_conditions > 100:
            raise ValueError(f"Condition count {max_conditions} exceeds maximum allowed count of 100")
        
        return True