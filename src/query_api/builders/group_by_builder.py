"""
GROUP BY clause builder implementation.

Handles building SQL GROUP BY clauses from GroupByClause models with proper 
identifier quoting and expression handling.
"""

from typing import List
from ..models.group_by import GroupByClause, GroupByField


class GroupByBuilder:
    """
    Builder for SQL GROUP BY clauses.
    
    Converts GroupByClause model objects into SQL GROUP BY statements
    with proper identifier quoting and expression handling.
    """
    
    def __init__(self, quote_identifiers: bool = True):
        """
        Initialize GROUP BY builder.
        
        Args:
            quote_identifiers: Whether to quote SQL identifiers
        """
        self.quote_identifiers = quote_identifiers
    
    def build(self, group_by_clause: GroupByClause) -> str:
        """
        Build SQL GROUP BY clause from GroupByClause model.
        
        Args:
            group_by_clause: GroupByClause model object
            
        Returns:
            SQL GROUP BY clause string
        """
        if not group_by_clause.fields:
            return ""
        
        group_expressions = []
        for field in group_by_clause.fields:
            field_sql = self._build_group_field(field)
            group_expressions.append(field_sql)
        
        fields_sql = ", ".join(group_expressions)
        return f"GROUP BY {fields_sql}"
    
    def _build_group_field(self, field: GroupByField) -> str:
        """
        Build SQL for a single GROUP BY field.
        
        Args:
            field: GroupByField model
            
        Returns:
            SQL string for the field
        """
        field_name = field.field
        
        # Quote identifier if needed (but not for expressions/functions)
        if self.quote_identifiers and not self._is_expression(field_name):
            field_name = self._quote_identifier(field_name)
        
        return field_name
    
    def _is_expression(self, field_name: str) -> bool:
        """
        Check if field name is an expression rather than simple identifier.
        
        Args:
            field_name: Field name to check
            
        Returns:
            True if field appears to be an expression
        """
        # Simple heuristic: contains function calls or operators
        expression_indicators = ["(", ")", "+", "-", "*", "/", " ", "CASE", "DATE", "YEAR", "MONTH"]
        field_upper = field_name.upper()
        return any(indicator in field_upper for indicator in expression_indicators)
    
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