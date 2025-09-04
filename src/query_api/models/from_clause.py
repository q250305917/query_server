"""
FROM clause models for query building
"""

from typing import Optional, Union, List
from pydantic import Field, field_validator

from .base import BaseModel


class TableReference(BaseModel):
    """
    Represents a table reference in FROM clause.
    
    Examples:
        - FROM users
        - FROM schema.users
        - FROM database.schema.users AS u
    """
    
    table: str = Field(
        ...,
        description="Table name, can include schema/database prefix",
        examples=["users", "public.users", "analytics.public.user_events"]
    )
    
    alias: Optional[str] = Field(
        None,
        description="Optional table alias",
        examples=["u", "usr", "events"]
    )
    
    @field_validator('table')
    @classmethod
    def validate_table_name(cls, v: str) -> str:
        """Validate table name format."""
        if not v or not v.strip():
            raise ValueError("Table name cannot be empty")
        
        # Basic validation for table name format
        table_name = v.strip()
        if not table_name.replace('.', '').replace('_', '').replace('-', '').isalnum():
            raise ValueError("Table name contains invalid characters")
        
        return table_name
    
    @field_validator('alias')
    @classmethod
    def validate_alias(cls, v: Optional[str]) -> Optional[str]:
        """Validate alias format."""
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError("Alias cannot be empty string")
            if not v.replace('_', '').isalnum():
                raise ValueError("Alias contains invalid characters")
        return v


class SubqueryReference(BaseModel):
    """
    Represents a subquery in FROM clause.
    
    Examples:
        - FROM (SELECT * FROM users WHERE active = true) AS active_users
    """
    
    # For now, we'll represent subqueries as strings
    # In a full implementation, this would reference another QueryObject
    subquery: str = Field(
        ..., 
        description="Subquery SQL string",
        examples=[
            "SELECT user_id, name FROM users WHERE active = true",
            "SELECT product_id, SUM(quantity) FROM orders GROUP BY product_id"
        ]
    )
    
    alias: str = Field(
        ...,
        description="Required alias for subquery",
        examples=["active_users", "product_totals", "sq"]
    )
    
    @field_validator('subquery')
    @classmethod
    def validate_subquery(cls, v: str) -> str:
        """Basic validation for subquery string."""
        if not v or not v.strip():
            raise ValueError("Subquery cannot be empty")
        
        subquery = v.strip()
        if not subquery.upper().startswith('SELECT'):
            raise ValueError("Subquery must start with SELECT")
        
        return subquery
    
    @field_validator('alias')
    @classmethod
    def validate_alias_required(cls, v: str) -> str:
        """Subqueries must have an alias."""
        if not v or not v.strip():
            raise ValueError("Subquery alias is required")
        
        alias = v.strip()
        if not alias.replace('_', '').isalnum():
            raise ValueError("Alias contains invalid characters")
        
        return alias


class CteReference(BaseModel):
    """
    Represents a Common Table Expression (CTE) reference.
    
    Examples:
        - WITH user_stats AS (SELECT ...) SELECT * FROM user_stats
    """
    
    name: str = Field(
        ...,
        description="CTE name",
        examples=["user_stats", "monthly_totals", "recursive_data"]
    )
    
    recursive: bool = Field(
        False,
        description="Whether this is a recursive CTE"
    )
    
    @field_validator('name')
    @classmethod
    def validate_cte_name(cls, v: str) -> str:
        """Validate CTE name format."""
        if not v or not v.strip():
            raise ValueError("CTE name cannot be empty")
        
        name = v.strip()
        if not name.replace('_', '').isalnum():
            raise ValueError("CTE name contains invalid characters")
        
        return name


# Union type for all possible FROM sources
FromSource = Union[TableReference, SubqueryReference, CteReference]


class FromClause(BaseModel):
    """
    Complete FROM clause definition.
    
    Supports:
    - Table references: users, schema.table
    - Subqueries: (SELECT ...) AS alias
    - CTEs: WITH cte AS (...) SELECT ... FROM cte
    """
    
    source: FromSource = Field(
        ...,
        description="Primary data source for the query"
    )
    
    @field_validator('source')
    @classmethod
    def validate_source(cls, v: FromSource) -> FromSource:
        """Validate the from source."""
        if v is None:
            raise ValueError("FROM source cannot be None")
        return v
    
    def get_table_name(self) -> str:
        """
        Get the primary table name for this FROM clause.
        
        Returns:
            The table name or alias that can be referenced in other parts of query
        """
        if isinstance(self.source, TableReference):
            return self.source.alias or self.source.table.split('.')[-1]
        elif isinstance(self.source, SubqueryReference):
            return self.source.alias
        elif isinstance(self.source, CteReference):
            return self.source.name
        else:
            raise ValueError(f"Unknown source type: {type(self.source)}")
    
    def get_source_identifier(self) -> str:
        """
        Get the source identifier for SQL generation.
        
        Returns:
            The identifier to use in generated SQL
        """
        if isinstance(self.source, TableReference):
            result = self.source.table
            if self.source.alias:
                result += f" AS {self.source.alias}"
            return result
        elif isinstance(self.source, SubqueryReference):
            return f"({self.source.subquery}) AS {self.source.alias}"
        elif isinstance(self.source, CteReference):
            return self.source.name
        else:
            raise ValueError(f"Unknown source type: {type(self.source)}")