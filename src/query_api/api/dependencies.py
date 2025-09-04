"""
API依赖项。

提供FastAPI依赖项，用于注入服务和处理请求上下文。
支持配置管理和数据源注册。
"""

import uuid
import os
from typing import Optional
from fastapi import Depends, Request
import logging

from ..builders import SQLBuilder
from ..dialect import DialectFactory, EnhancedDialectTranslator
from ..config import AppConfig, ConfigLoader, DataSourceRegistry, ConfigValidator, ConfigSecurity


logger = logging.getLogger(__name__)


def get_request_id(request: Request) -> str:
    """
    获取或生成请求ID。
    
    Args:
        request: FastAPI请求对象
        
    Returns:
        请求唯一标识符
    """
    # 先从请求头中获取
    request_id = request.headers.get("X-Request-ID")
    
    # 如果没有，从state中获取（中间件可能已设置）
    if not request_id:
        request_id = getattr(request.state, "request_id", None)
    
    # 如果仍然没有，生成新的
    if not request_id:
        request_id = f"req_{uuid.uuid4().hex[:12]}"
        request.state.request_id = request_id
    
    return request_id


class QueryService:
    """查询服务类，封装查询处理逻辑。"""
    
    def __init__(self):
        """初始化查询服务。"""
        self.sql_builder = SQLBuilder()
        self.dialect_factory = DialectFactory()
        self.logger = logging.getLogger(__name__ + ".QueryService")
        
        # 服务统计
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "dry_run_requests": 0,
            "execution_requests": 0
        }
    
    def get_sql_builder(self) -> SQLBuilder:
        """获取SQL构建器实例。"""
        return self.sql_builder
    
    def get_dialect_factory(self) -> DialectFactory:
        """获取方言工厂实例。"""
        return self.dialect_factory
    
    def create_dialect_translator(self, source_dialect, target_dialect, **options) -> EnhancedDialectTranslator:
        """
        创建方言转换器。
        
        Args:
            source_dialect: 源方言
            target_dialect: 目标方言
            **options: 转换选项
            
        Returns:
            方言转换器实例
        """
        try:
            translator = self.dialect_factory.create_translator(
                source_dialect,
                target_dialect,
                translator_type="sqlglot",
                **options
            )
            
            # 如果是增强转换器，返回它；否则包装成增强版本
            if isinstance(translator, EnhancedDialectTranslator):
                return translator
            else:
                # 这里应该创建增强转换器，但为了简化，直接返回
                self.logger.warning(f"Created non-enhanced translator: {type(translator)}")
                return translator
                
        except Exception as e:
            self.logger.error(f"Failed to create dialect translator: {e}")
            raise
    
    def update_stats(self, request_type: str, success: bool):
        """
        更新服务统计。
        
        Args:
            request_type: 请求类型 ('dry_run', 'execute', 'validate')
            success: 是否成功
        """
        self.stats["total_requests"] += 1
        
        if success:
            self.stats["successful_requests"] += 1
        else:
            self.stats["failed_requests"] += 1
        
        if request_type == "dry_run":
            self.stats["dry_run_requests"] += 1
        elif request_type == "execute":
            self.stats["execution_requests"] += 1
    
    def get_stats(self) -> dict:
        """获取服务统计信息。"""
        stats = self.stats.copy()
        
        # 计算成功率
        total = stats["total_requests"]
        if total > 0:
            stats["success_rate"] = stats["successful_requests"] / total
            stats["failure_rate"] = stats["failed_requests"] / total
        else:
            stats["success_rate"] = 0.0
            stats["failure_rate"] = 0.0
        
        return stats
    
    def reset_stats(self):
        """重置统计信息。"""
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "dry_run_requests": 0,
            "execution_requests": 0
        }


# 全局服务实例
_query_service: Optional[QueryService] = None
_app_config: Optional[AppConfig] = None
_datasource_registry: Optional[DataSourceRegistry] = None
_config_validator: Optional[ConfigValidator] = None


def get_app_config() -> AppConfig:
    """
    获取应用配置实例（单例模式）。
    
    Returns:
        应用配置实例
    """
    global _app_config
    
    if _app_config is None:
        # 创建配置加载器
        config_file = os.getenv('QUERY_API_CONFIG_FILE')
        encryption_enabled = os.getenv('QUERY_API_CONFIG_ENCRYPTION_ENABLED', 'false').lower() == 'true'
        encryption_key = os.getenv('QUERY_API_ENCRYPTION_KEY')
        
        loader = ConfigLoader(
            config_file=config_file,
            encryption_enabled=encryption_enabled,
            encryption_key=encryption_key
        )
        
        try:
            _app_config = loader.load_config()
            logger.info(f"Application config loaded: {_app_config.app_name} v{_app_config.version}")
            logger.info(f"Environment: {_app_config.environment}")
            logger.info(f"Datasources: {len(_app_config.datasources)} configured")
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            # 使用默认配置
            _app_config = AppConfig()
            logger.warning("Using default configuration")
    
    return _app_config


def get_datasource_registry() -> DataSourceRegistry:
    """
    获取数据源注册表实例（单例模式）。
    
    Returns:
        数据源注册表实例
    """
    global _datasource_registry
    
    if _datasource_registry is None:
        app_config = get_app_config()
        _datasource_registry = DataSourceRegistry(app_config)
        logger.info(f"DataSource registry initialized with {len(app_config.datasources)} datasources")
    
    return _datasource_registry


async def initialize_connection_pools() -> None:
    """初始化所有数据源连接池"""
    registry = get_datasource_registry()
    try:
        await registry.initialize_pools()
        logger.info("Connection pools initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize connection pools: {e}")


async def shutdown_connection_pools() -> None:
    """关闭所有数据源连接池"""
    global _datasource_registry
    if _datasource_registry:
        try:
            await _datasource_registry.shutdown()
            logger.info("Connection pools shut down successfully")
        except Exception as e:
            logger.error(f"Error during connection pool shutdown: {e}")
        finally:
            _datasource_registry = None


def get_config_validator() -> ConfigValidator:
    """
    获取配置验证器实例（单例模式）。
    
    Returns:
        配置验证器实例
    """
    global _config_validator
    
    if _config_validator is None:
        # 创建安全管理器（如果启用）
        app_config = get_app_config()
        security = None
        
        if app_config.config_encryption_enabled:
            encryption_key = os.getenv('QUERY_API_ENCRYPTION_KEY')
            if encryption_key:
                security = ConfigSecurity(True, encryption_key)
        
        _config_validator = ConfigValidator(security)
        logger.info("Config validator initialized")
    
    return _config_validator


def get_query_service() -> QueryService:
    """
    获取查询服务实例（单例模式）。
    
    Returns:
        查询服务实例
    """
    global _query_service
    
    if _query_service is None:
        _query_service = QueryService()
        logger.info("Query service initialized")
    
    return _query_service


def get_sql_builder() -> SQLBuilder:
    """
    获取SQL构建器实例。
    
    Returns:
        SQL构建器
    """
    service = get_query_service()
    return service.get_sql_builder()


def get_dialect_factory() -> DialectFactory:
    """
    获取方言工厂实例。
    
    Returns:
        方言工厂
    """
    service = get_query_service()
    return service.get_dialect_factory()