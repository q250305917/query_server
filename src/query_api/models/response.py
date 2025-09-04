"""
API response models for Universal Query API
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, Generic, TypeVar, Union, Literal
from pydantic import Field, field_validator

from .base import BaseModel

# Generic type for response data
DataType = TypeVar('DataType')


class QueryMetadata(BaseModel):
    """
    Metadata about query execution.
    
    Contains information about query performance, data characteristics,
    and execution environment.
    """
    
    execution_time_ms: float = Field(
        ...,
        ge=0,
        description="Query execution time in milliseconds",
        examples=[156.7, 2341.2, 89.1]
    )
    
    rows_returned: int = Field(
        ...,
        ge=0,
        description="Number of rows returned by the query",
        examples=[0, 45, 1000]
    )
    
    rows_examined: Optional[int] = Field(
        None,
        ge=0,
        description="Number of rows examined during query execution"
    )
    
    bytes_processed: Optional[int] = Field(
        None,
        ge=0,
        description="Total bytes processed during query execution"
    )
    
    cache_hit: bool = Field(
        False,
        description="Whether the result was served from cache"
    )
    
    data_source: str = Field(
        ...,
        description="Data source that executed the query",
        examples=["clickhouse_main", "mysql_analytics", "doris_warehouse"]
    )
    
    query_id: Optional[str] = Field(
        None,
        description="Unique identifier for the query execution"
    )
    
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when the query was executed"
    )


class ErrorDetail(BaseModel):
    """
    Detailed error information for API responses.
    
    Provides structured error information that clients can programmatically handle.
    """
    
    error_code: str = Field(
        ...,
        description="Machine-readable error code",
        examples=["INVALID_QUERY", "CONNECTION_FAILED", "TIMEOUT"]
    )
    
    message: str = Field(
        ...,
        description="Human-readable error message",
        examples=[
            "Invalid SQL syntax in WHERE clause",
            "Connection to database failed",
            "Query execution timed out after 30 seconds"
        ]
    )
    
    details: Optional[Dict[str, Any]] = Field(
        None,
        description="Additional error details and context",
        examples=[
            {"line": 1, "column": 15, "expected": "field name"},
            {"timeout_seconds": 30, "query_complexity": "high"}
        ]
    )
    
    field: Optional[str] = Field(
        None,
        description="Field name that caused validation error (for validation errors)",
        examples=["query.select", "dataSource", "query.where.conditions[0].value"]
    )


class APIResponse(BaseModel, Generic[DataType]):
    """
    Standard API response wrapper for all endpoints.
    
    Provides consistent response structure with data, metadata, and error handling.
    """
    
    success: bool = Field(
        ...,
        description="Whether the request was successful"
    )
    
    data: Optional[DataType] = Field(
        None,
        description="Response data (null for error responses)"
    )
    
    meta: Optional[QueryMetadata] = Field(
        None,
        description="Query execution metadata (for query responses)"
    )
    
    error: Optional[ErrorDetail] = Field(
        None,
        description="Error information (null for successful responses)"
    )
    
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Response timestamp"
    )
    
    request_id: Optional[str] = Field(
        None,
        description="Unique request identifier for tracing"
    )
    
    # Note: Cross-field validation moved to model_validator for Pydantic v2 compatibility


class QueryResult(BaseModel):
    """
    Result data for successful query execution.
    
    Contains the actual query results along with column information.
    """
    
    columns: List[str] = Field(
        ...,
        description="Column names in the result set",
        examples=[["id", "name", "email"], ["count", "category", "total_sales"]]
    )
    
    rows: List[List[Any]] = Field(
        ...,
        description="Result rows as arrays of values",
        examples=[
            [[1, "John Doe", "john@example.com"], [2, "Jane Smith", "jane@example.com"]],
            [[150, "electronics", 75000.50], [89, "books", 12450.25]]
        ]
    )
    
    row_count: int = Field(
        ...,
        ge=0,
        description="Number of rows in the result"
    )
    
    # Note: Cross-field validation moved to model_validator for Pydantic v2 compatibility
    
    def to_dict_rows(self) -> List[Dict[str, Any]]:
        """
        Convert row arrays to dictionary format.
        
        Returns:
            List of dictionaries with column names as keys
        """
        return [
            dict(zip(self.columns, row))
            for row in self.rows
        ]


class ErrorResponse(APIResponse[None]):
    """
    Specialized error response model.
    
    Convenience class for error responses with proper typing.
    """
    
    success: Literal[False] = Field(False)
    data: Literal[None] = Field(None)
    error: ErrorDetail = Field(...)
    
    @classmethod
    def create(
        cls,
        error_code: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
        field: Optional[str] = None,
        request_id: Optional[str] = None
    ) -> "ErrorResponse":
        """
        Create an error response.
        
        Args:
            error_code: Machine-readable error code
            message: Human-readable error message
            details: Additional error details
            field: Field that caused the error (for validation errors)
            request_id: Request identifier for tracing
            
        Returns:
            ErrorResponse instance
        """
        error_detail = ErrorDetail(
            error_code=error_code,
            message=message,
            details=details,
            field=field
        )
        
        return cls(
            error=error_detail,
            request_id=request_id
        )


class SuccessResponse(APIResponse[DataType], Generic[DataType]):
    """
    Specialized success response model.
    
    Convenience class for successful responses with proper typing.
    """
    
    success: Literal[True] = Field(True)
    error: Literal[None] = Field(None)
    data: DataType = Field(...)
    
    @classmethod
    def create(
        cls,
        data: DataType,
        meta: Optional[QueryMetadata] = None,
        request_id: Optional[str] = None
    ) -> "SuccessResponse[DataType]":
        """
        Create a success response.
        
        Args:
            data: Response data
            meta: Query metadata (for query responses)
            request_id: Request identifier for tracing
            
        Returns:
            SuccessResponse instance
        """
        return cls(
            data=data,
            meta=meta,
            request_id=request_id
        )


# Type aliases for common response types
QueryResponse = APIResponse[QueryResult]
ListResponse = APIResponse[List[Any]]
DictResponse = APIResponse[Dict[str, Any]]