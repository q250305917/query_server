"""
通用异常定义

定义应用中使用的所有自定义异常类型。
"""


class QueryAPIException(Exception):
    """应用基础异常"""
    pass


class ConfigurationError(QueryAPIException):
    """配置相关异常"""
    pass


class DataSourceError(QueryAPIException):
    """数据源相关异常"""
    pass


class ValidationError(QueryAPIException):
    """验证相关异常"""
    pass


class SecurityError(QueryAPIException):
    """安全相关异常"""
    pass