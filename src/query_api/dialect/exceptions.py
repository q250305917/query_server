"""
SQL方言转换异常类定义。

定义方言转换过程中可能出现的各种异常情况。
"""

from typing import Optional, Dict, Any


class DialectTranslationError(Exception):
    """SQL方言转换基础异常类。"""
    
    def __init__(
        self,
        message: str,
        source_dialect: Optional[str] = None,
        target_dialect: Optional[str] = None,
        original_sql: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        """
        初始化方言转换异常。
        
        Args:
            message: 错误信息
            source_dialect: 源方言名称
            target_dialect: 目标方言名称 
            original_sql: 原始SQL语句
            details: 额外的错误详情
        """
        super().__init__(message)
        self.source_dialect = source_dialect
        self.target_dialect = target_dialect
        self.original_sql = original_sql
        self.details = details or {}
        
    def __str__(self) -> str:
        """返回格式化的错误信息。"""
        parts = [super().__str__()]
        
        if self.source_dialect and self.target_dialect:
            parts.append(f"Translation: {self.source_dialect} -> {self.target_dialect}")
        
        if self.original_sql:
            parts.append(f"Original SQL: {self.original_sql[:100]}...")
            
        return " | ".join(parts)


class UnsupportedDialectError(DialectTranslationError):
    """不支持的数据库方言异常。"""
    
    def __init__(self, dialect: str, supported_dialects: Optional[list] = None):
        """
        初始化不支持方言异常。
        
        Args:
            dialect: 不支持的方言名称
            supported_dialects: 支持的方言列表
        """
        message = f"Unsupported dialect: {dialect}"
        if supported_dialects:
            message += f". Supported dialects: {', '.join(supported_dialects)}"
            
        super().__init__(message)
        self.dialect = dialect
        self.supported_dialects = supported_dialects or []


class TranslationValidationError(DialectTranslationError):
    """转换结果验证异常。"""
    
    def __init__(
        self,
        message: str,
        translated_sql: Optional[str] = None,
        validation_errors: Optional[list] = None,
        **kwargs
    ):
        """
        初始化转换验证异常。
        
        Args:
            message: 错误信息
            translated_sql: 转换后的SQL
            validation_errors: 验证错误列表
            **kwargs: 其他参数
        """
        super().__init__(message, **kwargs)
        self.translated_sql = translated_sql
        self.validation_errors = validation_errors or []


class SQLGlotIntegrationError(DialectTranslationError):
    """SQLGlot库集成异常。"""
    
    def __init__(self, message: str, sqlglot_error: Optional[Exception] = None, **kwargs):
        """
        初始化SQLGlot集成异常。
        
        Args:
            message: 错误信息
            sqlglot_error: 原始SQLGlot异常
            **kwargs: 其他参数
        """
        super().__init__(message, **kwargs)
        self.sqlglot_error = sqlglot_error
        
        # 如果有原始异常，添加到详情中
        if sqlglot_error:
            self.details["sqlglot_error_type"] = type(sqlglot_error).__name__
            self.details["sqlglot_error_message"] = str(sqlglot_error)