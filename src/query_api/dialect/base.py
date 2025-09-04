"""
SQL方言转换基础类和数据结构。

定义方言转换的抽象基类、配置结构和结果类型。
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from enum import Enum
import time
import logging

from .exceptions import DialectTranslationError


class SupportedDialect(str, Enum):
    """支持的SQL方言枚举。"""
    
    STANDARD = "standard"        # 标准SQL
    MYSQL = "mysql"             # MySQL方言
    CLICKHOUSE = "clickhouse"   # ClickHouse方言
    POSTGRESQL = "postgresql"   # PostgreSQL方言
    SQLITE = "sqlite"          # SQLite方言


@dataclass
class DialectConfig:
    """方言转换配置。"""
    
    # 基本配置
    source_dialect: SupportedDialect
    target_dialect: SupportedDialect
    
    # 转换选项
    preserve_comments: bool = True
    validate_result: bool = True
    optimize_query: bool = False
    
    # 方言特定选项
    clickhouse_options: Optional[Dict[str, Any]] = None
    mysql_options: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        """初始化后处理。"""
        # 确保方言特定选项不为None
        if self.clickhouse_options is None:
            self.clickhouse_options = {}
        if self.mysql_options is None:
            self.mysql_options = {}


@dataclass
class TranslationResult:
    """方言转换结果。"""
    
    # 基本结果
    translated_sql: str
    source_dialect: SupportedDialect
    target_dialect: SupportedDialect
    
    # 转换统计
    translation_time: float = 0.0
    is_validated: bool = False
    
    # 转换详情
    warnings: List[str] = None
    optimizations_applied: List[str] = None
    unsupported_features: List[str] = None
    
    # 元数据
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        """初始化后处理。"""
        if self.warnings is None:
            self.warnings = []
        if self.optimizations_applied is None:
            self.optimizations_applied = []
        if self.unsupported_features is None:
            self.unsupported_features = []
        if self.metadata is None:
            self.metadata = {}
    
    @property
    def has_warnings(self) -> bool:
        """是否有警告信息。"""
        return len(self.warnings) > 0
    
    @property
    def has_unsupported_features(self) -> bool:
        """是否包含不支持的特性。"""
        return len(self.unsupported_features) > 0
    
    def add_warning(self, warning: str):
        """添加警告信息。"""
        self.warnings.append(warning)
    
    def add_optimization(self, optimization: str):
        """添加优化信息。"""
        self.optimizations_applied.append(optimization)
    
    def add_unsupported_feature(self, feature: str):
        """添加不支持的特性。"""
        self.unsupported_features.append(feature)


class DialectTranslator(ABC):
    """SQL方言转换器抽象基类。"""
    
    def __init__(self, config: DialectConfig):
        """
        初始化方言转换器。
        
        Args:
            config: 方言转换配置
        """
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        
    @abstractmethod
    def translate(self, sql: str) -> TranslationResult:
        """
        转换SQL语句到目标方言。
        
        Args:
            sql: 源SQL语句
            
        Returns:
            转换结果
            
        Raises:
            DialectTranslationError: 转换失败时抛出
        """
        pass
    
    @abstractmethod
    def validate_sql(self, sql: str, dialect: SupportedDialect) -> bool:
        """
        验证SQL语句是否符合指定方言语法。
        
        Args:
            sql: 要验证的SQL语句
            dialect: 目标方言
            
        Returns:
            验证是否通过
        """
        pass
    
    @abstractmethod
    def get_supported_features(self) -> Dict[str, List[str]]:
        """
        获取支持的SQL特性列表。
        
        Returns:
            方言到支持特性的映射
        """
        pass
    
    def _measure_time(self, func, *args, **kwargs):
        """
        测量函数执行时间。
        
        Args:
            func: 要执行的函数
            *args: 函数参数
            **kwargs: 函数关键字参数
            
        Returns:
            (结果, 执行时间)
        """
        start_time = time.time()
        try:
            result = func(*args, **kwargs)
            return result, time.time() - start_time
        except Exception as e:
            execution_time = time.time() - start_time
            self.logger.error(f"Function {func.__name__} failed after {execution_time:.3f}s: {e}")
            raise
    
    def _create_translation_result(
        self,
        translated_sql: str,
        translation_time: float = 0.0,
        warnings: Optional[List[str]] = None
    ) -> TranslationResult:
        """
        创建转换结果对象。
        
        Args:
            translated_sql: 转换后的SQL
            translation_time: 转换耗时
            warnings: 警告信息列表
            
        Returns:
            转换结果对象
        """
        result = TranslationResult(
            translated_sql=translated_sql,
            source_dialect=self.config.source_dialect,
            target_dialect=self.config.target_dialect,
            translation_time=translation_time
        )
        
        if warnings:
            result.warnings.extend(warnings)
            
        return result
    
    def _log_translation(self, sql: str, result: TranslationResult):
        """
        记录转换日志。
        
        Args:
            sql: 原始SQL
            result: 转换结果
        """
        self.logger.info(
            f"Translated SQL from {result.source_dialect} to {result.target_dialect} "
            f"in {result.translation_time:.3f}s"
        )
        
        if result.has_warnings:
            self.logger.warning(f"Translation warnings: {'; '.join(result.warnings)}")
            
        if result.has_unsupported_features:
            self.logger.warning(
                f"Unsupported features detected: {'; '.join(result.unsupported_features)}"
            )