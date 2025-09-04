"""
SELECT clause builder implementation.

Handles building SQL SELECT clauses from SelectClause models with support
for fields, expressions, aggregates, and aliases.
"""

from typing import List, Union
from ..models import SelectClause, SelectField, SelectExpression, AggregateField
from ..models.enums import AggregateFunction

# 动态导入窗口函数支持
try:
    from ..models.window_functions import WindowSelectField
    from .window_functions import WindowFunctionBuilder
    _WINDOW_SUPPORT = True
except ImportError:
    _WINDOW_SUPPORT = False


class SelectBuilder:
    """
    Builder for SQL SELECT clauses.
    
    Converts SelectClause model objects into SQL SELECT statements
    with proper identifier quoting and expression handling.
    """
    
    def __init__(self, quote_identifiers: bool = True):
        """
        Initialize SELECT builder.
        
        Args:
            quote_identifiers: Whether to quote SQL identifiers
        """
        self.quote_identifiers = quote_identifiers
        
        # 初始化窗口函数构建器（如果支持）
        if _WINDOW_SUPPORT:
            self.window_builder = WindowFunctionBuilder(quote_identifiers)
    
    def build(self, select_clause: SelectClause) -> str:
        """
        Build SQL SELECT clause from SelectClause model.
        
        Args:
            select_clause: SelectClause model object
            
        Returns:
            SQL SELECT clause string
        """
        distinct = "DISTINCT " if select_clause.distinct else ""
        
        field_expressions = []
        for field_item in select_clause.fields:
            field_sql = self._build_select_item(field_item)
            field_expressions.append(field_sql)
        
        fields_sql = ", ".join(field_expressions)
        return f"SELECT {distinct}{fields_sql}"
    
    def _build_select_item(self, item: Union[SelectField, SelectExpression, AggregateField]) -> str:
        """
        Build SQL for a single SELECT item.
        
        Args:
            item: SELECT item (field, expression, aggregate, or window function)
            
        Returns:
            SQL string for the SELECT item
        """
        if isinstance(item, SelectField):
            return self._build_field(item)
        elif isinstance(item, SelectExpression):
            return self._build_expression(item)
        elif isinstance(item, AggregateField):
            return self._build_aggregate(item)
        elif _WINDOW_SUPPORT and isinstance(item, WindowSelectField):
            return self._build_window_function(item)
        else:
            raise ValueError(f"Unsupported SELECT item type: {type(item)}")
    
    def _build_field(self, field: SelectField) -> str:
        """
        Build SQL for a simple field selection.
        
        Args:
            field: SelectField model
            
        Returns:
            SQL string for field selection
        """
        field_name = field.field
        
        # Quote identifier if needed (but not for * or functions)
        if self.quote_identifiers and field_name != "*" and not self._is_function_call(field_name):
            field_name = self._quote_identifier(field_name)
        
        # Add alias if specified
        if field.alias:
            alias = self._quote_identifier(field.alias) if self.quote_identifiers else field.alias
            return f"{field_name} AS {alias}"
        
        return field_name
    
    def _build_expression(self, expression: SelectExpression) -> str:
        """
        Build SQL for an expression selection.
        
        Args:
            expression: SelectExpression model
            
        Returns:
            SQL string for expression
        """
        expr_sql = expression.expression
        
        # Add alias if specified
        if expression.alias:
            alias = self._quote_identifier(expression.alias) if self.quote_identifiers else expression.alias
            return f"({expr_sql}) AS {alias}"
        
        return f"({expr_sql})"
    
    def _build_aggregate(self, aggregate: AggregateField) -> str:
        """
        Build SQL for an aggregate function.
        
        Args:
            aggregate: AggregateField model
            
        Returns:
            SQL string for aggregate function
        """
        function_name = self._get_function_sql_name(aggregate.function)
        
        # Build function call
        if aggregate.function == AggregateFunction.COUNT and aggregate.field is None:
            # COUNT(*)
            function_sql = f"{function_name}(*)"
        else:
            # Regular aggregate with field
            field_name = aggregate.field
            if self.quote_identifiers and field_name and not self._is_function_call(field_name):
                field_name = self._quote_identifier(field_name)
            
            distinct_sql = "DISTINCT " if aggregate.distinct else ""
            function_sql = f"{function_name}({distinct_sql}{field_name})"
        
        # Add alias if specified
        if aggregate.alias:
            alias = self._quote_identifier(aggregate.alias) if self.quote_identifiers else aggregate.alias
            return f"{function_sql} AS {alias}"
        
        return function_sql
    
    def _get_function_sql_name(self, function: AggregateFunction) -> str:
        """
        Get SQL function name for aggregate function.
        
        Args:
            function: AggregateFunction enum value
            
        Returns:
            SQL function name
        """
        function_mapping = {
            AggregateFunction.COUNT: "COUNT",
            AggregateFunction.SUM: "SUM", 
            AggregateFunction.AVG: "AVG",
            AggregateFunction.MIN: "MIN",
            AggregateFunction.MAX: "MAX",
            AggregateFunction.GROUP_CONCAT: "GROUP_CONCAT",
            AggregateFunction.STRING_AGG: "STRING_AGG",
            AggregateFunction.STDDEV: "STDDEV",
            AggregateFunction.VARIANCE: "VARIANCE",
        }
        
        return function_mapping.get(function, function.value.upper())
    
    def _build_window_function(self, window_field: 'WindowSelectField') -> str:
        """
        构建窗口函数SQL
        
        Args:
            window_field: 窗口函数字段
            
        Returns:
            窗口函数SQL字符串
        """
        if not _WINDOW_SUPPORT:
            raise ValueError("Window functions are not supported")
        
        return self.window_builder.build_window_function(window_field.window_function)
    
    def _is_function_call(self, field_name: str) -> bool:
        """
        Check if field name is actually a function call.
        
        Args:
            field_name: Field name to check
            
        Returns:
            True if it looks like a function call
        """
        return "(" in field_name and ")" in field_name
    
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