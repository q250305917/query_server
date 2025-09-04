"""
Enhanced WHERE clause builder implementation.

Handles building SQL WHERE clauses from WhereClause models with support
for nested conditions, logical operators, parameterized queries, and
intelligent bracket optimization.
"""

from typing import Dict, Any, Union, List, Set
from ..models import WhereClause, WhereCondition, WhereGroup
from ..models.enums import ComparisonOperator, LogicalOperator


class WhereBuilder:
    """
    Enhanced builder for SQL WHERE clauses with nested condition support.
    
    Converts WhereClause model objects into parameterized SQL WHERE statements
    with proper parameter binding, intelligent bracket optimization, and
    support for arbitrary nesting depth.
    """
    
    def __init__(self, quote_identifiers: bool = True, optimize_brackets: bool = True):
        """
        Initialize WHERE builder.
        
        Args:
            quote_identifiers: Whether to quote SQL identifiers
            optimize_brackets: Whether to optimize redundant brackets
        """
        self.quote_identifiers = quote_identifiers
        self.optimize_brackets = optimize_brackets
        self.parameters: Dict[str, Any] = {}
        self._parameter_counter = 0
    
    def build(self, where_clause: WhereClause) -> tuple[str, Dict[str, Any]]:
        """
        Build SQL WHERE clause from WhereClause model.
        
        Args:
            where_clause: WhereClause model object
            
        Returns:
            Tuple of (SQL WHERE clause string, parameters dict)
        """
        self.parameters = {}
        self._parameter_counter = 0
        
        # Validate structure before building
        where_clause.validate_structure()
        
        condition_sql = self._build_condition(where_clause.condition)
        
        # Apply optimizations if enabled
        if self.optimize_brackets:
            condition_sql = self._optimize_brackets(condition_sql)
        
        return f"WHERE {condition_sql}", self.parameters
    
    def _build_condition(self, condition: Union[WhereCondition, WhereGroup], parent_operator: LogicalOperator = None) -> str:
        """
        Build SQL for a condition (single condition or group).
        
        Args:
            condition: WhereCondition or WhereGroup
            parent_operator: Parent logical operator for optimization
            
        Returns:
            SQL string for the condition
        """
        if isinstance(condition, WhereCondition):
            return self._build_where_condition(condition)
        elif isinstance(condition, WhereGroup):
            return self._build_where_group(condition, parent_operator)
        else:
            raise ValueError(f"Unsupported condition type: {type(condition)}")
    
    def _build_where_condition(self, condition: WhereCondition) -> str:
        """
        Build SQL for a single WHERE condition.
        
        Args:
            condition: WhereCondition model
            
        Returns:
            SQL string for the condition
        """
        field_name = condition.field
        if self.quote_identifiers:
            field_name = self._quote_identifier(field_name)
        
        operator = condition.operator
        value = condition.value
        
        return self._build_operator_expression(field_name, operator, value)
    
    def _build_where_group(self, group: WhereGroup, parent_operator: LogicalOperator = None) -> str:
        """
        Build SQL for a group of WHERE conditions with intelligent bracketing.
        
        Args:
            group: WhereGroup model
            parent_operator: Parent logical operator for bracket optimization
            
        Returns:
            SQL string for the condition group
        """
        logical_op = group.operator
        conditions = group.conditions
        
        if logical_op == LogicalOperator.NOT:
            # NOT operator with single condition
            if len(conditions) != 1:
                raise ValueError("NOT operator requires exactly one condition")
            condition_sql = self._build_condition(conditions[0], logical_op)
            return f"NOT ({condition_sql})"
        
        elif logical_op in (LogicalOperator.AND, LogicalOperator.OR):
            # AND/OR operators with multiple conditions
            condition_sqls = []
            for condition in conditions:
                condition_sql = self._build_condition(condition, logical_op)
                condition_sqls.append(condition_sql)
            
            join_operator = " AND " if logical_op == LogicalOperator.AND else " OR "
            combined = join_operator.join(condition_sqls)
            
            # Optimize brackets: avoid redundant parentheses for same operator
            needs_brackets = (
                parent_operator is not None and 
                parent_operator != logical_op and
                parent_operator != LogicalOperator.NOT
            )
            
            if needs_brackets or not self.optimize_brackets:
                return f"({combined})"
            else:
                return combined
        
        else:
            raise ValueError(f"Unsupported logical operator: {logical_op}")
    
    def _build_operator_expression(self, field_name: str, operator: ComparisonOperator, value: Any) -> str:
        """
        Build SQL expression for a comparison operator.
        
        Args:
            field_name: Quoted field name
            operator: Comparison operator
            value: Value to compare against
            
        Returns:
            SQL expression string
        """
        if operator == ComparisonOperator.EQ:
            param_name = self._add_parameter(value)
            return f"{field_name} = :{param_name}"
        
        elif operator == ComparisonOperator.NEQ:
            param_name = self._add_parameter(value)
            return f"{field_name} != :{param_name}"
        
        elif operator == ComparisonOperator.GT:
            param_name = self._add_parameter(value)
            return f"{field_name} > :{param_name}"
        
        elif operator == ComparisonOperator.GTE:
            param_name = self._add_parameter(value)
            return f"{field_name} >= :{param_name}"
        
        elif operator == ComparisonOperator.LT:
            param_name = self._add_parameter(value)
            return f"{field_name} < :{param_name}"
        
        elif operator == ComparisonOperator.LTE:
            param_name = self._add_parameter(value)
            return f"{field_name} <= :{param_name}"
        
        elif operator == ComparisonOperator.IN:
            if not isinstance(value, (list, tuple)):
                raise ValueError("IN operator requires a list or tuple value")
            if not value:
                raise ValueError("IN operator requires non-empty list")
            
            param_names = []
            for item in value:
                param_name = self._add_parameter(item)
                param_names.append(f":{param_name}")
            
            params_sql = ", ".join(param_names)
            return f"{field_name} IN ({params_sql})"
        
        elif operator == ComparisonOperator.NOT_IN:
            if not isinstance(value, (list, tuple)):
                raise ValueError("NOT IN operator requires a list or tuple value")
            if not value:
                raise ValueError("NOT IN operator requires non-empty list")
            
            param_names = []
            for item in value:
                param_name = self._add_parameter(item)
                param_names.append(f":{param_name}")
            
            params_sql = ", ".join(param_names)
            return f"{field_name} NOT IN ({params_sql})"
        
        elif operator == ComparisonOperator.LIKE:
            param_name = self._add_parameter(value)
            return f"{field_name} LIKE :{param_name}"
        
        elif operator == ComparisonOperator.NOT_LIKE:
            param_name = self._add_parameter(value)
            return f"{field_name} NOT LIKE :{param_name}"
        
        elif operator == ComparisonOperator.ILIKE:
            param_name = self._add_parameter(value)
            return f"{field_name} ILIKE :{param_name}"
        
        elif operator == ComparisonOperator.NOT_ILIKE:
            param_name = self._add_parameter(value)
            return f"{field_name} NOT ILIKE :{param_name}"
        
        elif operator == ComparisonOperator.IS_NULL:
            return f"{field_name} IS NULL"
        
        elif operator == ComparisonOperator.IS_NOT_NULL:
            return f"{field_name} IS NOT NULL"
        
        elif operator == ComparisonOperator.BETWEEN:
            if not isinstance(value, (list, tuple)) or len(value) != 2:
                raise ValueError("BETWEEN operator requires a 2-element list or tuple")
            
            param1 = self._add_parameter(value[0])
            param2 = self._add_parameter(value[1])
            return f"{field_name} BETWEEN :{param1} AND :{param2}"
        
        elif operator == ComparisonOperator.NOT_BETWEEN:
            if not isinstance(value, (list, tuple)) or len(value) != 2:
                raise ValueError("NOT BETWEEN operator requires a 2-element list or tuple")
            
            param1 = self._add_parameter(value[0])
            param2 = self._add_parameter(value[1])
            return f"{field_name} NOT BETWEEN :{param1} AND :{param2}"
        
        elif operator == ComparisonOperator.EXISTS:
            if not isinstance(value, str):
                raise ValueError("EXISTS operator requires a string subquery")
            return f"EXISTS ({value})"
        
        elif operator == ComparisonOperator.NOT_EXISTS:
            if not isinstance(value, str):
                raise ValueError("NOT EXISTS operator requires a string subquery")
            return f"NOT EXISTS ({value})"
        
        else:
            raise ValueError(f"Unsupported comparison operator: {operator}")
    
    def _add_parameter(self, value: Any) -> str:
        """
        Add a parameter value and return its name.
        
        Args:
            value: Parameter value
            
        Returns:
            Parameter name
        """
        self._parameter_counter += 1
        param_name = f"param_{self._parameter_counter}"
        self.parameters[param_name] = value
        return param_name
    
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
    
    def _optimize_brackets(self, sql: str) -> str:
        """
        Optimize redundant brackets in generated SQL.
        
        Args:
            sql: SQL string to optimize
            
        Returns:
            Optimized SQL string
        """
        if not self.optimize_brackets:
            return sql
        
        # Remove outer parentheses if they wrap the entire expression
        sql = sql.strip()
        if sql.startswith('(') and sql.endswith(')'):
            # Check if these are truly outer parentheses
            paren_count = 0
            for i, char in enumerate(sql):
                if char == '(':
                    paren_count += 1
                elif char == ')':
                    paren_count -= 1
                    if paren_count == 0 and i < len(sql) - 1:
                        # Found closing paren before end, not outer parentheses
                        break
            else:
                # Made it through the whole string, these are outer parentheses
                sql = sql[1:-1].strip()
        
        return sql
    
    def get_condition_tree_info(self, where_clause: WhereClause) -> Dict[str, Any]:
        """
        Get information about the condition tree structure.
        
        Args:
            where_clause: WhereClause to analyze
            
        Returns:
            Dictionary with tree information
        """
        return {
            'nesting_depth': where_clause.get_nesting_depth(),
            'condition_count': where_clause.count_conditions(),
            'referenced_fields': where_clause.get_referenced_fields(),
            'has_nested_groups': self._has_nested_groups(where_clause.condition)
        }
    
    def _has_nested_groups(self, condition: Union[WhereCondition, WhereGroup]) -> bool:
        """Check if condition contains nested groups."""
        if isinstance(condition, WhereCondition):
            return False
        
        for sub_condition in condition.conditions:
            if isinstance(sub_condition, WhereGroup):
                return True
            elif self._has_nested_groups(sub_condition):
                return True
        
        return False