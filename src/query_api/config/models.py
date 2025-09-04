"""
数据源配置数据模型

定义所有配置相关的Pydantic模型，支持类型安全的配置管理。
Epic 2 Story 2.1 实现。
"""

from enum import Enum
from typing import Dict, Optional, Any, Union, List
from pydantic import BaseModel, Field, validator, SecretStr
from datetime import timedelta


class DataSourceType(str, Enum):
    """支持的数据源类型"""
    CLICKHOUSE = "clickhouse"
    MYSQL = "mysql"
    POSTGRESQL = "postgresql"
    DORIS = "doris"


class SSLConfig(BaseModel):
    """SSL连接配置"""
    enabled: bool = False
    cert_file: Optional[str] = None
    key_file: Optional[str] = None
    ca_file: Optional[str] = None
    verify_mode: Optional[str] = "CERT_REQUIRED"


class ConnectionConfig(BaseModel):
    """数据库连接配置"""
    host: str = Field(..., description="数据库主机地址")
    port: int = Field(..., ge=1, le=65535, description="数据库端口")
    database: str = Field(..., description="数据库名称")
    username: str = Field(..., description="用户名")
    password: SecretStr = Field(..., description="密码")
    
    # 连接选项
    charset: str = Field(default="utf8mb4", description="字符编码")
    timezone: str = Field(default="UTC", description="时区设置")
    
    # SSL配置
    ssl: Optional[SSLConfig] = None
    
    # 额外的连接参数
    extra_params: Dict[str, Any] = Field(default_factory=dict, description="额外连接参数")
    
    @validator('port')
    def validate_port(cls, v):
        """验证端口范围"""
        if not 1 <= v <= 65535:
            raise ValueError("端口必须在1-65535范围内")
        return v
    
    @validator('timezone')
    def validate_timezone(cls, v):
        """验证时区格式"""
        if v and not isinstance(v, str):
            raise ValueError("时区必须是字符串格式")
        return v


class PoolConfig(BaseModel):
    """连接池配置"""
    min_size: int = Field(default=1, ge=0, description="最小连接数")
    max_size: int = Field(default=10, ge=1, description="最大连接数")
    max_idle_time: int = Field(default=300, ge=0, description="最大空闲时间(秒)")
    connect_timeout: int = Field(default=30, ge=1, description="连接超时时间(秒)")
    query_timeout: int = Field(default=60, ge=1, description="查询超时时间(秒)")
    retry_attempts: int = Field(default=3, ge=0, description="重试次数")
    retry_delay: float = Field(default=1.0, ge=0, description="重试延迟(秒)")
    
    # 健康检查
    health_check_enabled: bool = Field(default=True, description="是否启用健康检查")
    health_check_interval: int = Field(default=30, ge=1, description="健康检查间隔(秒)")
    health_check_query: Optional[str] = Field(default="SELECT 1", description="健康检查SQL")
    
    @validator('max_size')
    def validate_max_size(cls, v, values):
        """验证最大连接数必须大于最小连接数"""
        if 'min_size' in values and v < values['min_size']:
            raise ValueError("最大连接数必须大于等于最小连接数")
        return v


class DataSourceConfig(BaseModel):
    """数据源完整配置"""
    name: str = Field(..., description="数据源名称")
    type: DataSourceType = Field(..., description="数据源类型")
    enabled: bool = Field(default=True, description="是否启用")
    connection: ConnectionConfig = Field(..., description="连接配置")
    pool: PoolConfig = Field(default_factory=PoolConfig, description="连接池配置")
    
    # 数据源特定配置
    dialect_options: Dict[str, Any] = Field(default_factory=dict, description="方言特定选项")
    query_options: Dict[str, Any] = Field(default_factory=dict, description="查询选项")
    
    # 元数据
    description: Optional[str] = None
    tags: List[str] = Field(default_factory=list, description="数据源标签")
    
    @validator('name')
    def validate_name(cls, v):
        """验证数据源名称格式"""
        if not v or not v.strip():
            raise ValueError("数据源名称不能为空")
        if not v.replace('_', '').replace('-', '').isalnum():
            raise ValueError("数据源名称只能包含字母、数字、下划线和短横线")
        return v.strip()
    
    def get_connection_string(self, include_password: bool = True) -> str:
        """生成连接字符串"""
        password = ""
        if include_password and self.connection.password:
            password = f":{self.connection.password.get_secret_value()}"
        
        base_url = f"{self.type.value}://{self.connection.username}{password}@{self.connection.host}:{self.connection.port}/{self.connection.database}"
        
        # 添加额外参数
        params = []
        if self.connection.charset != "utf8mb4":
            params.append(f"charset={self.connection.charset}")
        if self.connection.timezone != "UTC":
            params.append(f"timezone={self.connection.timezone}")
        
        for key, value in self.connection.extra_params.items():
            params.append(f"{key}={value}")
        
        if params:
            base_url += "?" + "&".join(params)
        
        return base_url


class AppConfig(BaseModel):
    """应用级配置"""
    # 基本信息
    app_name: str = Field(default="Universal Query API", description="应用名称")
    version: str = Field(default="2.0.0", description="应用版本")
    environment: str = Field(default="development", description="运行环境")
    
    # 数据源配置
    datasources: Dict[str, DataSourceConfig] = Field(default_factory=dict, description="数据源配置")
    default_datasource: Optional[str] = Field(None, description="默认数据源名称")
    
    # 安全配置
    config_encryption_enabled: bool = Field(default=False, description="是否启用配置加密")
    config_encryption_key: Optional[SecretStr] = Field(None, description="配置加密密钥")
    
    # 监控和日志
    logging_level: str = Field(default="INFO", description="日志级别")
    metrics_enabled: bool = Field(default=True, description="是否启用监控")
    
    @validator('environment')
    def validate_environment(cls, v):
        """验证环境类型"""
        valid_envs = ['development', 'testing', 'staging', 'production']
        if v not in valid_envs:
            raise ValueError(f"环境必须是以下之一: {', '.join(valid_envs)}")
        return v
    
    @validator('default_datasource')
    def validate_default_datasource(cls, v, values):
        """验证默认数据源存在"""
        if v and 'datasources' in values:
            if v not in values['datasources']:
                raise ValueError(f"默认数据源 '{v}' 未在数据源配置中定义")
        return v
    
    def get_datasource(self, name: Optional[str] = None) -> Optional[DataSourceConfig]:
        """获取指定数据源配置"""
        if name is None:
            name = self.default_datasource
        
        if name is None and len(self.datasources) == 1:
            # 如果只有一个数据源，自动使用它
            return next(iter(self.datasources.values()))
        
        return self.datasources.get(name) if name else None
    
    def get_enabled_datasources(self) -> Dict[str, DataSourceConfig]:
        """获取所有启用的数据源"""
        return {name: config for name, config in self.datasources.items() if config.enabled}
    
    def add_datasource(self, config: DataSourceConfig) -> None:
        """添加数据源配置"""
        self.datasources[config.name] = config
        
        # 如果是第一个数据源，设为默认
        if self.default_datasource is None:
            self.default_datasource = config.name
    
    def remove_datasource(self, name: str) -> bool:
        """移除数据源配置"""
        if name not in self.datasources:
            return False
        
        del self.datasources[name]
        
        # 如果删除的是默认数据源，重新设置默认值
        if self.default_datasource == name:
            self.default_datasource = next(iter(self.datasources.keys())) if self.datasources else None
        
        return True