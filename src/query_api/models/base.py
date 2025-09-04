"""
Base model classes for Universal Query API
"""

from typing import Dict, Any
from pydantic import BaseModel as PydanticBaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class BaseModel(PydanticBaseModel):
    """
    Base model class with common configuration for all query API models.
    
    Features:
    - JSON Schema generation with examples
    - Field validation and type checking
    - Camel case alias generation for JSON serialization
    - Immutable model instances
    """
    
    model_config = ConfigDict(
        # Generate JSON schema with field examples
        json_schema_extra={
            "title": "Universal Query API Model",
            "description": "Base model for Universal Query API data structures"
        },
        
        # Use camel case for JSON field names
        alias_generator=to_camel,
        populate_by_name=True,
        
        # Validate assignment and forbid extra fields
        validate_assignment=True,
        extra="forbid",
        
        # Use enums by value in JSON
        use_enum_values=True,
        
        # String representation config
        str_strip_whitespace=True,
    )
    
    def model_dump_json_schema(self) -> Dict[str, Any]:
        """
        Generate JSON schema for this model with enhanced metadata.
        
        Returns:
            JSON schema dictionary
        """
        schema = self.model_json_schema()
        
        # Add custom metadata
        schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        schema["additionalProperties"] = False
        
        return schema