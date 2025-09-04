"""
方言转换器工厂。

提供统一的方言转换器创建接口，支持不同的转换策略和配置。
"""

from typing import Dict, Type, Optional, List
import logging

from .base import DialectTranslator, DialectConfig, SupportedDialect
from .sqlglot_translator import SQLGlotTranslator
from .adapters import DialectAdapter, StandardAdapter, MySQLAdapter, ClickHouseAdapter, PostgreSQLAdapter
from .exceptions import UnsupportedDialectError, DialectTranslationError


class DialectFactory:
    """方言转换器工厂类。"""
    
    # 注册的适配器类型
    _adapters: Dict[SupportedDialect, Type[DialectAdapter]] = {
        SupportedDialect.STANDARD: StandardAdapter,
        SupportedDialect.MYSQL: MySQLAdapter,
        SupportedDialect.CLICKHOUSE: ClickHouseAdapter,
        SupportedDialect.POSTGRESQL: PostgreSQLAdapter,
    }
    
    # 注册的转换器类型
    _translators: Dict[str, Type[DialectTranslator]] = {
        "sqlglot": SQLGlotTranslator,
    }
    
    def __init__(self):
        """初始化工厂。"""
        self.logger = logging.getLogger(__name__ + ".DialectFactory")
        
        # 默认转换器类型
        self.default_translator_type = "sqlglot"
        
    @classmethod
    def register_adapter(cls, dialect: SupportedDialect, adapter_class: Type[DialectAdapter]):
        """
        注册新的方言适配器。
        
        Args:
            dialect: 支持的方言
            adapter_class: 适配器类
        """
        cls._adapters[dialect] = adapter_class
        
    @classmethod
    def register_translator(cls, name: str, translator_class: Type[DialectTranslator]):
        """
        注册新的转换器类型。
        
        Args:
            name: 转换器名称
            translator_class: 转换器类
        """
        cls._translators[name] = translator_class
    
    def create_translator(
        self,
        source_dialect: SupportedDialect,
        target_dialect: SupportedDialect,
        translator_type: Optional[str] = None,
        **config_options
    ) -> DialectTranslator:
        """
        创建方言转换器。
        
        Args:
            source_dialect: 源方言
            target_dialect: 目标方言
            translator_type: 转换器类型，默认使用SQLGlot
            **config_options: 配置选项
            
        Returns:
            配置好的方言转换器
            
        Raises:
            UnsupportedDialectError: 不支持的方言时抛出
            DialectTranslationError: 创建失败时抛出
        """
        # 验证方言支持
        self._validate_dialect_support(source_dialect, target_dialect)
        
        # 确定转换器类型
        translator_type = translator_type or self.default_translator_type
        
        if translator_type not in self._translators:
            raise DialectTranslationError(
                f"Unsupported translator type: {translator_type}. "
                f"Available types: {list(self._translators.keys())}"
            )
        
        # 创建配置对象
        config = self._create_config(source_dialect, target_dialect, **config_options)
        
        # 创建转换器
        translator_class = self._translators[translator_type]
        try:
            translator = translator_class(config)
            self.logger.info(
                f"Created {translator_type} translator: {source_dialect} -> {target_dialect}"
            )
            return translator
        except Exception as e:
            raise DialectTranslationError(
                f"Failed to create translator: {e}",
                source_dialect=source_dialect.value,
                target_dialect=target_dialect.value
            )
    
    def create_adapter(self, dialect: SupportedDialect) -> DialectAdapter:
        """
        创建方言适配器。
        
        Args:
            dialect: 目标方言
            
        Returns:
            方言适配器实例
            
        Raises:
            UnsupportedDialectError: 不支持的方言时抛出
        """
        if dialect not in self._adapters:
            raise UnsupportedDialectError(
                dialect.value,
                [d.value for d in self._adapters.keys()]
            )
        
        adapter_class = self._adapters[dialect]
        try:
            adapter = adapter_class()
            self.logger.info(f"Created adapter for dialect: {dialect}")
            return adapter
        except Exception as e:
            raise DialectTranslationError(f"Failed to create adapter for {dialect}: {e}")
    
    def get_supported_dialects(self) -> List[SupportedDialect]:
        """
        获取支持的方言列表。
        
        Returns:
            支持的方言列表
        """
        return list(self._adapters.keys())
    
    def get_supported_translators(self) -> List[str]:
        """
        获取支持的转换器类型。
        
        Returns:
            支持的转换器类型列表
        """
        return list(self._translators.keys())
    
    def get_dialect_compatibility_matrix(self) -> Dict[str, Dict[str, str]]:
        """
        获取方言兼容性矩阵。
        
        Returns:
            兼容性矩阵，显示每种转换的支持程度
        """
        matrix = {}
        supported_dialects = [d.value for d in self.get_supported_dialects()]
        
        for source in supported_dialects:
            matrix[source] = {}
            for target in supported_dialects:
                if source == target:
                    matrix[source][target] = "identical"
                else:
                    # 这里可以根据实际测试结果设置兼容性级别
                    compatibility = self._assess_compatibility(
                        SupportedDialect(source), 
                        SupportedDialect(target)
                    )
                    matrix[source][target] = compatibility
        
        return matrix
    
    def _validate_dialect_support(
        self, 
        source_dialect: SupportedDialect, 
        target_dialect: SupportedDialect
    ):
        """
        验证方言支持。
        
        Args:
            source_dialect: 源方言
            target_dialect: 目标方言
            
        Raises:
            UnsupportedDialectError: 不支持的方言时抛出
        """
        supported_dialects = self.get_supported_dialects()
        
        if source_dialect not in supported_dialects:
            raise UnsupportedDialectError(
                source_dialect.value,
                [d.value for d in supported_dialects]
            )
            
        if target_dialect not in supported_dialects:
            raise UnsupportedDialectError(
                target_dialect.value,
                [d.value for d in supported_dialects]
            )
    
    def _create_config(
        self,
        source_dialect: SupportedDialect,
        target_dialect: SupportedDialect,
        **options
    ) -> DialectConfig:
        """
        创建方言转换配置。
        
        Args:
            source_dialect: 源方言
            target_dialect: 目标方言
            **options: 配置选项
            
        Returns:
            配置对象
        """
        # 提取方言特定选项
        clickhouse_options = options.pop('clickhouse_options', {})
        mysql_options = options.pop('mysql_options', {})
        
        # 创建配置对象
        config = DialectConfig(
            source_dialect=source_dialect,
            target_dialect=target_dialect,
            clickhouse_options=clickhouse_options,
            mysql_options=mysql_options,
            **options
        )
        
        return config
    
    def _assess_compatibility(
        self,
        source_dialect: SupportedDialect,
        target_dialect: SupportedDialect
    ) -> str:
        """
        评估方言间的兼容性。
        
        Args:
            source_dialect: 源方言
            target_dialect: 目标方言
            
        Returns:
            兼容性级别: "high", "medium", "low", "limited"
        """
        # 兼容性评估逻辑
        compatibility_rules = {
            # MySQL相关转换
            (SupportedDialect.MYSQL, SupportedDialect.STANDARD): "high",
            (SupportedDialect.STANDARD, SupportedDialect.MYSQL): "high",
            (SupportedDialect.MYSQL, SupportedDialect.POSTGRESQL): "medium",
            (SupportedDialect.MYSQL, SupportedDialect.CLICKHOUSE): "low",
            
            # ClickHouse相关转换
            (SupportedDialect.CLICKHOUSE, SupportedDialect.STANDARD): "medium", 
            (SupportedDialect.STANDARD, SupportedDialect.CLICKHOUSE): "medium",
            (SupportedDialect.CLICKHOUSE, SupportedDialect.MYSQL): "low",
            (SupportedDialect.CLICKHOUSE, SupportedDialect.POSTGRESQL): "low",
            
            # PostgreSQL相关转换
            (SupportedDialect.POSTGRESQL, SupportedDialect.STANDARD): "high",
            (SupportedDialect.STANDARD, SupportedDialect.POSTGRESQL): "high", 
            (SupportedDialect.POSTGRESQL, SupportedDialect.MYSQL): "medium",
        }
        
        return compatibility_rules.get((source_dialect, target_dialect), "limited")


# 全局工厂实例
dialect_factory = DialectFactory()