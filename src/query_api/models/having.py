"""
HAVING clause models for query building
"""

from typing import List, Optional, Union, Any
from pydantic import Field, field_validator, model_validator

from .base import BaseModel
from .enums import ComparisonOperator, LogicalOperator


class HavingCondition(BaseModel):
    """
    Single condition in HAVING clause.
    
    HAVING conditions typically involve aggregate functions:
    - HAVING COUNT(*) > 10
    - HAVING SUM(amount) BETWEEN 1000 AND 5000
    - HAVING AVG(price) IS NOT NULL
    """
    
    field: str = Field(
        ...,
        description="Field name or aggregate expression for condition",
        examples=["COUNT(*)", "SUM(amount)", "AVG(price)", "MAX(date)"]
    )
    
    operator: ComparisonOperator = Field(
        ...,
        description="Comparison operator for the condition"
    )
    
    value: Optional[Union[str, int, float, bool, List[Any]]] = Field(
        None,
        description="Value to compare against (None for NULL checks)"
    )
    
    @field_validator('field')
    @classmethod
    def validate_field(cls, v: str) -> str:
        """Validate field name format."""
        if not v or not v.strip():
            raise ValueError("HAVING condition field cannot be empty")
        return v.strip()
    
    @model_validator(mode='after')
    def validate_condition_consistency(self) -> 'HavingCondition':
        """Validate that operator and value are consistent."""
        null_operators = {ComparisonOperator.IS_NULL, ComparisonOperator.IS_NOT_NULL}
        list_operators = {ComparisonOperator.IN, ComparisonOperator.NOT_IN}
        range_operators = {ComparisonOperator.BETWEEN, ComparisonOperator.NOT_BETWEEN}
        
        if self.operator in null_operators:
            if self.value is not None:
                raise ValueError(f"NULL operators should not have a value")
        elif self.operator in list_operators:
            if not isinstance(self.value, list) or len(self.value) == 0:
                raise ValueError(f"IN/NOT_IN operators require non-empty list value")
        elif self.operator in range_operators:
            if not isinstance(self.value, list) or len(self.value) != 2:
                raise ValueError(f"BETWEEN operators require list with exactly 2 values")
        else:
            if self.value is None:
                raise ValueError(f"Operator {self.operator} requires a value")
        
        return self


class HavingGroup(BaseModel):
    """
    Group of HAVING conditions connected by logical operators.
    
    Supports nested condition groups for complex logic:
    - (COUNT(*) > 10 AND SUM(amount) > 1000)
    - (AVG(price) > 100 OR MAX(quantity) < 50)
    """
    
    conditions: List[Union['HavingCondition', 'HavingGroup']] = Field(
        ...,
        min_length=1,
        description="List of conditions or nested groups"
    )
    
    operator: LogicalOperator = Field(
        LogicalOperator.AND,
        description="Logical operator connecting conditions in this group"
    )
    
    @field_validator('conditions')
    @classmethod
    def validate_conditions_not_empty(cls, v) -> List:
        """Ensure at least one condition is present."""
        if not v:
            raise ValueError("HAVING group must contain at least one condition")
        return v


class HavingClause(BaseModel):
    """
    Complete HAVING clause definition.
    
    Supports complex logical combinations of aggregate conditions.
    Used for filtering grouped results after GROUP BY.
    """
    
    conditions: List[Union[HavingCondition, HavingGroup]] = Field(
        ...,
        min_length=1,
        description="Root-level conditions for HAVING clause"
    )
    
    operator: LogicalOperator = Field(
        LogicalOperator.AND,
        description="Logical operator connecting root conditions"
    )
    
    @field_validator('conditions')
    @classmethod 
    def validate_conditions_not_empty(cls, v) -> List:
        """Ensure at least one condition is specified."""
        if not v:
            raise ValueError("HAVING clause must contain at least one condition")
        return v
    
    def get_referenced_fields(self) -> List[str]:
        """
        Get all field names referenced in HAVING conditions.
        
        Returns:
            List of field names (including aggregate expressions)
        """
        fields = []
        
        def extract_fields(items):
            for item in items:
                if isinstance(item, HavingCondition):
                    fields.append(item.field)
                elif isinstance(item, HavingGroup):
                    extract_fields(item.conditions)
        
        extract_fields(self.conditions)
        return fields
    
    def flatten_conditions(self) -> List[HavingCondition]:
        """
        Get all individual conditions in a flat list.
        
        Returns:
            List of all HavingCondition objects
        """
        conditions = []
        
        def flatten(items):
            for item in items:
                if isinstance(item, HavingCondition):
                    conditions.append(item)
                elif isinstance(item, HavingGroup):
                    flatten(item.conditions)
        
        flatten(self.conditions)
        return conditions


# Forward references for self-referencing models
HavingGroup.model_rebuild()