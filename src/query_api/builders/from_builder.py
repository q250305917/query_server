"""
FROM clause builder implementation.

Handles building SQL FROM clauses from FromClause models with support
for table references, subqueries, and aliases.
"""

from ..models import FromClause, TableReference, SubqueryReference, CteReference


class FromBuilder:
    """
    Builder for SQL FROM clauses.
    
    Converts FromClause model objects into SQL FROM statements
    with proper table/alias handling.
    """
    
    def __init__(self, quote_identifiers: bool = True):
        """
        Initialize FROM builder.
        
        Args:
            quote_identifiers: Whether to quote SQL identifiers
        """
        self.quote_identifiers = quote_identifiers
    
    def build(self, from_clause: FromClause) -> str:
        """
        Build SQL FROM clause from FromClause model.
        
        Args:
            from_clause: FromClause model object
            
        Returns:
            SQL FROM clause string
        """
        source_sql = self._build_source(from_clause.source)
        return f"FROM {source_sql}"
    
    def _build_source(self, source) -> str:
        """
        Build SQL for FROM source.
        
        Args:
            source: Source object (TableReference, SubqueryReference, or CteReference)
            
        Returns:
            SQL string for the source
        """
        if isinstance(source, TableReference):
            return self._build_table_reference(source)
        elif isinstance(source, SubqueryReference):
            return self._build_subquery_reference(source)
        elif isinstance(source, CteReference):
            return self._build_cte_reference(source)
        else:
            raise ValueError(f"Unsupported FROM source type: {type(source)}")
    
    def _build_table_reference(self, table_ref: TableReference) -> str:
        """
        Build SQL for table reference.
        
        Args:
            table_ref: TableReference model
            
        Returns:
            SQL string for table reference
        """
        table_name = table_ref.table
        
        # Quote table name if needed
        if self.quote_identifiers:
            table_name = self._quote_table_name(table_name)
        
        # Add alias if specified
        if table_ref.alias:
            alias = self._quote_identifier(table_ref.alias) if self.quote_identifiers else table_ref.alias
            return f"{table_name} AS {alias}"
        
        return table_name
    
    def _build_subquery_reference(self, subquery_ref: SubqueryReference) -> str:
        """
        Build SQL for subquery reference.
        
        Args:
            subquery_ref: SubqueryReference model
            
        Returns:
            SQL string for subquery reference
        """
        subquery_sql = subquery_ref.subquery.strip()
        
        # Ensure subquery is wrapped in parentheses
        if not (subquery_sql.startswith("(") and subquery_sql.endswith(")")):
            subquery_sql = f"({subquery_sql})"
        
        alias = self._quote_identifier(subquery_ref.alias) if self.quote_identifiers else subquery_ref.alias
        return f"{subquery_sql} AS {alias}"
    
    def _build_cte_reference(self, cte_ref: CteReference) -> str:
        """
        Build SQL for CTE reference.
        
        Args:
            cte_ref: CteReference model
            
        Returns:
            SQL string for CTE reference
        """
        cte_name = cte_ref.name
        
        if self.quote_identifiers:
            cte_name = self._quote_identifier(cte_name)
        
        return cte_name
    
    def _quote_table_name(self, table_name: str) -> str:
        """
        Quote table name with support for schema/database prefixes.
        
        Args:
            table_name: Table name (may include schema.table or db.schema.table)
            
        Returns:
            Quoted table name
        """
        # Handle qualified table names (database.schema.table)
        parts = table_name.split(".")
        quoted_parts = [self._quote_identifier(part) for part in parts]
        return ".".join(quoted_parts)
    
    def _quote_identifier(self, identifier: str) -> str:
        """
        Quote SQL identifier with backticks.
        
        Args:
            identifier: Identifier to quote
            
        Returns:
            Quoted identifier
        """
        return f"`{identifier}`"