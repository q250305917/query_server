#!/usr/bin/env python3
"""
Generate JSON schemas for Universal Query API models.

This script generates comprehensive JSON schemas for all API models,
including request and response schemas that can be used for validation
and documentation.
"""

import json
from pathlib import Path
from typing import Dict, Any

from query_api.models import (
    QueryRequest,
    QueryObject,
    APIResponse,
    QueryResult,
    ErrorResponse,
    SuccessResponse,
    SelectClause,
    FromClause,
    WhereClause,
    JoinsClause,
    OrderByClause,
    PaginationClause,
)


def generate_model_schema(model_class, title: str = None) -> Dict[str, Any]:
    """
    Generate JSON schema for a Pydantic model.
    
    Args:
        model_class: Pydantic model class
        title: Optional title override
    
    Returns:
        JSON schema dictionary
    """
    schema = model_class.model_json_schema()
    
    if title:
        schema["title"] = title
    
    # Add schema metadata
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["additionalProperties"] = False
    
    return schema


def main():
    """Generate all model schemas."""
    
    # Create schemas directory
    schemas_dir = Path("docs/schemas")
    schemas_dir.mkdir(exist_ok=True)
    
    # Generate schemas for main models
    schemas = {
        "query-request": generate_model_schema(
            QueryRequest, 
            "Universal Query API Request"
        ),
        "query-object": generate_model_schema(
            QueryObject,
            "Query Definition Object"
        ),
        "api-response": generate_model_schema(
            APIResponse,
            "Universal Query API Response"
        ),
        "query-result": generate_model_schema(
            QueryResult,
            "Query Execution Result"
        ),
        "error-response": generate_model_schema(
            ErrorResponse,
            "API Error Response"
        ),
    }
    
    # Generate schemas for query components
    component_schemas = {
        "select-clause": generate_model_schema(
            SelectClause,
            "SELECT Clause Definition"
        ),
        "from-clause": generate_model_schema(
            FromClause,
            "FROM Clause Definition"  
        ),
        "where-clause": generate_model_schema(
            WhereClause,
            "WHERE Clause Definition"
        ),
        "joins-clause": generate_model_schema(
            JoinsClause,
            "JOIN Clauses Definition"
        ),
        "order-by-clause": generate_model_schema(
            OrderByClause,
            "ORDER BY Clause Definition"
        ),
        "pagination-clause": generate_model_schema(
            PaginationClause,
            "Pagination (LIMIT/OFFSET) Definition"
        ),
    }
    
    # Save individual schema files
    for name, schema in {**schemas, **component_schemas}.items():
        schema_file = schemas_dir / f"{name}.json"
        with open(schema_file, 'w', encoding='utf-8') as f:
            json.dump(schema, f, indent=2, ensure_ascii=False)
        print(f"Generated {schema_file}")
    
    # Create combined schema file
    combined_schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://api.universal-query.com/schemas/v1",
        "title": "Universal Query API Schema Collection",
        "description": "Complete schema collection for Universal Query API v2.0",
        "type": "object",
        "definitions": {
            **schemas,
            **component_schemas
        }
    }
    
    combined_file = schemas_dir / "combined-schemas.json"
    with open(combined_file, 'w', encoding='utf-8') as f:
        json.dump(combined_schema, f, indent=2, ensure_ascii=False)
    print(f"Generated combined schema: {combined_file}")
    
    # Generate OpenAPI-compatible schema summary
    openapi_summary = {
        "openapi": "3.0.3",
        "info": {
            "title": "Universal Query API",
            "version": "2.0.0",
            "description": "A powerful data query middleware system"
        },
        "components": {
            "schemas": {}
        }
    }
    
    # Add main schemas to OpenAPI format
    for name, schema in schemas.items():
        # Remove $schema field for OpenAPI compatibility
        openapi_schema = {k: v for k, v in schema.items() if k != "$schema"}
        openapi_summary["components"]["schemas"][name.title().replace('-', '')] = openapi_schema
    
    openapi_file = schemas_dir / "openapi-schemas.json"
    with open(openapi_file, 'w', encoding='utf-8') as f:
        json.dump(openapi_summary, f, indent=2, ensure_ascii=False)
    print(f"Generated OpenAPI schema: {openapi_file}")
    
    print(f"\n✅ Generated {len(schemas) + len(component_schemas)} schemas")
    print(f"📁 Schema files saved to: {schemas_dir.absolute()}")


if __name__ == "__main__":
    main()