"""
Main query models that combine all query components
"""

from typing import Optional, Dict, Any, List, Union
from pydantic import Field, field_validator, model_validator

from .base import BaseModel
from .enums import DataSourceType
from .select import SelectClause
from .from_clause import FromClause
from .conditions import WhereClause  
from .joins import JoinsClause, JoinClause
from .group_by import GroupByClause
from .having import HavingClause
from .ordering import OrderByClause
from .pagination import PaginationClause
from .cte import WithClause


class QueryObject(BaseModel):
    """
    Complete SQL query definition using structured JSON.
    
    Represents a full SELECT query with all possible clauses:
    - WITH: Common Table Expressions (CTEs)
    - SELECT: fields, expressions, aggregates
    - FROM: tables, subqueries, CTEs
    - JOIN: inner, left, right, full, cross joins
    - WHERE: conditions and logical operations
    - GROUP BY: grouping specification for aggregation
    - HAVING: conditions for filtering grouped results
    - ORDER BY: sorting specification
    - LIMIT/OFFSET: pagination
    """
    
    with_clause: Optional[WithClause] = Field(
        None,
        description="WITH clause defining Common Table Expressions (CTEs)"
    )
    
    select: SelectClause = Field(
        ...,
        description="SELECT clause defining what data to retrieve"
    )
    
    from_clause: FromClause = Field(
        ...,
        alias="from",
        description="FROM clause defining the primary data source"
    )
    
    joins: Optional[Union[List[JoinClause], JoinsClause]] = Field(
        None,
        description="JOIN clauses for combining multiple tables"
    )
    
    @field_validator('joins', mode='before')
    @classmethod
    def validate_joins(cls, v) -> Union[List[JoinClause], JoinsClause, None]:
        """验证和转换joins字段，支持两种格式"""
        if v is None:
            return v
        
        # 如果是列表，直接返回（新格式）
        if isinstance(v, list):
            return v
        
        # 如果是字典且包含joins键，返回其值（处理嵌套格式）
        if isinstance(v, dict) and 'joins' in v:
            return JoinsClause(**v)
        
        # 如果是字典但没有joins键，假设它是JoinsClause的直接表示
        if isinstance(v, dict):
            return JoinsClause(**v)
        
        # 其他情况，直接返回让Pydantic处理
        return v
    
    where: Optional[WhereClause] = Field(
        None,
        description="WHERE clause for filtering data"
    )
    
    group_by: Optional[GroupByClause] = Field(
        None,
        description="GROUP BY clause for grouping results"
    )
    
    having: Optional[HavingClause] = Field(
        None,
        description="HAVING clause for filtering grouped results"
    )
    
    order_by: Optional[OrderByClause] = Field(
        None,
        description="ORDER BY clause for sorting results"
    )
    
    pagination: Optional[PaginationClause] = Field(
        None,
        description="LIMIT and OFFSET for result pagination"
    )
    
    @model_validator(mode='after')
    def validate_query_consistency(self) -> 'QueryObject':
        """Validate consistency across query components."""
        # Get all available table/alias names
        available_tables = set()
        
        # Add CTE names to available tables first (they have highest precedence)
        if self.with_clause:
            for cte_name in self.with_clause.get_cte_names():
                available_tables.add(cte_name)
        
        # Add main table
        main_table = self.from_clause.get_table_name()
        available_tables.add(main_table)
        
        # Add joined tables
        if self.joins:
            if isinstance(self.joins, list):
                # 新格式：直接是JoinClause列表
                for join in self.joins:
                    available_tables.add(join.get_target_alias())
            else:
                # 旧格式：JoinsClause对象
                for table in self.joins.get_joined_tables():
                    available_tables.add(table)
        
        # Validate field references in SELECT
        self._validate_field_references("SELECT", self.select.fields, available_tables)
        
        # Validate field references in WHERE
        if self.where:
            where_fields = self.where.get_referenced_fields()
            self._validate_field_references("WHERE", where_fields, available_tables)
        
        # Validate field references in GROUP BY
        if self.group_by:
            group_fields = self.group_by.get_referenced_fields()
            self._validate_field_references("GROUP BY", group_fields, available_tables)
        
        # Validate field references in HAVING
        if self.having:
            having_fields = self.having.get_referenced_fields()
            self._validate_field_references("HAVING", having_fields, available_tables)
        
        # Validate field references in ORDER BY
        if self.order_by:
            order_fields = self.order_by.get_referenced_fields()
            self._validate_field_references("ORDER BY", order_fields, available_tables)
        
        return self
    
    def _validate_field_references(self, clause_name: str, field_refs: List[Any], available_tables: set):
        """
        Validate that field references use available table aliases.
        
        This is a basic validation - in a full implementation, we'd need
        actual schema information to validate field names.
        """
        # For now, just check that qualified field names reference known tables
        for field_ref in field_refs:
            field_str = str(field_ref)
            if '.' in field_str:
                table_part = field_str.split('.')[0]
                if table_part not in available_tables and table_part not in ['*', 'COUNT', 'SUM', 'AVG', 'MIN', 'MAX']:
                    # Skip validation warnings for now - would need schema info
                    pass
    
    def get_referenced_tables(self) -> List[str]:
        """
        Get all tables referenced in this query.
        
        Returns:
            List of table names/aliases used in the query (including CTEs)
        """
        tables = []
        
        # Add CTE names first
        if self.with_clause:
            tables.extend(self.with_clause.get_cte_names())
        
        # Add main table
        tables.append(self.from_clause.get_table_name())
        
        # Add joined tables
        if self.joins:
            if isinstance(self.joins, list):
                # 新格式：直接是JoinClause列表
                for join in self.joins:
                    tables.append(join.get_target_alias())
            else:
                # 旧格式：JoinsClause对象
                tables.extend(self.joins.get_joined_tables())
        
        return tables


class QueryRequest(BaseModel):
    """
    Complete API request for executing a query.
    
    Contains the query definition along with execution parameters
    and data source specification.
    """
    
    query: QueryObject = Field(
        ...,
        description="The query to execute"
    )
    
    data_source: str = Field(
        ...,
        description="Data source identifier to execute the query against",
        examples=["clickhouse_main", "mysql_analytics", "doris_warehouse"]
    )
    
    dry_run: bool = Field(
        False,
        description="If true, validate and return SQL without executing"
    )
    
    explain: bool = Field(
        False, 
        description="If true, return query execution plan instead of results"
    )
    
    timeout_seconds: Optional[int] = Field(
        30,
        gt=0,
        le=300,
        description="Query timeout in seconds (max 300)"
    )
    
    cache_ttl_seconds: Optional[int] = Field(
        300,
        ge=0,
        le=3600,
        description="Cache TTL in seconds (0 = no cache, max 3600)"
    )
    
    parameters: Optional[Dict[str, Any]] = Field(
        None,
        description="Query parameters for parameterized queries",
        examples=[
            {"user_id": 123, "start_date": "2023-01-01"},
            {"category": "electronics", "min_price": 100.0}
        ]
    )
    
    @field_validator('data_source')
    @classmethod
    def validate_data_source_format(cls, v: str) -> str:
        """Validate data source identifier format."""
        if not v or not v.strip():
            raise ValueError("Data source cannot be empty")
        
        # Basic format validation
        data_source = v.strip()
        if not data_source.replace('_', '').replace('-', '').isalnum():
            raise ValueError("Data source contains invalid characters")
        
        return data_source
    
    @field_validator('timeout_seconds')
    @classmethod 
    def validate_timeout(cls, v: Optional[int]) -> Optional[int]:
        """Validate timeout value."""
        if v is not None:
            if v <= 0:
                raise ValueError("Timeout must be greater than 0")
            if v > 300:
                raise ValueError("Timeout cannot exceed 300 seconds")
        return v
    
    def get_effective_timeout(self) -> int:
        """
        Get the effective timeout for this request.
        
        Returns:
            Timeout in seconds (default 30 if not specified)
        """
        return self.timeout_seconds or 30
    
    def is_read_only(self) -> bool:
        """
        Check if this is a read-only query.
        
        For now, all queries are read-only since we only support SELECT.
        In the future, this would check for INSERT/UPDATE/DELETE.
        
        Returns:
            True (all current queries are read-only)
        """
        return True
    
    def get_cache_key_components(self) -> Dict[str, Any]:
        """
        Get components for generating a cache key.
        
        Returns:
            Dictionary with key components for caching
        """
        return {
            "query": self.query.model_dump(),
            "data_source": self.data_source,
            "parameters": self.parameters or {}
        }


# 在QueryObject定义后重建CTE模型
try:
    from .cte import rebuild_cte_models
    rebuild_cte_models()
except ImportError:
    pass  # 如果cte模块未定义则忽略