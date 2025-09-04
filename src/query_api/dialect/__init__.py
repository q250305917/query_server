"""
SQL方言转换模块。

提供基于SQLGlot的SQL方言转换功能，支持MySQL、ClickHouse等不同数据库
方言之间的SQL转换。

主要组件:
- DialectFactory: 方言转换器工厂
- EnhancedDialectTranslator: 增强的方言转换器
- 各种方言适配器: MySQLAdapter, ClickHouseAdapter等
- 语法处理器: 处理方言特定的语法转换
- 异常类: 提供详细的错误信息

使用示例:
    from query_api.dialect import DialectFactory, SupportedDialect
    
    factory = DialectFactory()
    translator = factory.create_translator(
        SupportedDialect.MYSQL,
        SupportedDialect.CLICKHOUSE
    )
    result = translator.translate("SELECT * FROM users LIMIT 10, 20")
"""

from .base import DialectTranslator, TranslationResult, DialectConfig, SupportedDialect
from .adapters import MySQLAdapter, ClickHouseAdapter, StandardAdapter, PostgreSQLAdapter
from .factory import DialectFactory, dialect_factory
from .enhanced_translator import EnhancedDialectTranslator
from .sqlglot_translator import SQLGlotTranslator
from .syntax_handlers import SyntaxProcessor
from .exceptions import (
    DialectTranslationError,
    UnsupportedDialectError,
    TranslationValidationError,
    SQLGlotIntegrationError
)

# 版本信息
__version__ = "1.0.0"

# 便利的工厂实例
default_factory = dialect_factory

__all__ = [
    # 核心类
    "DialectTranslator",
    "TranslationResult", 
    "DialectConfig",
    "SupportedDialect",
    
    # 转换器类
    "EnhancedDialectTranslator",
    "SQLGlotTranslator",
    
    # 适配器类
    "MySQLAdapter",
    "ClickHouseAdapter", 
    "StandardAdapter",
    "PostgreSQLAdapter",
    
    # 工厂和处理器
    "DialectFactory",
    "default_factory",
    "dialect_factory",
    "SyntaxProcessor",
    
    # 异常类
    "DialectTranslationError",
    "UnsupportedDialectError",
    "TranslationValidationError",
    "SQLGlotIntegrationError",
    
    # 版本信息
    "__version__"
]