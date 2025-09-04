"""
HAVING clause builder implementation.

Handles building SQL HAVING clauses from HavingClause models with proper 
parameterization and condition logic.
"""

from typing import Dict, Any, Tuple, List, Union
from ..models.having import HavingClause, HavingCondition, HavingGroup
from ..models.enums import ComparisonOperator, LogicalOperator


class HavingBuilder:
    """
    Builder for SQL HAVING clauses.
    
    Converts HavingClause model objects into parameterized SQL HAVING statements
    with proper parameter binding for security.
    """
    
    def __init__(self, quote_identifiers: bool = True):
        """
        Initialize HAVING builder.
        
        Args:
            quote_identifiers: Whether to quote SQL identifiers
        """
        self.quote_identifiers = quote_identifiers
        self._parameter_counter = 0
    
    def build(self, having_clause: HavingClause) -> Tuple[str, Dict[str, Any]]:
        """
        Build SQL HAVING clause from HavingClause model.
        
        Args:
            having_clause: HavingClause model object
            
        Returns:
            Tuple of (SQL HAVING clause, parameters dict)
        """
        self._parameter_counter = 0
        parameters = {}
        
        if not having_clause.conditions:
            return "", {}
        
        # Build conditions
        condition_sql, condition_params = self._build_conditions(
            having_clause.conditions, having_clause.operator
        )
        parameters.update(condition_params)
        
        return f"HAVING {condition_sql}", parameters
    
    def _build_conditions(
        self, 
        conditions: List[Union[HavingCondition, HavingGroup]], 
        operator: LogicalOperator
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Build SQL for a list of conditions.
        
        Args:
            conditions: List of conditions or groups
            operator: Logical operator connecting conditions
            
        Returns:
            Tuple of (SQL string, parameters dict)
        """
        parameters = {}
        condition_parts = []
        
        for condition in conditions:
            if isinstance(condition, HavingCondition):
                sql, params = self._build_condition(condition)
                condition_parts.append(sql)
                parameters.update(params)
            elif isinstance(condition, HavingGroup):
                sql, params = self._build_group(condition)
                condition_parts.append(f"({sql})")
                parameters.update(params)
        
        operator_sql = " AND " if operator == LogicalOperator.AND else " OR "
        combined_sql = operator_sql.join(condition_parts)
        
        return combined_sql, parameters
    
    def _build_condition(self, condition: HavingCondition) -> Tuple[str, Dict[str, Any]]:
        """
        Build SQL for a single HAVING condition.
        
        Args:
            condition: HavingCondition model
            
        Returns:
            Tuple of (SQL string, parameters dict)
        """
        parameters = {}
        field = condition.field
        
        # Don't quote aggregate expressions
        if self.quote_identifiers and not self._is_aggregate_expression(field):
            field = self._quote_identifier(field)
        
        if condition.operator in (ComparisonOperator.IS_NULL, ComparisonOperator.IS_NOT_NULL):
            # NULL operators
            operator_sql = "IS NULL" if condition.operator == ComparisonOperator.IS_NULL else "IS NOT NULL"
            return f"{field} {operator_sql}", parameters
        
        elif condition.operator in (ComparisonOperator.IN, ComparisonOperator.NOT_IN):
            # IN operators
            if not isinstance(condition.value, list):
                raise ValueError("IN/NOT_IN operators require list values")
            
            param_names = []
            for i, val in enumerate(condition.value):
                param_name = self._generate_parameter_name("having_in")
                param_names.append(f":{param_name}")
                parameters[param_name] = val
            
            values_sql = "(" + ", ".join(param_names) + ")"
            operator_sql = "IN" if condition.operator == ComparisonOperator.IN else "NOT IN"
            return f"{field} {operator_sql} {values_sql}", parameters
        
        elif condition.operator in (ComparisonOperator.BETWEEN, ComparisonOperator.NOT_BETWEEN):
            # BETWEEN operators
            if not isinstance(condition.value, list) or len(condition.value) != 2:
                raise ValueError("BETWEEN operators require exactly 2 values")
            
            param1 = self._generate_parameter_name("having_between_start")
            param2 = self._generate_parameter_name("having_between_end")
            parameters[param1] = condition.value[0]
            parameters[param2] = condition.value[1]
            
            operator_sql = "BETWEEN" if condition.operator == ComparisonOperator.BETWEEN else "NOT BETWEEN"
            return f"{field} {operator_sql} :{param1} AND :{param2}", parameters
        
        elif condition.operator in (ComparisonOperator.LIKE, ComparisonOperator.NOT_LIKE, 
                                   ComparisonOperator.ILIKE, ComparisonOperator.NOT_ILIKE):
            # LIKE operators
            param_name = self._generate_parameter_name("having_like")
            parameters[param_name] = condition.value
            
            operator_map = {
                ComparisonOperator.LIKE: "LIKE",
                ComparisonOperator.NOT_LIKE: "NOT LIKE",
                ComparisonOperator.ILIKE: "ILIKE",
                ComparisonOperator.NOT_ILIKE: "NOT ILIKE"
            }
            operator_sql = operator_map[condition.operator]
            return f"{field} {operator_sql} :{param_name}", parameters
        
        else:
            # Standard comparison operators
            param_name = self._generate_parameter_name("having_val")
            parameters[param_name] = condition.value
            
            operator_map = {
                ComparisonOperator.EQ: "=",
                ComparisonOperator.NEQ: "!=", 
                ComparisonOperator.GT: ">",
                ComparisonOperator.GTE: ">=",
                ComparisonOperator.LT: "<",
                ComparisonOperator.LTE: "<="
            }
            operator_sql = operator_map[condition.operator]
            return f"{field} {operator_sql} :{param_name}", parameters
    
    def _build_group(self, group: HavingGroup) -> Tuple[str, Dict[str, Any]]:
        """
        Build SQL for a HAVING condition group.
        
        Args:
            group: HavingGroup model
            
        Returns:
            Tuple of (SQL string, parameters dict)
        """
        return self._build_conditions(group.conditions, group.operator)
    
    def _is_aggregate_expression(self, field: str) -> bool:
        """
        Check if field is an aggregate expression.
        
        Args:
            field: Field name to check
            
        Returns:
            True if field appears to be an aggregate expression
        """
        field_upper = field.upper()
        aggregate_functions = ["COUNT", "SUM", "AVG", "MIN", "MAX", "GROUP_CONCAT", "STRING_AGG"]
        return any(func in field_upper for func in aggregate_functions) or "(" in field
    
    def _quote_identifier(self, identifier: str) -> str:
        """
        Quote SQL identifier with backticks.
        
        Args:
            identifier: Identifier to quote
            
        Returns:
            Quoted identifier
        """
        # Handle qualified identifiers (table.field)
        if "." in identifier:
            parts = identifier.split(".")
            quoted_parts = [f"`{part}`" for part in parts]
            return ".".join(quoted_parts)
        
        return f"`{identifier}`"
    
    def _generate_parameter_name(self, prefix: str = "param") -> str:
        """
        Generate a unique parameter name.
        
        Args:
            prefix: Parameter name prefix
            
        Returns:
            Unique parameter name
        """
        self._parameter_counter += 1
        return f"{prefix}_{self._parameter_counter}"