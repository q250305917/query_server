"""
OpenAPI配置和自定义生成器。

提供FastAPI的OpenAPI文档配置优化和自定义生成功能。
"""

import os
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from fastapi.openapi.docs import get_swagger_ui_html, get_redoc_html
from fastapi.responses import HTMLResponse

from .examples import get_openapi_examples


@dataclass
class OpenAPIConfig:
    """OpenAPI配置类。"""
    
    title: str = "Universal Query API"
    version: str = "2.0.0"
    description: str = ""
    terms_of_service: Optional[str] = None
    contact: Optional[Dict[str, str]] = None
    license_info: Optional[Dict[str, str]] = None
    
    # 服务器配置
    servers: List[Dict[str, str]] = None
    
    # 安全配置
    security_schemes: Dict[str, Dict] = None
    
    # 扩展字段
    external_docs: Optional[Dict[str, str]] = None
    
    def __post_init__(self):
        """初始化默认值。"""
        if self.description == "":
            self.description = self._get_default_description()
        
        if self.contact is None:
            self.contact = {
                "name": "Universal Query API Team",
                "url": "https://github.com/universalqueryapi/api",
                "email": "support@universalqueryapi.com"
            }
        
        if self.license_info is None:
            self.license_info = {
                "name": "MIT License",
                "url": "https://opensource.org/licenses/MIT"
            }
        
        if self.servers is None:
            self.servers = [
                {
                    "url": "http://localhost:8000",
                    "description": "Development server"
                },
                {
                    "url": "https://api.example.com",
                    "description": "Production server"
                }
            ]
        
        if self.security_schemes is None:
            self.security_schemes = {
                "APIKeyAuth": {
                    "type": "apiKey",
                    "in": "header",
                    "name": "X-API-Key",
                    "description": "API密钥认证。请在请求头中添加 X-API-Key 字段。"
                },
                "BearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "JWT",
                    "description": "JWT Bearer令牌认证（未来支持）。"
                }
            }
        
        if self.external_docs is None:
            self.external_docs = {
                "description": "Universal Query API完整文档",
                "url": "https://docs.universalqueryapi.com"
            }
    
    def _get_default_description(self) -> str:
        """获取默认的API描述。"""
        return """
# Universal Query API v2.0

**Universal Query API** 是一个强大的统一查询接口，支持多种数据库方言转换和复杂SQL构建。

## 🚀 核心特性

### 查询构建
- **结构化查询模型**: 使用JSON结构描述复杂SQL查询
- **支持复杂语法**: JOIN、子查询、CTE、窗口函数等高级特性
- **类型安全**: 基于Pydantic的强类型验证

### 方言转换  
- **多数据库支持**: MySQL、ClickHouse、PostgreSQL、SQLite等
- **智能转换**: 自动处理方言差异和函数映射
- **语法适配**: 针对不同数据库优化生成的SQL

### 三种执行模式
1. **dryRun**: 生成SQL语句，不执行查询（推荐用于验证）
2. **validate**: 验证查询有效性和语法正确性  
3. **execute**: 执行查询并返回结果（未来版本支持）

### 安全认证
- **API密钥认证**: 基于X-API-Key头的认证机制
- **权限控制**: 精细化的操作权限管理
- **请求追踪**: 每个请求的唯一ID追踪

## 📚 使用示例

### 简单查询示例
```json
{
  "query": {
    "select": {
      "fields": [
        {"field": "id"},
        {"field": "name", "alias": "user_name"}
      ]
    },
    "from_clause": {
      "source": {"table": "users", "alias": "u"}
    },
    "where": {
      "condition": {
        "field": "u.active",
        "operator": "EQ", 
        "value": true
      }
    }
  },
  "mode": "dryRun",
  "target_dialect": "mysql"
}
```

### 复杂查询示例
```json
{
  "query": {
    "select": {
      "fields": [
        {"field": "u.name"},
        {"field": "COUNT(o.id)", "alias": "order_count"}
      ]
    },
    "from_clause": {
      "source": {"table": "users", "alias": "u"}
    },
    "joins": [
      {
        "type": "LEFT",
        "target": {"table": "orders", "alias": "o"},
        "on": {
          "field": "u.id",
          "operator": "EQ",
          "value": {"field": "o.user_id"}
        }
      }
    ],
    "group_by": {
      "fields": ["u.id", "u.name"]
    },
    "having": {
      "condition": {
        "field": "COUNT(o.id)",
        "operator": "GT",
        "value": 5
      }
    }
  },
  "mode": "dryRun",
  "target_dialect": "clickhouse"
}
```

## 🔒 认证说明

所有API端点都需要有效的API密钥。请在请求头中添加：

```
X-API-Key: your-api-key-here
```

## 📊 支持的数据库方言

| 数据库 | 方言标识 | 版本支持 | 特殊功能 |
|--------|----------|----------|----------|
| MySQL | `mysql` | 8.0+ | JSON函数、CTE |
| ClickHouse | `clickhouse` | 21.0+ | 数组函数、物化视图 |
| PostgreSQL | `postgresql` | 12.0+ | 高级SQL特性 |
| SQLite | `sqlite` | 3.35+ | 轻量级部署 |
| Standard SQL | `standard` | - | 标准SQL语法 |

## 🛠️ 开发工具

- **Swagger UI**: 交互式API文档和测试界面  
- **ReDoc**: 美观的API文档展示
- **SDK生成**: 支持多语言客户端SDK生成

## ⚡ 性能特性

- **查询缓存**: 智能缓存提升响应速度
- **连接池**: 高效的数据库连接管理  
- **监控指标**: 完善的性能监控和统计
- **熔断保护**: 故障自动恢复和降级

## 📈 监控和运维

- **健康检查**: `/health` 端点监控服务状态
- **统计信息**: `/stats` 端点查看使用统计
- **配置管理**: 动态配置和验证支持
- **日志追踪**: 结构化日志和请求追踪

## 🆕 版本信息

当前版本支持的主要功能：
- ✅ 结构化查询构建
- ✅ 多数据库方言转换  
- ✅ DryRun和Validate模式
- ✅ API密钥认证
- ✅ 完整的OpenAPI文档
- 🔄 Execute模式（开发中）
- 🔄 批量查询支持（规划中）
"""


@dataclass  
class APIDocumentationConfig:
    """API文档界面配置类。"""
    
    # Swagger UI配置
    swagger_ui_parameters: Dict[str, Any] = None
    swagger_js_url: str = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"
    swagger_css_url: str = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css"
    swagger_favicon_url: str = "/static/favicon.ico"
    
    # ReDoc配置
    redoc_js_url: str = "https://cdn.jsdelivr.net/npm/redoc@2.1.3/bundles/redoc.standalone.js"
    redoc_favicon_url: str = "/static/favicon.ico"
    
    # 界面定制
    swagger_ui_dark_theme: bool = False
    custom_css: str = ""
    
    def __post_init__(self):
        """初始化默认配置。"""
        if self.swagger_ui_parameters is None:
            self.swagger_ui_parameters = {
                "deepLinking": True,
                "displayRequestDuration": True,
                "docExpansion": "list",
                "operationsSorter": "method",
                "filter": True,
                "tagsSorter": "alpha",
                "tryItOutEnabled": True,
                "persistAuthorization": True,
                "displayOperationId": False,
                "showExtensions": True,
                "showCommonExtensions": True,
                # 默认请求媒体类型
                "defaultMediaType": "application/json",
                # 响应拦截器，用于处理认证
                "requestInterceptor": """
                function(request) {
                    // 自动添加Content-Type头
                    if (!request.headers['Content-Type'] && request.method !== 'GET') {
                        request.headers['Content-Type'] = 'application/json';
                    }
                    return request;
                }
                """.strip()
            }
        
        if self.custom_css == "":
            self.custom_css = """
            /* 自定义样式 */
            .swagger-ui .topbar { display: none; }
            .swagger-ui .info { margin: 20px 0; }
            .swagger-ui .info .title { color: #1e7e34; }
            
            /* 优化代码块显示 */
            .swagger-ui .highlight-code { max-height: 400px; overflow-y: auto; }
            
            /* 美化按钮 */
            .swagger-ui .btn.execute {
                background-color: #28a745;
                border-color: #28a745;
            }
            .swagger-ui .btn.execute:hover {
                background-color: #218838;
                border-color: #1e7e34;
            }
            """


def get_openapi_tags() -> List[Dict[str, str]]:
    """
    获取OpenAPI标签定义。
    
    Returns:
        标签列表，用于API端点分组
    """
    return [
        {
            "name": "root",
            "description": "**根端点** - API基本信息和状态查询"
        },
        {
            "name": "query", 
            "description": "**查询接口** - 核心查询功能，支持dryRun、validate、execute模式"
        },
        {
            "name": "configuration",
            "description": "**配置管理** - 数据源配置、系统状态和验证功能"
        },
        {
            "name": "authentication",
            "description": "**认证管理** - API密钥生成、管理和权限控制"
        },
        {
            "name": "monitoring", 
            "description": "**监控指标** - 性能统计、健康检查和系统监控"
        },
        {
            "name": "admin",
            "description": "**管理功能** - 高级管理和运维功能（需要管理员权限）"
        }
    ]


def generate_custom_openapi(app: FastAPI, openapi_config: OpenAPIConfig) -> Dict[str, Any]:
    """
    生成自定义的OpenAPI规范。
    
    Args:
        app: FastAPI应用实例
        openapi_config: OpenAPI配置
        
    Returns:
        自定义的OpenAPI规范字典
    """
    if app.openapi_schema:
        return app.openapi_schema
    
    # 生成基础OpenAPI规范
    openapi_schema = get_openapi(
        title=openapi_config.title,
        version=openapi_config.version,
        description=openapi_config.description,
        routes=app.routes,
        servers=openapi_config.servers,
        terms_of_service=openapi_config.terms_of_service,
        contact=openapi_config.contact,
        license_info=openapi_config.license_info
    )
    
    # 添加安全配置
    if openapi_config.security_schemes:
        openapi_schema["components"] = openapi_schema.get("components", {})
        openapi_schema["components"]["securitySchemes"] = openapi_config.security_schemes
        
        # 为所有端点添加默认安全要求（除了公开端点）
        openapi_schema["security"] = [
            {"APIKeyAuth": []}
        ]
        
        # 特定端点可以覆盖安全要求
        for path, path_item in openapi_schema.get("paths", {}).items():
            if path in ["/", "/version", "/health", "/docs", "/redoc", "/openapi.json"]:
                # 公开端点不需要认证
                for method_data in path_item.values():
                    if isinstance(method_data, dict) and "security" not in method_data:
                        method_data["security"] = []
    
    # 添加标签
    openapi_schema["tags"] = get_openapi_tags()
    
    # 添加外部文档链接
    if openapi_config.external_docs:
        openapi_schema["externalDocs"] = openapi_config.external_docs
    
    # 添加自定义扩展
    openapi_schema["x-api-version"] = openapi_config.version
    openapi_schema["x-generator"] = "Universal Query API OpenAPI Generator"
    
    # 添加示例数据
    examples = get_openapi_examples()
    if "components" not in openapi_schema:
        openapi_schema["components"] = {}
    openapi_schema["components"]["examples"] = examples
    
    # 改进错误响应模式
    _enhance_error_responses(openapi_schema)
    
    # 改进模式定义
    _enhance_schema_definitions(openapi_schema)
    
    app.openapi_schema = openapi_schema
    return openapi_schema


def _enhance_error_responses(openapi_schema: Dict[str, Any]):
    """增强错误响应的文档。"""
    common_error_responses = {
        "400": {
            "description": "请求参数错误",
            "content": {
                "application/json": {
                    "example": {
                        "request_id": "req_123456789",
                        "status": "error",
                        "error": {
                            "code": "BAD_REQUEST",
                            "message": "请求参数不正确",
                            "details": {"parameter": "query", "issue": "缺少必需的查询对象"}
                        },
                        "metadata": {
                            "api_version": "2.0.0",
                            "timestamp": "2024-01-23T10:30:00Z"
                        }
                    }
                }
            }
        },
        "401": {
            "description": "认证失败",
            "content": {
                "application/json": {
                    "example": {
                        "request_id": "req_123456789", 
                        "status": "error",
                        "error": {
                            "code": "UNAUTHORIZED",
                            "message": "无效的API密钥",
                            "details": {"authentication_type": "api_key"}
                        },
                        "metadata": {
                            "api_version": "2.0.0",
                            "timestamp": "2024-01-23T10:30:00Z"
                        }
                    }
                }
            }
        },
        "403": {
            "description": "权限不足",
            "content": {
                "application/json": {
                    "example": {
                        "request_id": "req_123456789",
                        "status": "error", 
                        "error": {
                            "code": "FORBIDDEN",
                            "message": "权限不足，无法执行该操作",
                            "details": {"required_permission": "QUERY_EXECUTE"}
                        },
                        "metadata": {
                            "api_version": "2.0.0",
                            "timestamp": "2024-01-23T10:30:00Z"
                        }
                    }
                }
            }
        },
        "422": {
            "description": "数据验证错误",
            "content": {
                "application/json": {
                    "example": {
                        "request_id": "req_123456789",
                        "status": "validation_error",
                        "error": {
                            "code": "VALIDATION_ERROR",
                            "message": "查询对象验证失败",
                            "field": "query.select.fields",
                            "details": {
                                "type": "missing",
                                "input": None
                            }
                        },
                        "errors": [
                            {
                                "code": "VALIDATION_ERROR", 
                                "message": "select.fields不能为空",
                                "field": "query.select.fields"
                            }
                        ],
                        "metadata": {
                            "api_version": "2.0.0",
                            "validation_errors_count": 1
                        }
                    }
                }
            }
        },
        "500": {
            "description": "服务器内部错误",
            "content": {
                "application/json": {
                    "example": {
                        "request_id": "req_123456789",
                        "status": "error",
                        "error": {
                            "code": "INTERNAL_SERVER_ERROR",
                            "message": "服务器内部错误，请稍后重试",
                            "details": {"error_id": "err_987654321"}
                        },
                        "metadata": {
                            "api_version": "2.0.0",
                            "timestamp": "2024-01-23T10:30:00Z"
                        }
                    }
                }
            }
        }
    }
    
    # 为所有路径添加通用错误响应
    for path, path_item in openapi_schema.get("paths", {}).items():
        for method, operation in path_item.items():
            if isinstance(operation, dict) and "responses" in operation:
                # 添加通用错误响应（如果未定义）
                for error_code, error_response in common_error_responses.items():
                    if error_code not in operation["responses"]:
                        operation["responses"][error_code] = error_response


def _enhance_schema_definitions(openapi_schema: Dict[str, Any]):
    """增强模式定义的文档。"""
    components = openapi_schema.get("components", {})
    schemas = components.get("schemas", {})
    
    # 为主要模型添加示例
    model_examples = {
        "QueryRequest": {
            "summary": "简单查询请求示例",
            "value": {
                "query": {
                    "select": {
                        "fields": [
                            {"field": "id"},
                            {"field": "name", "alias": "user_name"},
                            {"field": "email"}
                        ]
                    },
                    "from_clause": {
                        "source": {"table": "users", "alias": "u"}
                    },
                    "where": {
                        "condition": {
                            "field": "u.active",
                            "operator": "EQ",
                            "value": True
                        }
                    },
                    "order_by": {
                        "fields": [
                            {"field": "u.name", "direction": "ASC"}
                        ]
                    },
                    "limit": 10
                },
                "mode": "dryRun",
                "target_dialect": "mysql",
                "options": {
                    "optimize": True,
                    "validate_syntax": True
                }
            }
        }
    }
    
    # 将示例添加到模式定义中
    for model_name, example in model_examples.items():
        if model_name in schemas:
            schemas[model_name]["example"] = example["value"]


def setup_openapi_docs(
    app: FastAPI,
    openapi_config: Optional[OpenAPIConfig] = None,
    docs_config: Optional[APIDocumentationConfig] = None
) -> None:
    """
    设置OpenAPI文档配置。
    
    Args:
        app: FastAPI应用实例
        openapi_config: OpenAPI配置
        docs_config: 文档界面配置
    """
    if openapi_config is None:
        openapi_config = OpenAPIConfig()
    
    if docs_config is None:
        docs_config = APIDocumentationConfig()
    
    # 设置自定义OpenAPI生成器
    def custom_openapi():
        return generate_custom_openapi(app, openapi_config)
    
    app.openapi = custom_openapi
    
    # 自定义Swagger UI
    @app.get("/docs", include_in_schema=False)
    async def custom_swagger_ui_html():
        return get_swagger_ui_html(
            openapi_url=app.openapi_url,
            title=f"{openapi_config.title} - API文档",
            swagger_js_url=docs_config.swagger_js_url,
            swagger_css_url=docs_config.swagger_css_url,
            swagger_favicon_url=docs_config.swagger_favicon_url,
            swagger_ui_parameters=docs_config.swagger_ui_parameters,
            init_oauth={
                "clientId": "swagger-ui",
                "clientSecret": "",
                "realm": "swagger-ui-realm",
                "appName": "Universal Query API",
                "scopeSeparator": " ",
                "additionalQueryStringParams": {}
            }
        )
    
    # 自定义ReDoc
    @app.get("/redoc", include_in_schema=False)
    async def custom_redoc_html():
        return get_redoc_html(
            openapi_url=app.openapi_url,
            title=f"{openapi_config.title} - API文档",
            redoc_js_url=docs_config.redoc_js_url,
            redoc_favicon_url=docs_config.redoc_favicon_url,
        )
    
    # 添加自定义CSS样式端点
    if docs_config.custom_css:
        @app.get("/static/custom.css", include_in_schema=False)
        async def custom_css():
            return HTMLResponse(
                content=docs_config.custom_css,
                media_type="text/css"
            )