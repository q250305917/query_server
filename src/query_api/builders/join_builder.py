"""
JOIN clause builder for SQL query generation.

Epic 3 Story 3.1: 复杂JOIN查询支持
Handles INNER, OUTER, CROSS joins with support for ClickHouse GLOBAL joins.
"""

from typing import Dict, Any, List, Tuple, Optional
from ..models import JoinClause, JoinsClause, JoinCondition, JoinType
from ..models.enums import ComparisonOperator
from .base import DatabaseDialect
from ..models.conditions import WhereCondition
from .where import WhereBuilder


class JoinBuilder:
    """
    Builder for SQL JOIN clauses.
    
    Handles various join types including:
    - INNER JOIN
    - LEFT/RIGHT/FULL OUTER JOIN
    - CROSS JOIN
    - ClickHouse GLOBAL JOIN
    
    Supports complex join conditions and multi-table joins.
    """
    
    def __init__(self, quote_identifiers: bool = True, dialect: DatabaseDialect = DatabaseDialect.STANDARD):
        """
        Initialize JOIN builder.
        
        Args:
            quote_identifiers: Whether to quote table/column names
            dialect: Database dialect for SQL generation
        """
        self.quote_identifiers = quote_identifiers
        self.dialect = dialect
        self.where_builder = WhereBuilder(quote_identifiers)
        self._parameter_counter = 0
        self._parameters: Dict[str, Any] = {}
    
    def _quote_identifier(self, identifier: str) -> str:
        """
        Quote SQL identifier based on dialect.
        
        Args:
            identifier: SQL identifier (table, column name)
            
        Returns:
            Properly quoted identifier
        """
        if not self.quote_identifiers:
            return identifier
        
        if self.dialect == DatabaseDialect.MYSQL:
            return f"`{identifier}`"
        elif self.dialect == DatabaseDialect.POSTGRESQL:
            return f'"{identifier}"'
        elif self.dialect == DatabaseDialect.CLICKHOUSE:
            return f"`{identifier}`"
        else:
            # Standard SQL - no quoting for simple identifiers
            return identifier
    
    def build(self, joins_clause: JoinsClause) -> Tuple[str, Dict[str, Any]]:
        """
        Build complete JOIN clause SQL.
        
        Args:
            joins_clause: JoinsClause containing all join operations
            
        Returns:
            Tuple of (SQL string, parameters dict)
        """
        if not joins_clause or not joins_clause.has_joins():
            return "", {}
        
        join_parts = []
        all_parameters = {}
        
        for join in joins_clause.joins:
            join_sql, params = self.build_single_join(join)
            join_parts.append(join_sql)
            all_parameters.update(params)
        
        return " ".join(join_parts), all_parameters
    
    def build_single_join(self, join_clause: JoinClause) -> Tuple[str, Dict[str, Any]]:
        """
        Build SQL for a single JOIN operation.
        
        Args:
            join_clause: Single JOIN clause
            
        Returns:
            Tuple of (SQL string, parameters dict)
        """
        self._parameters = {}
        
        # Build JOIN keyword
        join_keyword = self._build_join_keyword(join_clause)
        
        # Build table reference
        table_ref = self._build_table_reference(join_clause)
        
        # Build ON conditions
        on_clause = self._build_on_clause(join_clause)
        
        # Combine parts
        if on_clause:
            join_sql = f"{join_keyword} {table_ref} ON {on_clause}"
        else:
            # CROSS JOIN doesn't have ON clause
            join_sql = f"{join_keyword} {table_ref}"
        
        return join_sql, self._parameters
    
    def _build_join_keyword(self, join_clause: JoinClause) -> str:
        """
        Build the JOIN keyword with modifiers.
        
        Args:
            join_clause: JOIN clause
            
        Returns:
            JOIN keyword string (e.g., "LEFT JOIN", "GLOBAL INNER JOIN")
        """
        join_type = join_clause.join_type
        
        # Handle ClickHouse GLOBAL modifier
        if join_clause.is_global and self.dialect == DatabaseDialect.CLICKHOUSE:
            global_prefix = "GLOBAL "
        else:
            global_prefix = ""
        
        # Map join types to SQL keywords
        if join_type == JoinType.INNER:
            return f"{global_prefix}INNER JOIN"
        elif join_type == JoinType.LEFT:
            return f"{global_prefix}LEFT OUTER JOIN"
        elif join_type == JoinType.RIGHT:
            return f"{global_prefix}RIGHT OUTER JOIN"
        elif join_type == JoinType.FULL:
            return f"{global_prefix}FULL OUTER JOIN"
        elif join_type == JoinType.CROSS:
            return "CROSS JOIN"  # CROSS JOIN doesn't support GLOBAL
        else:
            raise ValueError(f"Unsupported join type: {join_type}")
    
    def _build_table_reference(self, join_clause: JoinClause) -> str:
        """
        Build the table reference for the JOIN.
        
        Args:
            join_clause: JOIN clause
            
        Returns:
            Table reference string
        """
        from ..models.from_clause import TableReference, SubqueryReference, CteReference
        
        source = join_clause.source
        
        if isinstance(source, TableReference):
            table_name = self._quote_identifier(source.table)
            if source.alias:
                return f"{table_name} AS {self._quote_identifier(source.alias)}"
            return table_name
            
        elif isinstance(source, SubqueryReference):
            # For subqueries, we need to wrap in parentheses
            # Note: Subquery SQL generation would be handled separately
            subquery_sql = f"(/* subquery */)"  # Placeholder
            return f"{subquery_sql} AS {self._quote_identifier(source.alias)}"
            
        elif isinstance(source, CteReference):
            # CTE is just referenced by name
            return self._quote_identifier(source.name)
            
        else:
            raise ValueError(f"Unsupported source type: {type(source)}")
    
    def _build_on_clause(self, join_clause: JoinClause) -> Optional[str]:
        """
        Build the ON clause for the JOIN.
        
        Args:
            join_clause: JOIN clause
            
        Returns:
            ON clause SQL or None for CROSS JOIN
        """
        if join_clause.join_type == JoinType.CROSS:
            return None
        
        on_conditions = []
        
        # Build join conditions
        if join_clause.conditions:
            for condition in join_clause.conditions:
                condition_sql = self._build_join_condition(condition)
                on_conditions.append(condition_sql)
        
        # Build additional WHERE-style conditions
        if join_clause.additional_conditions:
            for where_condition in join_clause.additional_conditions:
                condition_sql, params = self._build_where_condition(where_condition)
                on_conditions.append(condition_sql)
                self._parameters.update(params)
        
        if not on_conditions:
            return None
        
        # Join all conditions with AND
        return " AND ".join(on_conditions)
    
    def _build_join_condition(self, condition: JoinCondition) -> str:
        """
        Build a single join condition.
        
        Args:
            condition: Join condition
            
        Returns:
            SQL condition string
        """
        left_field = self._process_field_reference(condition.left_field)
        right_field = self._process_field_reference(condition.right_field)
        
        operator = self._get_operator_sql(condition.operator)
        
        return f"{left_field} {operator} {right_field}"
    
    def _build_where_condition(self, condition: WhereCondition) -> Tuple[str, Dict[str, Any]]:
        """
        Build a WHERE-style condition for the ON clause.
        
        Args:
            condition: WHERE condition
            
        Returns:
            Tuple of (SQL string, parameters dict)
        """
        # Use the WHERE builder for consistency
        return self.where_builder.build_condition(condition)
    
    def _process_field_reference(self, field: str) -> str:
        """
        Process a field reference, handling expressions and identifiers.
        
        Args:
            field: Field name or expression
            
        Returns:
            Processed field reference
        """
        # Check if it's an expression (contains functions, operators, etc.)
        if self._is_expression(field):
            return field
        
        # Handle qualified field names (table.column)
        if '.' in field:
            parts = field.split('.', 1)
            table = self._quote_identifier(parts[0])
            column = self._quote_identifier(parts[1])
            return f"{table}.{column}"
        
        # Simple field name
        return self._quote_identifier(field)
    
    def _is_expression(self, field: str) -> bool:
        """
        Check if a field is an expression rather than a simple identifier.
        
        Args:
            field: Field string to check
            
        Returns:
            True if field appears to be an expression
        """
        expression_indicators = [
            '(', ')', '+', '-', '*', '/', 
            'COALESCE', 'UPPER', 'LOWER', 'CAST',
            'CASE', 'WHEN', 'THEN', 'ELSE', 'END'
        ]
        field_upper = field.upper()
        return any(indicator in field_upper for indicator in expression_indicators)
    
    def _get_operator_sql(self, operator: ComparisonOperator) -> str:
        """
        Get SQL representation of comparison operator.
        
        Args:
            operator: Comparison operator enum
            
        Returns:
            SQL operator string
        """
        operator_map = {
            ComparisonOperator.EQ: "=",
            ComparisonOperator.NEQ: "!=",
            ComparisonOperator.GT: ">",
            ComparisonOperator.GTE: ">=",
            ComparisonOperator.LT: "<",
            ComparisonOperator.LTE: "<=",
            ComparisonOperator.LIKE: "LIKE",
            ComparisonOperator.NOT_LIKE: "NOT LIKE",
            ComparisonOperator.IN: "IN",
            ComparisonOperator.NOT_IN: "NOT IN",
            ComparisonOperator.IS_NULL: "IS NULL",
            ComparisonOperator.IS_NOT_NULL: "IS NOT NULL"
        }
        
        return operator_map.get(operator, "=")


class JoinOptimizer:
    """
    Optimizer for JOIN operations.
    
    Provides optimization strategies for JOIN ordering and execution.
    """
    
    def __init__(self, statistics: Optional[Dict[str, Any]] = None):
        """
        Initialize JOIN optimizer.
        
        Args:
            statistics: Table statistics for optimization decisions
        """
        self.statistics = statistics or {}
    
    def optimize_join_order(self, joins: List[JoinClause]) -> List[JoinClause]:
        """
        Optimize the order of JOIN operations.
        
        Uses heuristics and statistics to determine optimal join order:
        1. Prefer smaller tables first
        2. Prefer high-selectivity joins early
        3. Consider join type (INNER before OUTER)
        
        Args:
            joins: List of JOIN clauses
            
        Returns:
            Reordered list of JOIN clauses
        """
        if len(joins) <= 1:
            return joins
        
        # Simple heuristic: INNER joins before OUTER joins
        inner_joins = [j for j in joins if j.join_type == JoinType.INNER]
        outer_joins = [j for j in joins if j.join_type != JoinType.INNER]
        
        # If we have statistics, sort by estimated table size
        if self.statistics:
            inner_joins = self._sort_by_table_size(inner_joins)
            outer_joins = self._sort_by_table_size(outer_joins)
        
        return inner_joins + outer_joins
    
    def _sort_by_table_size(self, joins: List[JoinClause]) -> List[JoinClause]:
        """
        Sort joins by estimated table size.
        
        Args:
            joins: List of JOIN clauses
            
        Returns:
            Sorted list with smaller tables first
        """
        def get_table_size(join: JoinClause) -> int:
            from ..models.from_clause import TableReference
            
            if isinstance(join.source, TableReference):
                table_name = join.source.table
                return self.statistics.get(table_name, {}).get('row_count', float('inf'))
            return float('inf')
        
        return sorted(joins, key=get_table_size)
    
    def suggest_join_hints(self, join: JoinClause) -> Dict[str, Any]:
        """
        Suggest optimization hints for a JOIN operation.
        
        Args:
            join: JOIN clause
            
        Returns:
            Dictionary of suggested hints
        """
        hints = {}
        
        from ..models.from_clause import TableReference
        
        if isinstance(join.source, TableReference):
            table_name = join.source.table
            table_stats = self.statistics.get(table_name, {})
            
            row_count = table_stats.get('row_count', 0)
            
            # Suggest broadcast join for small tables
            if row_count < 10000:
                hints['broadcast'] = True
            
            # Suggest hash join for medium tables
            elif row_count < 1000000:
                hints['hash'] = True
            
            # Suggest merge join for large sorted tables
            else:
                hints['merge'] = True
        
        return hints