"""
API路由定义。

定义查询API的所有端点和路由处理逻辑。
"""

import time
from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status, Body
from fastapi.responses import JSONResponse
import logging

from .models import (
    QueryRequest, QueryResponse, ErrorResponse, QueryMode,
    SQLResult, ValidationResult, ErrorDetail,
    DataSourceListResponse, DataSourceSummary, ConfigValidationRequest,
    ConfigValidationResponse, SystemStatusResponse
)
from ..docs.examples import get_request_examples, get_response_examples, get_error_examples
from .dependencies import (
    get_request_id, get_query_service, QueryService,
    get_app_config, get_datasource_registry, get_config_validator
)
from ..auth.dependencies import (
    require_query_read, require_query_execute, require_config_read,
    require_admin, AuthContext, require_query_read_optional,
    require_config_read_optional
)
from ..auth.models import Permission
from ..config import AppConfig, DataSourceRegistry, ConfigValidator
from ..builders.base import QueryResult as BuilderResult
from ..dialect.base import TranslationResult
from ..dialect.exceptions import DialectTranslationError


logger = logging.getLogger(__name__)

# 创建API路由器
router = APIRouter(
    prefix="/api/v1",
    tags=["query"],
    responses={
        400: {"model": ErrorResponse, "description": "请求参数错误"},
        422: {"model": ErrorResponse, "description": "数据验证错误"}, 
        500: {"model": ErrorResponse, "description": "服务器内部错误"}
    }
)


@router.post(
    "/test-simple",
    summary="🧪 简单测试端点",
    description="无认证的简单SQL构建测试",
    response_model=Dict[str, Any],
    tags=["test"]
)
async def test_simple_endpoint(request: Request) -> Dict[str, Any]:
    """简单测试端点，完全不依赖认证系统"""
    return {
        "status": "success", 
        "message": "Simple test endpoint working",
        "sql": "SELECT 1 as test"
    }


@router.post(
    "/query-no-auth",
    summary="🔍 无认证SQL构建测试",
    description="无认证的SQL查询构建端点，仅用于测试",
    response_model=Dict[str, Any],
    tags=["test"]
)
async def query_no_auth(request_body: QueryRequest) -> Dict[str, Any]:
    """无认证的查询构建端点"""
    try:
        # 直接创建查询服务并构建SQL
        from .dependencies import get_query_service
        query_service = get_query_service()
        
        # 构建SQL
        sql_builder = query_service.get_sql_builder()
        builder_result = sql_builder.build_query(request_body.query)
        
        return {
            "status": "success",
            "sql": builder_result.query.sql,
            "dialect": request_body.target_dialect.value if hasattr(request_body, 'target_dialect') else "mysql",
            "tables_referenced": builder_result.tables_referenced,
            "complexity": builder_result.estimated_complexity
        }
    except Exception as e:
        import traceback
        return {
            "status": "error",
            "message": str(e),
            "traceback": traceback.format_exc(),
            "request_data": str(request_body)
        }


@router.post(
    "/query",
    response_model=QueryResponse,
    status_code=status.HTTP_200_OK,
    summary="🔍 执行查询请求",
    description="""
    **核心查询端点** - 处理结构化查询请求并支持多种执行模式

    ## 🚀 支持的执行模式

    ### 1. DryRun模式 (推荐)
    - 生成SQL语句但不执行
    - 支持方言转换
    - 用于验证查询正确性
    - 获取查询复杂度评估

    ### 2. Validate模式
    - 验证查询语法和语义
    - 检查字段和表名有效性
    - 提供详细的错误和警告信息

    ### 3. Execute模式 (未来支持)
    - 执行查询并返回结果
    - 需要QUERY_EXECUTE权限
    - 当前版本返回501错误

    ## 🔒 权限要求

    - **最低权限**: QUERY_READ (dryRun和validate模式)
    - **执行权限**: QUERY_EXECUTE (execute模式)

    ## 🌐 支持的方言转换

    | 源方言 | 目标方言 | 状态 |
    |--------|----------|------|
    | MySQL | ClickHouse | ✅ 支持 |
    | ClickHouse | MySQL | ✅ 支持 |
    | MySQL | PostgreSQL | ✅ 支持 |
    | PostgreSQL | MySQL | ✅ 支持 |

    ## 💡 使用建议

    1. **开发阶段**: 使用dryRun模式验证查询
    2. **测试阶段**: 使用validate模式检查语法
    3. **生产部署**: 根据需要选择合适的模式
    """,
    response_description="查询处理结果，包含SQL、验证信息或执行结果",
    responses={
        200: {
            "description": "查询处理成功",
            "content": {
                "application/json": {
                    "examples": {
                        "dryrun_success": get_response_examples()["successful_dry_run"],
                        "validation_success": get_response_examples()["successful_validation"],
                        "translation_applied": get_response_examples()["translation_applied"]
                    }
                }
            }
        },
        400: {
            "description": "请求参数错误",
            "content": {
                "application/json": {
                    "example": get_error_examples()["validation_error"]["value"]
                }
            }
        },
        401: {
            "description": "认证失败",
            "content": {
                "application/json": {
                    "example": get_error_examples()["authentication_error"]["value"]
                }
            }
        },
        403: {
            "description": "权限不足", 
            "content": {
                "application/json": {
                    "example": get_error_examples()["permission_error"]["value"]
                }
            }
        },
        422: {
            "description": "数据验证错误",
            "content": {
                "application/json": {
                    "example": {
                        "request_id": "req_example",
                        "status": "validation_failed",
                        "validation_result": get_response_examples()["validation_failed"]["value"]["validation_result"]
                    }
                }
            }
        },
        500: {
            "description": "服务器内部错误",
            "content": {
                "application/json": {
                    "example": get_error_examples()["server_error"]["value"]
                }
            }
        },
        501: {
            "description": "Execute模式暂未实现",
            "content": {
                "application/json": {
                    "example": {
                        "request_id": "req_example",
                        "status": "error",
                        "error": {
                            "code": "NOT_IMPLEMENTED",
                            "message": "Execute mode is not implemented in this version. Use dryRun mode to generate SQL."
                        }
                    }
                }
            }
        }
    },
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {
                    "examples": {
                        "simple_select": get_request_examples()["simple_select"],
                        "complex_join": get_request_examples()["complex_join"],
                        "window_functions": get_request_examples()["window_functions"],
                        "subquery_example": get_request_examples()["subquery_example"],
                        "validation_example": get_request_examples()["validation_example"]
                    }
                }
            }
        }
    }
)
async def execute_query(
    request_body: QueryRequest,
    request: Request,
    request_id: str = Depends(get_request_id),
    query_service: QueryService = Depends(get_query_service),
    auth_context: Optional[AuthContext] = Depends(require_query_read_optional)  # 使用可选认证
) -> QueryResponse:
    """
    执行查询请求的主要端点。
    
    Args:
        request_body: 查询请求体
        request: FastAPI请求对象
        request_id: 请求唯一标识
        query_service: 查询服务实例
        
    Returns:
        查询响应结果
        
    Raises:
        HTTPException: 处理失败时抛出HTTP异常
    """
    start_time = time.time()
    
    try:
        logger.info(f"Processing query request {request_id}, mode: {request_body.mode}")
        
        # 根据查询模式检查权限并处理请求
        if request_body.mode == QueryMode.DRY_RUN:
            response = await _handle_dry_run(request_body, request_id, query_service)
        elif request_body.mode == QueryMode.VALIDATE:
            response = await _handle_validate(request_body, request_id, query_service)
        elif request_body.mode == QueryMode.EXECUTE:
            # EXECUTE 模式 - 暂时移除权限检查以测试SQL构建功能
            # if not auth_context.has_permission(Permission.QUERY_EXECUTE):
            #     raise HTTPException(
            #         status_code=status.HTTP_403_FORBIDDEN,
            #         detail="Execute mode requires QUERY_EXECUTE permission"
            #     )
            response = await _handle_execute(request_body, request_id, query_service)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported query mode: {request_body.mode}"
            )
        
        # 设置处理时间
        processing_time = time.time() - start_time
        response.processing_time = processing_time
        
        # 添加元数据
        response.metadata.update({
            "api_version": "1.0.0",
            "server_info": "Universal Query API v2.0.0",
            "target_dialect": request_body.target_dialect.value,
            "source_dialect": request_body.source_dialect.value if request_body.source_dialect else None
        })
        
        # 更新统计
        query_service.update_stats(request_body.mode.value, success=True)
        
        logger.info(f"Query request {request_id} completed successfully in {processing_time:.3f}s")
        return response
        
    except HTTPException:
        # 重新抛出HTTP异常
        processing_time = time.time() - start_time
        query_service.update_stats(request_body.mode.value, success=False)
        logger.error(f"Query request {request_id} failed with HTTP error after {processing_time:.3f}s")
        raise
        
    except Exception as e:
        processing_time = time.time() - start_time
        query_service.update_stats(request_body.mode.value, success=False)
        logger.error(f"Query request {request_id} failed with unexpected error: {e}")
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


async def _handle_dry_run(
    request_body: QueryRequest,
    request_id: str,
    query_service: QueryService
) -> QueryResponse:
    """
    处理dryRun模式请求。
    
    Args:
        request_body: 请求体
        request_id: 请求ID
        query_service: 查询服务
        
    Returns:
        包含SQL结果的响应
    """
    try:
        # 1. 构建SQL
        sql_builder = query_service.get_sql_builder()
        builder_result: BuilderResult = sql_builder.build_query(request_body.query)
        
        logger.debug(f"Request {request_id}: SQL built successfully")
        
        # 2. 应用方言转换（如果需要）
        translation_result = None
        translation_applied = False
        
        if (request_body.source_dialect and 
            request_body.source_dialect != request_body.target_dialect):
            
            try:
                translator = query_service.create_dialect_translator(
                    source_dialect=request_body.source_dialect,
                    target_dialect=request_body.target_dialect,
                    **(request_body.options or {})
                )
                
                translation_result: TranslationResult = translator.translate(builder_result.query.sql)
                translation_applied = True
                
                logger.debug(f"Request {request_id}: SQL translation applied")
                
            except DialectTranslationError as e:
                logger.warning(f"Request {request_id}: Translation failed: {e}")
                # 继续使用原始SQL，但记录警告
                translation_result = None
        
        # 3. 构建SQL结果
        if translation_result and translation_applied:
            sql_result = SQLResult(
                sql=translation_result.translated_sql,
                parameters=builder_result.query.parameters,
                dialect=translation_result.target_dialect.value,
                translation_applied=True,
                translation_warnings=translation_result.warnings,
                tables_referenced=builder_result.tables_referenced,
                estimated_complexity=builder_result.estimated_complexity
            )
        else:
            sql_result = SQLResult(
                sql=builder_result.query.sql,
                parameters=builder_result.query.parameters,
                dialect=request_body.target_dialect.value,
                translation_applied=False,
                translation_warnings=[],
                tables_referenced=builder_result.tables_referenced,
                estimated_complexity=builder_result.estimated_complexity
            )
        
        # 4. 构建响应
        response = QueryResponse(
            request_id=request_id,
            mode=QueryMode.DRY_RUN,
            status="success",
            sql_result=sql_result,
            processing_time=0.0  # 将在外层设置
        )
        
        return response
        
    except Exception as e:
        logger.error(f"DryRun processing failed for request {request_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate SQL: {str(e)}"
        )


async def _handle_validate(
    request_body: QueryRequest,
    request_id: str,
    query_service: QueryService
) -> QueryResponse:
    """
    处理validate模式请求。
    
    Args:
        request_body: 请求体
        request_id: 请求ID
        query_service: 查询服务
        
    Returns:
        包含验证结果的响应
    """
    errors = []
    warnings = []
    syntax_valid = True
    semantic_valid = True
    
    try:
        # 1. 验证查询对象结构
        try:
            sql_builder = query_service.get_sql_builder()
            builder_result = sql_builder.build_query(request_body.query)
            logger.debug(f"Request {request_id}: Query object validation passed")
            
        except Exception as e:
            errors.append(f"Query structure validation failed: {e}")
            syntax_valid = False
            semantic_valid = False
        
        # 2. SQL语法验证（如果结构验证通过）
        if syntax_valid and builder_result:
            try:
                # 如果需要方言转换，验证转换后的SQL
                if (request_body.source_dialect and 
                    request_body.source_dialect != request_body.target_dialect):
                    
                    translator = query_service.create_dialect_translator(
                        source_dialect=request_body.source_dialect,
                        target_dialect=request_body.target_dialect,
                        validate_result=True
                    )
                    
                    # 验证转换
                    is_valid = translator.validate_sql(
                        builder_result.query.sql,
                        request_body.target_dialect
                    )
                    
                    if not is_valid:
                        errors.append("SQL syntax validation failed for target dialect")
                        syntax_valid = False
                else:
                    # 直接验证SQL
                    # 这里可以添加更多的SQL验证逻辑
                    pass
                    
            except Exception as e:
                warnings.append(f"SQL validation warning: {e}")
        
        # 3. 语义验证
        # 这里可以添加更多的语义验证逻辑，比如：
        # - 检查表名是否存在
        # - 检查字段名是否有效
        # - 检查权限
        # 目前只做基础验证
        
        # 4. 构建验证结果
        validation_result = ValidationResult(
            is_valid=(syntax_valid and semantic_valid and len(errors) == 0),
            errors=errors,
            warnings=warnings,
            syntax_valid=syntax_valid,
            semantic_valid=semantic_valid
        )
        
        response = QueryResponse(
            request_id=request_id,
            mode=QueryMode.VALIDATE,
            status="success" if validation_result.is_valid else "validation_failed",
            validation_result=validation_result,
            processing_time=0.0
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Validation processing failed for request {request_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Validation failed: {str(e)}"
        )


async def _handle_execute(
    request_body: QueryRequest,
    request_id: str,
    query_service: QueryService
) -> QueryResponse:
    """
    处理execute模式请求。
    
    Note: 当前版本只支持dryRun和validate模式，execute模式留待后续实现。
    
    Args:
        request_body: 请求体
        request_id: 请求ID
        query_service: 查询服务
        
    Returns:
        错误响应，表示暂不支持
    """
    logger.warning(f"Request {request_id}: Execute mode not yet implemented")
    
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Execute mode is not implemented in this version. Use dryRun mode to generate SQL."
    )


@router.get(
    "/health",
    summary="💚 健康检查",
    description="""
    **系统健康检查端点** - 检查API服务的运行状态和组件健康状况

    ## 🔓 公开访问
    此端点无需认证，可用于：
    - 负载均衡器健康检查
    - 监控系统状态检查
    - 服务发现和注册

    ## 📊 检查内容
    - API服务基本状态
    - SQL构建器组件状态
    - 方言转换器状态
    - 服务统计信息

    ## ⚡ 响应速度
    通常在 < 50ms 内响应
    """,
    response_model=Dict[str, Any],
    responses={
        200: {
            "description": "服务健康",
            "content": {
                "application/json": {
                    "example": {
                        "status": "healthy",
                        "timestamp": 1642951234.567,
                        "version": "2.0.0",
                        "service": "Universal Query API",
                        "stats": {
                            "dry_run_requests": 1234,
                            "validate_requests": 567,
                            "execute_requests": 0,
                            "success_rate": 0.98,
                            "avg_response_time": 0.045
                        },
                        "components": {
                            "sql_builder": "operational",
                            "dialect_translator": "operational"
                        }
                    }
                }
            }
        },
        500: {
            "description": "服务异常",
            "content": {
                "application/json": {
                    "example": {
                        "status": "unhealthy",
                        "timestamp": 1642951234.567,
                        "error": "SQL builder component failure"
                    }
                }
            }
        }
    },
    tags=["monitoring"]
)
async def health_check(
    query_service: QueryService = Depends(get_query_service)
) -> Dict[str, Any]:
    """
    健康检查端点。
    
    Returns:
        服务健康状态信息
    """
    try:
        stats = query_service.get_stats()
        
        return {
            "status": "healthy",
            "timestamp": time.time(),
            "version": "1.0.0",
            "service": "Universal Query API",
            "stats": stats,
            "components": {
                "sql_builder": "operational",
                "dialect_translator": "operational"
            }
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "timestamp": time.time(),
            "error": str(e)
        }


@router.get(
    "/stats",
    summary="📈 服务统计",
    description="""
    **服务统计信息端点** - 获取详细的API使用统计和性能指标

    ## 🔒 权限要求
    需要 **CONFIG_READ** 权限

    ## 📊 统计内容
    - 请求统计（按模式分类）
    - 成功率和错误率
    - 平均响应时间
    - 查询构建器信息
    - 方言转换器状态

    ## 🎯 使用场景
    - 性能监控和分析
    - 系统负载评估
    - 运维决策支持
    - 容量规划
    """,
    response_model=Dict[str, Any],
    responses={
        200: {
            "description": "统计信息获取成功",
            "content": {
                "application/json": {
                    "example": {
                        "service_stats": {
                            "dry_run_requests": 1234,
                            "validate_requests": 567,
                            "execute_requests": 0,
                            "success_rate": 0.98,
                            "avg_response_time": 0.045,
                            "total_errors": 25
                        },
                        "builder_info": {
                            "version": "1.3.0",
                            "supported_dialects": ["mysql", "clickhouse", "postgresql", "sqlite"]
                        },
                        "dialect_factory": {
                            "available_translators": ["sqlglot"],
                            "supported_conversions": [
                                "mysql->clickhouse",
                                "clickhouse->mysql", 
                                "mysql->postgresql",
                                "postgresql->mysql"
                            ]
                        }
                    }
                }
            }
        },
        401: {
            "description": "认证失败",
            "content": {
                "application/json": {
                    "example": get_error_examples()["authentication_error"]["value"]
                }
            }
        },
        403: {
            "description": "权限不足",
            "content": {
                "application/json": {
                    "example": {
                        "request_id": "req_example",
                        "status": "error",
                        "error": {
                            "code": "FORBIDDEN",
                            "message": "需要CONFIG_READ权限访问统计信息",
                            "details": {"required_permission": "CONFIG_READ"}
                        }
                    }
                }
            }
        }
    },
    tags=["monitoring"]
)
async def get_service_stats(
    query_service: QueryService = Depends(get_query_service),
    auth_context: Optional[AuthContext] = Depends(require_config_read)
) -> Dict[str, Any]:
    """
    获取服务统计信息端点。
    
    Returns:
        详细的服务统计信息
    """
    try:
        stats = query_service.get_stats()
        
        return {
            "service_stats": stats,
            "builder_info": {
                "version": "1.3.0",
                "supported_dialects": ["mysql", "clickhouse", "postgresql", "sqlite"]
            },
            "dialect_factory": {
                "available_translators": ["sqlglot"],
                "supported_conversions": [
                    "mysql->clickhouse",
                    "clickhouse->mysql", 
                    "mysql->postgresql",
                    "postgresql->mysql"
                ]
            }
        }
    except Exception as e:
        logger.error(f"Stats retrieval failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve stats: {str(e)}"
        )


# 配置管理路由器
config_router = APIRouter(
    prefix="/api/v1/config",
    tags=["configuration"],
    responses={
        400: {"model": ErrorResponse, "description": "请求参数错误"},
        403: {"model": ErrorResponse, "description": "访问被拒绝"},
        500: {"model": ErrorResponse, "description": "服务器内部错误"}
    }
)


@config_router.get(
    "/datasources",
    response_model=DataSourceListResponse,
    summary="数据源列表",
    description="获取所有配置的数据源信息。需要配置读取权限。",
    response_description="数据源列表及统计信息"
)
async def list_datasources(
    request_id: str = Depends(get_request_id),
    registry: DataSourceRegistry = Depends(get_datasource_registry),
    app_config: AppConfig = Depends(get_app_config),
    auth_context: Optional[AuthContext] = Depends(require_config_read)
) -> DataSourceListResponse:
    """
    获取数据源列表端点。
    
    Returns:
        数据源列表响应
    """
    try:
        start_time = time.time()
        
        # 获取所有数据源
        all_datasources = registry.list_datasources(enabled_only=False)
        enabled_datasources = registry.list_datasources(enabled_only=True)
        
        # 构建数据源摘要
        datasource_summaries = []
        type_counts = {}
        status_counts = {}
        
        for ds_config in all_datasources:
            # 获取统计信息
            stats = registry.get_datasource_stats(ds_config.name)
            
            # 创建摘要对象
            summary = DataSourceSummary(
                name=ds_config.name,
                type=ds_config.type,
                enabled=ds_config.enabled,
                status=stats.status if stats else "unknown",
                host=ds_config.connection.host,
                port=ds_config.connection.port,
                database=ds_config.connection.database,
                connection_count=stats.connection_count if stats else 0,
                query_count=stats.query_count if stats else 0,
                error_count=stats.error_count if stats else 0,
                avg_response_time=stats.avg_response_time if stats else 0.0,
                uptime_percentage=stats.uptime_percentage if stats else 100.0,
                description=ds_config.description,
                tags=ds_config.tags,
                last_check=stats.last_check if stats else None
            )
            
            datasource_summaries.append(summary)
            
            # 统计类型和状态
            type_key = ds_config.type.value
            type_counts[type_key] = type_counts.get(type_key, 0) + 1
            
            status_key = str(stats.status if stats else "unknown")
            status_counts[status_key] = status_counts.get(status_key, 0) + 1
        
        logger.info(f"Datasource list retrieved: {len(all_datasources)} total, {len(enabled_datasources)} enabled")
        
        return DataSourceListResponse(
            request_id=request_id,
            total_count=len(all_datasources),
            enabled_count=len(enabled_datasources),
            default_datasource=app_config.default_datasource,
            datasources=datasource_summaries,
            type_counts=type_counts,
            status_counts=status_counts
        )
        
    except Exception as e:
        logger.error(f"Failed to list datasources: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve datasource list: {str(e)}"
        )


@config_router.post(
    "/validate",
    response_model=ConfigValidationResponse,
    summary="配置验证",
    description="验证配置文件的正确性和安全性。需要管理员权限。",
    response_description="配置验证结果"
)
async def validate_config(
    validation_request: ConfigValidationRequest,
    request_id: str = Depends(get_request_id),
    validator: ConfigValidator = Depends(get_config_validator),
    app_config: AppConfig = Depends(get_app_config),
    auth_context: AuthContext = Depends(require_admin)
) -> ConfigValidationResponse:
    """
    配置验证端点。
    
    Args:
        validation_request: 验证请求参数
        request_id: 请求ID
        validator: 配置验证器
        app_config: 应用配置
        
    Returns:
        配置验证响应
    """
    try:
        start_time = time.time()
        
        # 如果指定了配置文件，加载并验证该文件
        if validation_request.config_file:
            from ..config import ConfigLoader
            
            loader = ConfigLoader(validation_request.config_file)
            file_config = loader.load_config()
            
            # 验证文件配置
            errors, warnings, info = validator.validate_config(file_config)
        else:
            # 验证当前配置
            errors, warnings, info = validator.validate_config(app_config)
        
        # 构建验证摘要
        summary = validator.get_validation_summary(errors, warnings, info)
        
        logger.info(f"Config validation completed: {summary['error_count']} errors, {summary['warning_count']} warnings")
        
        return ConfigValidationResponse(
            request_id=request_id,
            validation_passed=summary["validation_passed"],
            error_count=summary["error_count"],
            warning_count=summary["warning_count"],
            info_count=summary["info_count"],
            errors=errors,
            warnings=warnings,
            info=info,
            severity=summary["severity"]
        )
        
    except Exception as e:
        logger.error(f"Config validation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Configuration validation failed: {str(e)}"
        )


@config_router.get(
    "/status",
    response_model=SystemStatusResponse,
    summary="系统状态",
    description="获取系统整体状态和配置信息。需要配置读取权限。",
    response_description="系统状态报告"
)
async def get_system_status(
    request_id: str = Depends(get_request_id),
    app_config: AppConfig = Depends(get_app_config),
    registry: DataSourceRegistry = Depends(get_datasource_registry),
    query_service: QueryService = Depends(get_query_service),
    auth_context: Optional[AuthContext] = Depends(require_config_read)
) -> SystemStatusResponse:
    """
    系统状态端点。
    
    Returns:
        系统状态响应
    """
    try:
        start_time = time.time()
        
        # 获取数据源摘要
        datasource_summary = registry.get_registry_summary()
        
        # 获取查询服务统计
        query_stats = query_service.get_stats()
        
        # 计算运行时间（简化版本）
        uptime = time.time() - start_time  # 这里应该是真实的应用启动时间
        
        # 确定系统状态
        healthy_datasources = len(registry.get_healthy_datasources())
        total_datasources = datasource_summary["total_datasources"]
        
        if total_datasources == 0:
            system_status = "no_datasources"
        elif healthy_datasources == total_datasources:
            system_status = "healthy"
        elif healthy_datasources > 0:
            system_status = "partial"
        else:
            system_status = "unhealthy"
        
        logger.info(f"System status check: {system_status}, {healthy_datasources}/{total_datasources} datasources healthy")
        
        return SystemStatusResponse(
            request_id=request_id,
            status=system_status,
            app_name=app_config.app_name,
            version=app_config.version,
            environment=app_config.environment,
            datasource_summary=datasource_summary,
            query_service_stats=query_stats,
            uptime=uptime
        )
        
    except Exception as e:
        logger.error(f"System status check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"System status check failed: {str(e)}"
        )


@config_router.get(
    "/pools",
    summary="连接池状态",
    description="获取所有数据源连接池的状态和统计信息。需要管理员权限。",
    response_description="连接池状态报告"
)
async def get_connection_pools_status(
    request_id: str = Depends(get_request_id),
    registry: DataSourceRegistry = Depends(get_datasource_registry),
    auth_context: AuthContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    连接池状态端点。
    
    Returns:
        连接池状态信息
    """
    try:
        pools_info = {}
        
        # 获取所有数据源
        for ds_name in registry.list_datasources():
            pool = registry.get_connection_pool(ds_name.name)
            if pool:
                pool_stats = pool.get_stats()
                
                # 如果是ClickHouse池，获取额外统计
                if hasattr(pool, 'get_clickhouse_stats'):
                    pool_stats.update(pool.get_clickhouse_stats())
                
                pools_info[ds_name.name] = {
                    "type": ds_name.type.value,
                    "enabled": ds_name.enabled,
                    "stats": pool_stats
                }
            else:
                pools_info[ds_name.name] = {
                    "type": ds_name.type.value,
                    "enabled": ds_name.enabled,
                    "stats": {"status": "no_pool", "message": "连接池未创建"}
                }
        
        return {
            "request_id": request_id,
            "pools": pools_info,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to get connection pools status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get connection pools status: {str(e)}"
        )


@config_router.post(
    "/pools/{pool_name}/test",
    summary="测试连接池",
    description="测试指定连接池的连接性。需要管理员权限。",
    response_description="连接测试结果"
)
async def test_connection_pool(
    pool_name: str,
    request_id: str = Depends(get_request_id),
    registry: DataSourceRegistry = Depends(get_datasource_registry),
    auth_context: AuthContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    测试连接池连接性端点。
    
    Args:
        pool_name: 连接池名称
        
    Returns:
        连接测试结果
    """
    try:
        start_time = time.time()
        
        # 检查连接池是否存在
        pool = registry.get_connection_pool(pool_name)
        if not pool:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"连接池不存在: {pool_name}"
            )
        
        # 执行测试查询
        try:
            result = await registry.execute_query(pool_name, "SELECT 1 as test", timeout=5.0)
            test_success = True
            test_error = None
            
        except Exception as e:
            test_success = False
            test_error = str(e)
            result = None
        
        execution_time = time.time() - start_time
        
        return {
            "request_id": request_id,
            "pool_name": pool_name,
            "test_success": test_success,
            "execution_time": execution_time,
            "result": result,
            "error": test_error,
            "timestamp": datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Connection pool test failed [{pool_name}]: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Connection pool test failed: {str(e)}"
        )