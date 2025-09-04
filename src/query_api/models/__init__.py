"""
Data models for Universal Query API

This package contains Pydantic models for request/response data structures,
query definitions, and validation schemas.
"""

from .base import BaseModel
from .enums import (
    ComparisonOperator, 
    JoinType, 
    SortDirection, 
    LogicalOperator,
    AggregateFunction,
    DataSourceType
)
from .query import QueryRequest, QueryObject
from .response import (
    APIResponse, 
    ErrorResponse, 
    SuccessResponse,
    QueryResult, 
    QueryMetadata,
    ErrorDetail
)
from .conditions import WhereCondition, WhereGroup, WhereClause
from .select import SelectField, SelectExpression, AggregateField, SelectClause
from .from_clause import TableReference, SubqueryReference, FromClause
from .cte import CteColumnSpec, CteDefinition, WithClause, CteReference
from .joins import JoinClause, JoinCondition, JoinsClause
from .group_by import GroupByField, GroupByClause
from .having import HavingCondition, HavingGroup, HavingClause
from .ordering import OrderByField, OrderByClause
from .pagination import PaginationClause

__all__ = [
    # Base models
    "BaseModel",
    
    # Enums
    "ComparisonOperator",
    "JoinType", 
    "SortDirection",
    "LogicalOperator",
    "AggregateFunction", 
    "DataSourceType",
    
    # Main request/response models
    "QueryRequest",
    "QueryObject",
    "APIResponse",
    "ErrorResponse",
    "SuccessResponse",
    "QueryResult",
    "QueryMetadata",
    "ErrorDetail",
    
    # Query component models
    "WhereCondition",
    "WhereGroup", 
    "WhereClause",
    "SelectField",
    "SelectExpression",
    "AggregateField",
    "SelectClause",
    "TableReference",
    "SubqueryReference", 
    "FromClause",
    "CteColumnSpec",
    "CteDefinition",
    "WithClause",
    "CteReference",
    "JoinClause",
    "JoinCondition",
    "JoinsClause",
    "GroupByField",
    "GroupByClause",
    "HavingCondition",
    "HavingGroup",
    "HavingClause",
    "OrderByField",
    "OrderByClause",
    "PaginationClause",
]