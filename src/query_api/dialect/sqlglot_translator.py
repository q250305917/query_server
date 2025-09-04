"""
基于SQLGlot的SQL方言转换器实现。

使用SQLGlot库进行不同数据库方言之间的SQL转换。
"""

from typing import Dict, List, Optional, Any
import logging

try:
    import sqlglot
    from sqlglot import transpile, parse_one
    from sqlglot.errors import ParseError, UnsupportedError
    SQLGLOT_AVAILABLE = True
except ImportError as e:
    SQLGLOT_AVAILABLE = False
    sqlglot = None
    ParseError = Exception
    UnsupportedError = Exception

from .base import DialectTranslator, TranslationResult, DialectConfig, SupportedDialect
from .exceptions import (
    DialectTranslationError,
    SQLGlotIntegrationError,
    TranslationValidationError
)


class SQLGlotTranslator(DialectTranslator):
    """基于SQLGlot的SQL方言转换器。"""
    
    # SQLGlot方言映射
    DIALECT_MAPPING = {
        SupportedDialect.STANDARD: "",
        SupportedDialect.MYSQL: "mysql",
        SupportedDialect.CLICKHOUSE: "clickhouse", 
        SupportedDialect.POSTGRESQL: "postgres",
        SupportedDialect.SQLITE: "sqlite"
    }
    
    def __init__(self, config: DialectConfig):
        """
        初始化SQLGlot转换器。
        
        Args:
            config: 方言转换配置
            
        Raises:
            SQLGlotIntegrationError: SQLGlot库不可用时抛出
        """
        if not SQLGLOT_AVAILABLE:
            raise SQLGlotIntegrationError(
                "SQLGlot library is not available. Please install it: pip install sqlglot>=19.0.0"
            )
            
        super().__init__(config)
        
        # 验证方言支持
        self._validate_dialect_support()
        
        # 初始化SQLGlot配置
        self._init_sqlglot_config()
        
    def _validate_dialect_support(self):
        """验证方言是否被SQLGlot支持。"""
        source_dialect = self.config.source_dialect
        target_dialect = self.config.target_dialect
        
        if source_dialect not in self.DIALECT_MAPPING:
            raise SQLGlotIntegrationError(
                f"Source dialect {source_dialect} is not supported by SQLGlot integration"
            )
            
        if target_dialect not in self.DIALECT_MAPPING:
            raise SQLGlotIntegrationError(
                f"Target dialect {target_dialect} is not supported by SQLGlot integration"
            )
    
    def _init_sqlglot_config(self):
        """初始化SQLGlot特定配置。"""
        self.source_sqlglot_dialect = self.DIALECT_MAPPING[self.config.source_dialect]
        self.target_sqlglot_dialect = self.DIALECT_MAPPING[self.config.target_dialect]
        
        # 设置转换选项
        self.transpile_options = {
            "identify": True,
            "normalize": True,
            "pretty": True
        }
        
        # 根据配置调整选项
        if not self.config.preserve_comments:
            self.transpile_options["remove_comments"] = True
            
        if self.config.optimize_query:
            self.transpile_options["optimize"] = True
    
    def translate(self, sql: str) -> TranslationResult:
        """
        使用SQLGlot转换SQL语句。
        
        Args:
            sql: 源SQL语句
            
        Returns:
            转换结果
            
        Raises:
            DialectTranslationError: 转换失败时抛出
        """
        if not sql or not sql.strip():
            raise DialectTranslationError("Empty SQL statement provided")
        
        try:
            # 执行转换并测量时间
            translated_sqls, translation_time = self._measure_time(
                self._do_translation,
                sql
            )
            
            if not translated_sqls:
                raise DialectTranslationError(
                    "SQLGlot returned empty translation result",
                    self.config.source_dialect.value,
                    self.config.target_dialect.value,
                    sql
                )
            
            # 取第一个转换结果（通常只有一个）
            translated_sql = translated_sqls[0]
            
            # 创建结果对象
            result = self._create_translation_result(
                translated_sql=translated_sql,
                translation_time=translation_time
            )
            
            # 验证转换结果
            if self.config.validate_result:
                self._validate_translation_result(result, sql)
            
            # 记录转换日志
            self._log_translation(sql, result)
            
            return result
            
        except (ParseError, UnsupportedError) as e:
            raise SQLGlotIntegrationError(
                f"SQLGlot parsing/conversion error: {e}",
                sqlglot_error=e,
                source_dialect=self.config.source_dialect.value,
                target_dialect=self.config.target_dialect.value,
                original_sql=sql
            )
        except Exception as e:
            if isinstance(e, DialectTranslationError):
                raise
            raise SQLGlotIntegrationError(
                f"Unexpected error during translation: {e}",
                sqlglot_error=e,
                source_dialect=self.config.source_dialect.value,
                target_dialect=self.config.target_dialect.value,
                original_sql=sql
            )
    
    def _do_translation(self, sql: str) -> List[str]:
        """
        执行实际的SQLGlot转换。
        
        Args:
            sql: 源SQL语句
            
        Returns:
            转换后的SQL列表
        """
        return transpile(
            sql,
            read=self.source_sqlglot_dialect,
            write=self.target_sqlglot_dialect,
            **self.transpile_options
        )
    
    def _validate_translation_result(self, result: TranslationResult, original_sql: str):
        """
        验证转换结果。
        
        Args:
            result: 转换结果
            original_sql: 原始SQL
            
        Raises:
            TranslationValidationError: 验证失败时抛出
        """
        try:
            # 尝试解析转换后的SQL
            parsed = parse_one(result.translated_sql, dialect=self.target_sqlglot_dialect)
            if parsed is None:
                raise TranslationValidationError(
                    "Translated SQL could not be parsed",
                    translated_sql=result.translated_sql,
                    source_dialect=self.config.source_dialect.value,
                    target_dialect=self.config.target_dialect.value,
                    original_sql=original_sql
                )
            
            result.is_validated = True
            
        except Exception as e:
            validation_error = TranslationValidationError(
                f"Translation validation failed: {e}",
                translated_sql=result.translated_sql,
                validation_errors=[str(e)],
                source_dialect=self.config.source_dialect.value,
                target_dialect=self.config.target_dialect.value,
                original_sql=original_sql
            )
            raise validation_error
    
    def validate_sql(self, sql: str, dialect: SupportedDialect) -> bool:
        """
        验证SQL语句是否符合指定方言语法。
        
        Args:
            sql: 要验证的SQL语句
            dialect: 目标方言
            
        Returns:
            验证是否通过
        """
        if not sql or not sql.strip():
            return False
            
        try:
            sqlglot_dialect = self.DIALECT_MAPPING.get(dialect)
            parsed = parse_one(sql, dialect=sqlglot_dialect)
            return parsed is not None
        except Exception as e:
            self.logger.debug(f"SQL validation failed: {e}")
            return False
    
    def get_supported_features(self) -> Dict[str, List[str]]:
        """
        获取支持的SQL特性列表。
        
        Returns:
            方言到支持特性的映射
        """
        # 这里可以根据SQLGlot的能力动态生成
        return {
            "mysql": [
                "SELECT", "FROM", "WHERE", "JOIN", "GROUP BY", "HAVING",
                "ORDER BY", "LIMIT", "UNION", "CTE", "WINDOW_FUNCTIONS"
            ],
            "clickhouse": [
                "SELECT", "FROM", "WHERE", "JOIN", "GROUP BY", "HAVING",
                "ORDER BY", "LIMIT", "UNION", "CTE", "WINDOW_FUNCTIONS",
                "GLOBAL_JOIN", "ARRAY_FUNCTIONS", "MATERIALIZED_VIEWS"
            ],
            "postgresql": [
                "SELECT", "FROM", "WHERE", "JOIN", "GROUP BY", "HAVING",
                "ORDER BY", "LIMIT", "UNION", "CTE", "WINDOW_FUNCTIONS",
                "JSON_OPERATORS", "LATERAL_JOIN", "RECURSIVE_CTE"
            ],
            "sqlite": [
                "SELECT", "FROM", "WHERE", "JOIN", "GROUP BY", "HAVING",
                "ORDER BY", "LIMIT", "UNION", "CTE"
            ]
        }
    
    def get_dialect_differences(self) -> Dict[str, Any]:
        """
        获取方言间的差异信息。
        
        Returns:
            方言差异映射
        """
        return {
            "syntax_differences": {
                "mysql_to_clickhouse": [
                    "LIMIT syntax differences",
                    "JOIN syntax variations", 
                    "Function name differences"
                ],
                "clickhouse_to_mysql": [
                    "GLOBAL JOIN not supported",
                    "Array functions limited",
                    "Different string functions"
                ]
            },
            "feature_limitations": {
                "mysql": ["No array types", "Limited window functions"],
                "clickhouse": ["Different transaction model", "No foreign keys"],
                "sqlite": ["Limited data types", "No stored procedures"]
            }
        }