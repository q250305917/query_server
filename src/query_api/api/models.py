"""
API请求和响应模型。

定义查询API的输入输出数据结构，包括配置管理相关模型。
"""

from typing import Optional, List, Dict, Any, Union
from pydantic import BaseModel, Field, validator
from datetime import datetime
from enum import Enum

from ..models import QueryObject
from ..dialect import SupportedDialect
from ..config.models import DataSourceType, DataSourceConfig
from ..config.registry import DataSourceStatus


class QueryMode(str, Enum):
    """查询模式枚举。"""
    
    DRY_RUN = "dryRun"      # 仅生成SQL不执行
    EXECUTE = "execute"     # 执行查询并返回结果
    VALIDATE = "validate"   # 仅验证查询有效性


class QueryRequest(BaseModel):
    """查询请求模型。"""
    
    # 查询对象
    query: QueryObject = Field(..., description="查询对象定义")
    
    # 查询模式
    mode: QueryMode = Field(
        default=QueryMode.DRY_RUN,
        description="查询模式：dryRun仅生成SQL，execute执行查询"
    )
    
    # 目标数据库方言
    target_dialect: SupportedDialect = Field(
        default=SupportedDialect.MYSQL,
        description="目标数据库方言"
    )
    
    # 源数据库方言（用于转换）
    source_dialect: Optional[SupportedDialect] = Field(
        default=SupportedDialect.STANDARD,
        description="源数据库方言，用于SQL方言转换"
    )
    
    # 查询选项
    options: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="查询选项和配置"
    )
    
    # 客户端信息
    client_info: Optional[Dict[str, str]] = Field(
        default_factory=dict,
        description="客户端信息，用于日志和统计"
    )
    
    @validator('options', pre=True, always=True)
    def validate_options(cls, v):
        """验证查询选项。"""
        if v is None:
            return {}
        return v
    
    @validator('client_info', pre=True, always=True) 
    def validate_client_info(cls, v):
        """验证客户端信息。"""
        if v is None:
            return {}
        return v
    
    class Config:
        """Pydantic配置。"""
        schema_extra = {
            "example": {
                "query": {
                    "select": {
                        "fields": [
                            {"field": "id"},
                            {"field": "name", "alias": "user_name"}
                        ]
                    },
                    "from_clause": {
                        "source": {
                            "table": "users",
                            "alias": "u"
                        }
                    },
                    "where": {
                        "condition": {
                            "field": "u.active",
                            "operator": "EQ", 
                            "value": True
                        }
                    },
                    "pagination": {
                        "limit": 10,
                        "offset": 0
                    }
                },
                "mode": "dryRun",
                "target_dialect": "mysql",
                "source_dialect": "standard",
                "options": {
                    "optimize_query": True,
                    "validate_result": True
                },
                "client_info": {
                    "app_name": "dashboard",
                    "version": "1.0.0"
                }
            }
        }


class SQLResult(BaseModel):
    """SQL生成结果。"""
    
    sql: str = Field(..., description="生成的SQL语句")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="查询参数")
    dialect: str = Field(..., description="SQL方言")
    
    # 转换信息
    translation_applied: bool = Field(default=False, description="是否应用了方言转换")
    translation_warnings: List[str] = Field(default_factory=list, description="转换警告信息")
    
    # 查询元数据
    tables_referenced: List[str] = Field(default_factory=list, description="引用的表名")
    estimated_complexity: int = Field(default=1, description="估计的查询复杂度")


class ExecutionResult(BaseModel):
    """查询执行结果。"""
    
    rows: List[Dict[str, Any]] = Field(default_factory=list, description="查询结果行")
    row_count: int = Field(default=0, description="结果行数")
    columns: List[str] = Field(default_factory=list, description="列名列表")
    
    # 执行统计
    execution_time: float = Field(default=0.0, description="执行时间(秒)")
    rows_affected: Optional[int] = Field(default=None, description="影响的行数")


class ValidationResult(BaseModel):
    """查询验证结果。"""
    
    is_valid: bool = Field(..., description="查询是否有效")
    errors: List[str] = Field(default_factory=list, description="验证错误列表")
    warnings: List[str] = Field(default_factory=list, description="验证警告列表")
    
    # 验证详情
    syntax_valid: bool = Field(default=True, description="语法是否有效")
    semantic_valid: bool = Field(default=True, description="语义是否有效")


class QueryResponse(BaseModel):
    """查询响应模型。"""
    
    # 请求信息
    request_id: str = Field(..., description="请求唯一标识")
    mode: QueryMode = Field(..., description="查询模式")
    status: str = Field(..., description="处理状态")
    
    # 结果数据
    sql_result: Optional[SQLResult] = Field(default=None, description="SQL生成结果")
    execution_result: Optional[ExecutionResult] = Field(default=None, description="查询执行结果")
    validation_result: Optional[ValidationResult] = Field(default=None, description="查询验证结果")
    
    # 性能指标
    processing_time: float = Field(..., description="总处理时间(秒)")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="响应时间戳")
    
    # 元数据
    metadata: Dict[str, Any] = Field(default_factory=dict, description="响应元数据")
    
    class Config:
        """Pydantic配置。"""
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
        
        schema_extra = {
            "example": {
                "request_id": "req_123456789",
                "mode": "dryRun",
                "status": "success",
                "sql_result": {
                    "sql": "SELECT `u`.`id`, `u`.`name` AS `user_name` FROM `users` AS `u` WHERE `u`.`active` = :param_1 LIMIT :limit_1 OFFSET :offset_1",
                    "parameters": {
                        "param_1": True,
                        "limit_1": 10,
                        "offset_1": 0
                    },
                    "dialect": "mysql",
                    "translation_applied": True,
                    "translation_warnings": [],
                    "tables_referenced": ["users"],
                    "estimated_complexity": 2
                },
                "processing_time": 0.025,
                "timestamp": "2024-01-23T10:30:00.000Z",
                "metadata": {
                    "api_version": "1.0.0",
                    "server_info": "Universal Query API v2.0.0"
                }
            }
        }


class ErrorDetail(BaseModel):
    """错误详情模型。"""
    
    code: str = Field(..., description="错误代码")
    message: str = Field(..., description="错误信息")
    field: Optional[str] = Field(default=None, description="相关字段")
    details: Optional[Dict[str, Any]] = Field(default=None, description="详细信息")


class ErrorResponse(BaseModel):
    """错误响应模型。"""
    
    # 请求信息
    request_id: str = Field(..., description="请求唯一标识")
    status: str = Field(default="error", description="响应状态")
    
    # 错误信息
    error: ErrorDetail = Field(..., description="错误详情")
    errors: Optional[List[ErrorDetail]] = Field(default=None, description="多个错误详情")
    
    # 时间信息
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="错误时间戳")
    processing_time: Optional[float] = Field(default=None, description="处理时间(秒)")
    
    # 元数据
    metadata: Dict[str, Any] = Field(default_factory=dict, description="错误元数据")
    
    class Config:
        """Pydantic配置。"""
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
        
        schema_extra = {
            "example": {
                "request_id": "req_123456789",
                "status": "error", 
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Query validation failed",
                    "field": "query.select.fields",
                    "details": {
                        "validation_errors": ["Field name cannot be empty"]
                    }
                },
                "timestamp": "2024-01-23T10:30:00.000Z",
                "processing_time": 0.005,
                "metadata": {
                    "api_version": "1.0.0"
                }
            }
        }


# 配置管理相关模型

class DataSourceSummary(BaseModel):
    """数据源摘要信息"""
    
    name: str = Field(..., description="数据源名称")
    type: DataSourceType = Field(..., description="数据源类型")
    enabled: bool = Field(..., description="是否启用")
    status: DataSourceStatus = Field(..., description="数据源状态")
    
    # 连接信息（敏感信息已脱敏）
    host: str = Field(..., description="主机地址")
    port: int = Field(..., description="端口")
    database: str = Field(..., description="数据库名称")
    
    # 统计信息
    connection_count: int = Field(default=0, description="当前连接数")
    query_count: int = Field(default=0, description="查询次数")
    error_count: int = Field(default=0, description="错误次数")
    avg_response_time: float = Field(default=0.0, description="平均响应时间")
    uptime_percentage: float = Field(default=100.0, description="可用率")
    
    # 元数据
    description: Optional[str] = Field(default=None, description="描述")
    tags: List[str] = Field(default_factory=list, description="标签")
    last_check: Optional[datetime] = Field(default=None, description="最后检查时间")


class DataSourceListResponse(BaseModel):
    """数据源列表响应"""
    
    request_id: str = Field(..., description="请求ID")
    total_count: int = Field(..., description="总数据源数量")
    enabled_count: int = Field(..., description="启用的数据源数量")
    default_datasource: Optional[str] = Field(default=None, description="默认数据源")
    
    datasources: List[DataSourceSummary] = Field(..., description="数据源列表")
    
    # 汇总统计
    type_counts: Dict[str, int] = Field(default_factory=dict, description="按类型统计")
    status_counts: Dict[str, int] = Field(default_factory=dict, description="按状态统计")
    
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="响应时间戳")


class ConfigValidationRequest(BaseModel):
    """配置验证请求"""
    
    config_file: Optional[str] = Field(default=None, description="配置文件路径")
    validate_connections: bool = Field(default=False, description="是否验证连接")
    check_security: bool = Field(default=True, description="是否检查安全配置")


class ConfigValidationResponse(BaseModel):
    """配置验证响应"""
    
    request_id: str = Field(..., description="请求ID")
    validation_passed: bool = Field(..., description="验证是否通过")
    
    error_count: int = Field(..., description="错误数量")
    warning_count: int = Field(..., description="警告数量")
    info_count: int = Field(..., description="信息数量")
    
    errors: List[str] = Field(default_factory=list, description="错误列表")
    warnings: List[str] = Field(default_factory=list, description="警告列表")
    info: List[str] = Field(default_factory=list, description="信息列表")
    
    severity: str = Field(..., description="整体严重级别")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="验证时间")


class SystemStatusResponse(BaseModel):
    """系统状态响应"""
    
    request_id: str = Field(..., description="请求ID")
    status: str = Field(..., description="系统状态")
    
    # 应用信息
    app_name: str = Field(..., description="应用名称")
    version: str = Field(..., description="应用版本")
    environment: str = Field(..., description="运行环境")
    
    # 数据源统计
    datasource_summary: Dict[str, Any] = Field(..., description="数据源摘要")
    
    # 服务统计
    query_service_stats: Dict[str, Any] = Field(..., description="查询服务统计")
    
    # 系统信息
    uptime: float = Field(..., description="运行时间(秒)")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="状态时间戳")


# 便利的类型别名
QueryAPIResponse = Union[QueryResponse, ErrorResponse]
ConfigAPIResponse = Union[DataSourceListResponse, ConfigValidationResponse, SystemStatusResponse, ErrorResponse]