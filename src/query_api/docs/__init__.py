"""
API文档生成和配置模块。

提供OpenAPI文档生成、自定义配置和示例数据。
"""

from .openapi_config import (
    generate_custom_openapi,
    setup_openapi_docs,
    get_openapi_tags,
    OpenAPIConfig,
    APIDocumentationConfig
)
from .examples import (
    QueryExamples,
    ResponseExamples,
    ErrorExamples,
    get_request_examples,
    get_response_examples,
    get_openapi_examples
)

__all__ = [
    "generate_custom_openapi",
    "setup_openapi_docs", 
    "get_openapi_tags",
    "OpenAPIConfig",
    "APIDocumentationConfig",
    "QueryExamples",
    "ResponseExamples",
    "ErrorExamples",
    "get_request_examples",
    "get_response_examples",
    "get_openapi_examples"
]