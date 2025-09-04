"""
Abstract base classes for SQL query builders.

Provides the foundation for building safe, parameterized SQL queries
from Pydantic model objects with support for different database dialects.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Tuple, Optional, Union
from dataclasses import dataclass
from enum import Enum

from ..models import QueryObject


class DatabaseDialect(str, Enum):
    """Supported database dialects for SQL generation."""
    
    STANDARD = "standard"      # Standard SQL
    MYSQL = "mysql"           # MySQL dialect
    POSTGRESQL = "postgresql" # PostgreSQL dialect  
    CLICKHOUSE = "clickhouse" # ClickHouse dialect
    SQLITE = "sqlite"         # SQLite dialect


@dataclass
class ParameterizedQuery:
    """
    Represents a parameterized SQL query with bound parameters.
    
    This structure ensures SQL injection prevention by separating
    the SQL template from user-provided values.
    """
    
    sql: str                           # SQL query with parameter placeholders
    parameters: Dict[str, Any]         # Parameter values to bind
    parameter_order: List[str]         # Order of parameters for positional binding
    
    def get_formatted_sql(self) -> str:
        """
        Get SQL with parameters formatted for display (not for execution).
        
        Returns:
            SQL string with parameter values substituted (for debugging only)
        """
        formatted = self.sql
        for param, value in self.parameters.items():
            # Simple formatting for debugging - not safe for execution
            if isinstance(value, str):
                formatted = formatted.replace(f":{param}", f"'{value}'")
            elif value is None:
                formatted = formatted.replace(f":{param}", "NULL")
            else:
                formatted = formatted.replace(f":{param}", str(value))
        return formatted


@dataclass
class QueryResult:
    """
    Result of query building operation.
    
    Contains the generated SQL query, parameters, and metadata
    about the query building process.
    """
    
    query: ParameterizedQuery          # The parameterized SQL query
    dialect: DatabaseDialect           # Database dialect used
    tables_referenced: List[str]       # Tables referenced in the query
    estimated_complexity: int          # Estimated query complexity (1-10)
    
    @property
    def formatted_sql(self) -> str:
        """Get formatted SQL for display purposes."""
        return self.query.get_formatted_sql()


class BaseQueryBuilder(ABC):
    """
    Abstract base class for SQL query builders.
    
    Implements the builder pattern for constructing SQL queries from
    Pydantic model objects with proper parameter binding for security.
    """
    
    def __init__(self, dialect: DatabaseDialect = DatabaseDialect.STANDARD):
        """
        Initialize the query builder.
        
        Args:
            dialect: Database dialect to use for SQL generation
        """
        self.dialect = dialect
        self._reset()
    
    def _reset(self) -> None:
        """Reset builder state for new query construction."""
        self._parameters: Dict[str, Any] = {}
        self._parameter_counter = 0
        self._tables_referenced: List[str] = []
    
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
    
    def _add_parameter(self, value: Any, prefix: str = "param") -> str:
        """
        Add a parameter value and return its placeholder name.
        
        Args:
            value: Parameter value
            prefix: Parameter name prefix
            
        Returns:
            Parameter placeholder name for SQL
        """
        param_name = self._generate_parameter_name(prefix)
        self._parameters[param_name] = value
        return param_name
    
    def _quote_identifier(self, identifier: str) -> str:
        """
        Quote SQL identifier based on dialect.
        
        Args:
            identifier: SQL identifier (table, column name)
            
        Returns:
            Properly quoted identifier
        """
        if self.dialect == DatabaseDialect.MYSQL:
            return f"`{identifier}`"
        elif self.dialect == DatabaseDialect.POSTGRESQL:
            return f'"{identifier}"'
        elif self.dialect == DatabaseDialect.CLICKHOUSE:
            return f"`{identifier}`"
        else:
            # Standard SQL - no quoting for simple identifiers
            return identifier
    
    def _escape_string_literal(self, value: str) -> str:
        """
        Escape string literal for SQL.
        
        Note: This is primarily for internal use - parameters should
        always be used for user input.
        
        Args:
            value: String value to escape
            
        Returns:
            Escaped string literal
        """
        return value.replace("'", "''")
    
    @abstractmethod
    def build_query(self, query_object: QueryObject) -> QueryResult:
        """
        Build a complete SQL query from a QueryObject.
        
        Args:
            query_object: Pydantic model representing the query
            
        Returns:
            QueryResult with generated SQL and parameters
        """
        pass
    
    @abstractmethod
    def build_select_clause(self, select_clause) -> str:
        """Build SELECT clause from SelectClause model."""
        pass
    
    @abstractmethod 
    def build_from_clause(self, from_clause) -> str:
        """Build FROM clause from FromClause model."""
        pass
    
    @abstractmethod
    def build_where_clause(self, where_clause) -> str:
        """Build WHERE clause from WhereClause model."""
        pass
    
    @abstractmethod
    def build_group_by_clause(self, group_by_clause) -> str:
        """Build GROUP BY clause from GroupByClause model."""
        pass
    
    @abstractmethod
    def build_having_clause(self, having_clause) -> tuple:
        """Build HAVING clause from HavingClause model."""
        pass
    
    @abstractmethod
    def build_order_by_clause(self, order_by_clause) -> str:
        """Build ORDER BY clause from OrderByClause model."""
        pass
    
    @abstractmethod
    def build_limit_clause(self, pagination_clause) -> str:
        """Build LIMIT/OFFSET clause from PaginationClause model."""
        pass
    
    def get_parameter_placeholder(self, param_name: str) -> str:
        """
        Get parameter placeholder for SQL based on dialect.
        
        Args:
            param_name: Parameter name
            
        Returns:
            Placeholder string for SQL
        """
        if self.dialect in (DatabaseDialect.MYSQL, DatabaseDialect.POSTGRESQL):
            return f"%({param_name})s"
        else:
            return f":{param_name}"
    
    def validate_identifier(self, identifier: str) -> bool:
        """
        Validate SQL identifier for security.
        
        Args:
            identifier: SQL identifier to validate
            
        Returns:
            True if identifier is safe to use
        """
        if not identifier:
            return False
        
        # Check for dangerous patterns
        dangerous_patterns = [
            ';', '--', '/*', '*/', 'DROP', 'DELETE', 'UPDATE', 'INSERT',
            'CREATE', 'ALTER', 'EXEC', 'EXECUTE'
        ]
        
        identifier_upper = identifier.upper()
        for pattern in dangerous_patterns:
            if pattern in identifier_upper:
                return False
        
        return True
    
    def estimate_query_complexity(self, query_object: QueryObject) -> int:
        """
        Estimate query complexity on a scale of 1-10.
        
        Args:
            query_object: Query to analyze
            
        Returns:
            Complexity score (1 = simple, 10 = very complex)
        """
        complexity = 1
        
        # Base complexity for SELECT
        complexity += len(query_object.select.fields) // 5
        
        # Add complexity for JOINs
        if query_object.joins and query_object.joins.has_joins():
            complexity += len(query_object.joins.joins) * 2
        
        # Add complexity for WHERE conditions
        if query_object.where:
            where_conditions = query_object.where.flatten_conditions()
            complexity += len(where_conditions) // 3
        
        # Add complexity for ORDER BY
        if query_object.order_by:
            complexity += len(query_object.order_by.fields) // 2
        
        return min(complexity, 10)  # Cap at 10