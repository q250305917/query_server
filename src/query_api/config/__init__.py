"""
数据源配置管理模块

提供多数据源配置管理，支持YAML配置、环境变量覆盖、配置验证等功能。
Epic 2 Story 2.1 实现。
"""

from .models import (
    DataSourceType,
    ConnectionConfig,
    PoolConfig, 
    DataSourceConfig,
    AppConfig
)
from .loader import ConfigLoader
from .registry import DataSourceRegistry
from .security import ConfigSecurity
from .validator import ConfigValidator

__all__ = [
    # 配置模型
    'DataSourceType',
    'ConnectionConfig', 
    'PoolConfig',
    'DataSourceConfig',
    'AppConfig',
    
    # 配置管理器
    'ConfigLoader',
    'DataSourceRegistry',
    'ConfigSecurity',
    'ConfigValidator',
]

__version__ = "2.1.0"