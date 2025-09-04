"""
Enhanced nested condition builder utilities.

Provides helper classes and functions for building complex nested WHERE conditions
with validation, optimization, and formatting capabilities.
"""

from typing import Any, Dict, List, Union, Optional
from ..models import WhereCondition, WhereGroup, WhereClause
from ..models.enums import ComparisonOperator, LogicalOperator


class ConditionBuilder:
    """Helper class for building nested WHERE conditions fluently."""
    
    def __init__(self):
        self._conditions: List[Union[WhereCondition, WhereGroup]] = []
        self._current_operator: Optional[LogicalOperator] = None
    
    def condition(self, field: str, operator: ComparisonOperator, value: Any = None) -> 'ConditionBuilder':
        """Add a simple condition."""
        cond = WhereCondition(field=field, operator=operator, value=value)
        self._conditions.append(cond)
        return self
    
    def eq(self, field: str, value: Any) -> 'ConditionBuilder':
        """Add equality condition."""
        return self.condition(field, ComparisonOperator.EQ, value)
    
    def neq(self, field: str, value: Any) -> 'ConditionBuilder':
        """Add not equal condition."""
        return self.condition(field, ComparisonOperator.NEQ, value)
    
    def gt(self, field: str, value: Any) -> 'ConditionBuilder':
        """Add greater than condition."""
        return self.condition(field, ComparisonOperator.GT, value)
    
    def gte(self, field: str, value: Any) -> 'ConditionBuilder':
        """Add greater than or equal condition."""
        return self.condition(field, ComparisonOperator.GTE, value)
    
    def lt(self, field: str, value: Any) -> 'ConditionBuilder':
        """Add less than condition."""
        return self.condition(field, ComparisonOperator.LT, value)
    
    def lte(self, field: str, value: Any) -> 'ConditionBuilder':
        """Add less than or equal condition."""
        return self.condition(field, ComparisonOperator.LTE, value)
    
    def in_(self, field: str, values: List[Any]) -> 'ConditionBuilder':
        """Add IN condition."""
        return self.condition(field, ComparisonOperator.IN, values)
    
    def not_in(self, field: str, values: List[Any]) -> 'ConditionBuilder':
        """Add NOT IN condition."""
        return self.condition(field, ComparisonOperator.NOT_IN, values)
    
    def like(self, field: str, pattern: str) -> 'ConditionBuilder':
        """Add LIKE condition."""
        return self.condition(field, ComparisonOperator.LIKE, pattern)
    
    def is_null(self, field: str) -> 'ConditionBuilder':
        """Add IS NULL condition."""
        return self.condition(field, ComparisonOperator.IS_NULL)
    
    def is_not_null(self, field: str) -> 'ConditionBuilder':
        """Add IS NOT NULL condition."""
        return self.condition(field, ComparisonOperator.IS_NOT_NULL)
    
    def between(self, field: str, min_val: Any, max_val: Any) -> 'ConditionBuilder':
        """Add BETWEEN condition."""
        return self.condition(field, ComparisonOperator.BETWEEN, [min_val, max_val])
    
    def group(self, builder_func) -> 'ConditionBuilder':
        """Add a nested group of conditions."""
        nested_builder = ConditionBuilder()
        builder_func(nested_builder)
        
        if not nested_builder._conditions:
            return self
        
        if len(nested_builder._conditions) == 1:
            # Single condition doesn't need grouping
            self._conditions.append(nested_builder._conditions[0])
        else:
            # Multiple conditions need grouping with the current operator
            operator = nested_builder._current_operator or LogicalOperator.AND
            group = WhereGroup(operator=operator, conditions=nested_builder._conditions)
            self._conditions.append(group)
        
        return self
    
    def and_(self) -> 'ConditionBuilder':
        """Set logical operator to AND for subsequent conditions."""
        self._current_operator = LogicalOperator.AND
        return self
    
    def or_(self) -> 'ConditionBuilder':
        """Set logical operator to OR for subsequent conditions."""
        self._current_operator = LogicalOperator.OR
        return self
    
    def build(self, comment: Optional[str] = None) -> Union[WhereCondition, WhereGroup]:
        """Build the final condition structure."""
        if not self._conditions:
            raise ValueError("No conditions added to builder")
        
        if len(self._conditions) == 1:
            return self._conditions[0]
        
        operator = self._current_operator or LogicalOperator.AND
        return WhereGroup(operator=operator, conditions=self._conditions, comment=comment)


class ConditionValidator:
    """Validates nested condition structures."""
    
    @staticmethod
    def validate_nesting_depth(condition: Union[WhereCondition, WhereGroup], max_depth: int = 10) -> bool:
        """Validate that nesting depth doesn't exceed maximum."""
        def _get_depth(item: Union[WhereCondition, WhereGroup]) -> int:
            if isinstance(item, WhereCondition):
                return 1
            return 1 + max(_get_depth(sub_item) for sub_item in item.conditions)
        
        depth = _get_depth(condition)
        if depth > max_depth:
            raise ValueError(f"Nesting depth {depth} exceeds maximum {max_depth}")
        return True
    
    @staticmethod
    def validate_condition_count(condition: Union[WhereCondition, WhereGroup], max_count: int = 100) -> bool:
        """Validate that total condition count doesn't exceed maximum."""
        def _count_conditions(item: Union[WhereCondition, WhereGroup]) -> int:
            if isinstance(item, WhereCondition):
                return 1
            return sum(_count_conditions(sub_item) for sub_item in item.conditions)
        
        count = _count_conditions(condition)
        if count > max_count:
            raise ValueError(f"Condition count {count} exceeds maximum {max_count}")
        return True
    
    @staticmethod
    def validate_logical_structure(condition: Union[WhereCondition, WhereGroup]) -> bool:
        """Validate logical structure of conditions."""
        if isinstance(condition, WhereCondition):
            return True
        
        if condition.operator == LogicalOperator.NOT and len(condition.conditions) != 1:
            raise ValueError("NOT operator requires exactly one condition")
        elif condition.operator in (LogicalOperator.AND, LogicalOperator.OR) and len(condition.conditions) < 2:
            raise ValueError(f"{condition.operator} operator requires at least two conditions")
        
        # Recursively validate nested structures
        for sub_condition in condition.conditions:
            ConditionValidator.validate_logical_structure(sub_condition)
        
        return True


def build_conditions() -> ConditionBuilder:
    """Create a new condition builder instance."""
    return ConditionBuilder()


def and_group(*conditions: Union[WhereCondition, WhereGroup], comment: Optional[str] = None) -> WhereGroup:
    """Create an AND group from multiple conditions."""
    if not conditions:
        raise ValueError("At least one condition required")
    return WhereGroup(operator=LogicalOperator.AND, conditions=list(conditions), comment=comment)


def or_group(*conditions: Union[WhereCondition, WhereGroup], comment: Optional[str] = None) -> WhereGroup:
    """Create an OR group from multiple conditions."""
    if not conditions:
        raise ValueError("At least one condition required")
    return WhereGroup(operator=LogicalOperator.OR, conditions=list(conditions), comment=comment)


def not_group(condition: Union[WhereCondition, WhereGroup], comment: Optional[str] = None) -> WhereGroup:
    """Create a NOT group for a single condition."""
    return WhereGroup(operator=LogicalOperator.NOT, conditions=[condition], comment=comment)