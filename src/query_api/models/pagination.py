"""
Pagination models (LIMIT/OFFSET) for query building
"""

from typing import Optional
from pydantic import Field, field_validator

from .base import BaseModel


class PaginationClause(BaseModel):
    """
    Represents LIMIT and OFFSET clauses for query pagination.
    
    Examples:
        - LIMIT 10
        - LIMIT 20 OFFSET 40  
        - LIMIT 100 (first 100 records)
    """
    
    limit: Optional[int] = Field(
        None,
        ge=1,
        le=100000,
        description="Maximum number of rows to return",
        examples=[10, 100, 1000]
    )
    
    offset: Optional[int] = Field(
        None,
        ge=0,
        description="Number of rows to skip before starting to return rows",
        examples=[0, 20, 100]
    )
    
    @field_validator('limit')
    @classmethod
    def validate_limit(cls, v: Optional[int]) -> Optional[int]:
        """Validate limit value."""
        if v is not None:
            if v <= 0:
                raise ValueError("LIMIT must be greater than 0")
            if v > 100000:
                raise ValueError("LIMIT cannot exceed 100,000 rows")
        return v
    
    @field_validator('offset')
    @classmethod  
    def validate_offset(cls, v: Optional[int]) -> Optional[int]:
        """Validate offset value."""
        if v is not None and v < 0:
            raise ValueError("OFFSET must be greater than or equal to 0")
        return v
    
    def has_pagination(self) -> bool:
        """
        Check if pagination is enabled.
        
        Returns:
            True if either LIMIT or OFFSET is specified
        """
        return self.limit is not None or self.offset is not None
    
    def get_page_info(self, page_size: Optional[int] = None) -> dict:
        """
        Get page information based on limit/offset.
        
        Args:
            page_size: Override page size for calculation
            
        Returns:
            Dictionary with page information
        """
        effective_limit = page_size or self.limit
        effective_offset = self.offset or 0
        
        if effective_limit is None:
            return {
                "page": None,
                "page_size": None,
                "offset": effective_offset
            }
        
        page_number = (effective_offset // effective_limit) + 1
        
        return {
            "page": page_number,
            "page_size": effective_limit,
            "offset": effective_offset
        }
    
    @classmethod
    def from_page(cls, page: int, page_size: int) -> "PaginationClause":
        """
        Create pagination from page number and size.
        
        Args:
            page: Page number (1-based)
            page_size: Number of items per page
            
        Returns:
            PaginationClause instance
        """
        if page < 1:
            raise ValueError("Page number must be >= 1")
        if page_size < 1:
            raise ValueError("Page size must be >= 1")
        
        offset = (page - 1) * page_size
        
        return cls(limit=page_size, offset=offset)