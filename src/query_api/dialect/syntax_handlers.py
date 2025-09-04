"""
特殊语法处理器。

处理不同数据库方言间的特殊语法转换，如ClickHouse的GLOBAL JOIN，
MySQL的特定函数等。
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple, Pattern
import re
import logging

from .base import SupportedDialect
from .exceptions import DialectTranslationError


class SyntaxHandler(ABC):
    """语法处理器抽象基类。"""
    
    def __init__(self, source_dialect: SupportedDialect, target_dialect: SupportedDialect):
        """
        初始化语法处理器。
        
        Args:
            source_dialect: 源方言
            target_dialect: 目标方言
        """
        self.source_dialect = source_dialect
        self.target_dialect = target_dialect
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    @abstractmethod
    def can_handle(self, sql: str) -> bool:
        """检查是否可以处理给定的SQL语句。"""
        pass
    
    @abstractmethod
    def transform(self, sql: str) -> Tuple[str, List[str]]:
        """
        转换SQL语句。
        
        Returns:
            (转换后的SQL, 警告列表)
        """
        pass


class ClickHouseGlobalJoinHandler(SyntaxHandler):
    """ClickHouse GLOBAL JOIN语法处理器。"""
    
    def __init__(self, source_dialect: SupportedDialect, target_dialect: SupportedDialect):
        super().__init__(source_dialect, target_dialect)
        
        # GLOBAL JOIN模式
        self.global_join_pattern = re.compile(
            r'\bGLOBAL\s+((?:LEFT|RIGHT|INNER|FULL)?\s*(?:OUTER\s+)?JOIN)\b',
            re.IGNORECASE
        )
    
    def can_handle(self, sql: str) -> bool:
        """检查是否包含GLOBAL JOIN。"""
        return bool(self.global_join_pattern.search(sql))
    
    def transform(self, sql: str) -> Tuple[str, List[str]]:
        """转换GLOBAL JOIN语法。"""
        warnings = []
        
        if self.target_dialect == SupportedDialect.CLICKHOUSE:
            # 目标是ClickHouse，保留GLOBAL JOIN
            return sql, warnings
        
        # 转换到其他方言，移除GLOBAL关键字
        def replace_global_join(match):
            join_type = match.group(1)
            warning = f"GLOBAL {join_type} converted to {join_type} - distributed query semantics may be lost"
            warnings.append(warning)
            return join_type
        
        transformed_sql = self.global_join_pattern.sub(replace_global_join, sql)
        
        return transformed_sql, warnings


class ClickHouseArrayJoinHandler(SyntaxHandler):
    """ClickHouse ARRAY JOIN语法处理器。"""
    
    def __init__(self, source_dialect: SupportedDialect, target_dialect: SupportedDialect):
        super().__init__(source_dialect, target_dialect)
        
        # ARRAY JOIN模式
        self.array_join_pattern = re.compile(
            r'\bARRAY\s+JOIN\s+([^\s,]+(?:\s*,\s*[^\s,]+)*)',
            re.IGNORECASE
        )
    
    def can_handle(self, sql: str) -> bool:
        """检查是否包含ARRAY JOIN。"""
        return bool(self.array_join_pattern.search(sql))
    
    def transform(self, sql: str) -> Tuple[str, List[str]]:
        """转换ARRAY JOIN语法。"""
        warnings = []
        
        if self.target_dialect == SupportedDialect.CLICKHOUSE:
            # 目标是ClickHouse，保留ARRAY JOIN
            return sql, warnings
        
        # 转换到其他方言
        if self.target_dialect == SupportedDialect.POSTGRESQL:
            # PostgreSQL可以用LATERAL JOIN和unnest()替代
            return self._convert_to_postgresql_lateral(sql, warnings)
        else:
            # 其他方言可能需要子查询或其他方法
            return self._convert_to_subquery(sql, warnings)
    
    def _convert_to_postgresql_lateral(self, sql: str, warnings: List[str]) -> str:
        """转换为PostgreSQL LATERAL JOIN语法。"""
        def replace_array_join(match):
            array_columns = match.group(1)
            warnings.append(f"ARRAY JOIN converted to LATERAL JOIN with unnest() for PostgreSQL")
            
            # 简化转换 - 实际应该更复杂
            return f"LATERAL JOIN unnest({array_columns}) AS arr_elem"
        
        return self.array_join_pattern.sub(replace_array_join, sql)
    
    def _convert_to_subquery(self, sql: str, warnings: List[str]) -> str:
        """转换为子查询形式。"""
        warnings.append("ARRAY JOIN cannot be directly converted - manual rewriting required")
        return sql


class MySQLLimitHandler(SyntaxHandler):
    """MySQL LIMIT语法处理器。"""
    
    def __init__(self, source_dialect: SupportedDialect, target_dialect: SupportedDialect):
        super().__init__(source_dialect, target_dialect)
        
        # MySQL LIMIT offset, count 模式
        self.mysql_limit_pattern = re.compile(
            r'\bLIMIT\s+(\d+)\s*,\s*(\d+)\b',
            re.IGNORECASE
        )
    
    def can_handle(self, sql: str) -> bool:
        """检查是否使用MySQL风格的LIMIT。"""
        return bool(self.mysql_limit_pattern.search(sql))
    
    def transform(self, sql: str) -> Tuple[str, List[str]]:
        """转换LIMIT语法。"""
        warnings = []
        
        if self.target_dialect == SupportedDialect.MYSQL:
            # 目标是MySQL，保留原语法
            return sql, warnings
        
        # 转换为标准LIMIT ... OFFSET ...语法
        def replace_limit(match):
            offset, count = match.groups()
            warnings.append(f"MySQL LIMIT {offset},{count} converted to LIMIT {count} OFFSET {offset}")
            return f"LIMIT {count} OFFSET {offset}"
        
        transformed_sql = self.mysql_limit_pattern.sub(replace_limit, sql)
        return transformed_sql, warnings


class MySQLIdentifierQuotingHandler(SyntaxHandler):
    """MySQL标识符引用处理器。"""
    
    def __init__(self, source_dialect: SupportedDialect, target_dialect: SupportedDialect):
        super().__init__(source_dialect, target_dialect)
        
        # 反引号标识符模式
        self.backtick_pattern = re.compile(r'`([^`]+)`')
        # 双引号标识符模式  
        self.doublequote_pattern = re.compile(r'"([^"]+)"')
    
    def can_handle(self, sql: str) -> bool:
        """检查是否包含标识符引用。"""
        return bool(self.backtick_pattern.search(sql) or self.doublequote_pattern.search(sql))
    
    def transform(self, sql: str) -> Tuple[str, List[str]]:
        """转换标识符引用语法。"""
        warnings = []
        
        if self.source_dialect == SupportedDialect.MYSQL and self.target_dialect == SupportedDialect.POSTGRESQL:
            # MySQL反引号 -> PostgreSQL双引号
            transformed_sql = self.backtick_pattern.sub(r'"\1"', sql)
            if transformed_sql != sql:
                warnings.append("MySQL backtick identifiers converted to PostgreSQL double quotes")
            return transformed_sql, warnings
        
        elif self.source_dialect == SupportedDialect.POSTGRESQL and self.target_dialect == SupportedDialect.MYSQL:
            # PostgreSQL双引号 -> MySQL反引号
            transformed_sql = self.doublequote_pattern.sub(r'`\1`', sql)
            if transformed_sql != sql:
                warnings.append("PostgreSQL double quote identifiers converted to MySQL backticks")
            return transformed_sql, warnings
        
        return sql, warnings


class FunctionMappingHandler(SyntaxHandler):
    """函数名映射处理器。"""
    
    def __init__(self, source_dialect: SupportedDialect, target_dialect: SupportedDialect):
        super().__init__(source_dialect, target_dialect)
        
        # 函数映射表
        self.function_mappings = self._get_function_mappings()
    
    def _get_function_mappings(self) -> Dict[Tuple[SupportedDialect, SupportedDialect], Dict[str, str]]:
        """获取函数映射表。"""
        return {
            # MySQL -> ClickHouse
            (SupportedDialect.MYSQL, SupportedDialect.CLICKHOUSE): {
                'CONCAT': 'concat',
                'SUBSTRING': 'substring',
                'LENGTH': 'length',
                'NOW()': 'now()',
                'UNIX_TIMESTAMP': 'toUnixTimestamp',
                'GROUP_CONCAT': 'arrayStringConcat',
            },
            
            # ClickHouse -> MySQL  
            (SupportedDialect.CLICKHOUSE, SupportedDialect.MYSQL): {
                'arrayStringConcat': 'GROUP_CONCAT',
                'toUnixTimestamp': 'UNIX_TIMESTAMP',
                'toStartOfMonth': 'DATE_FORMAT(%s, "%Y-%m-01")',
                'uniq': 'COUNT(DISTINCT %s)',
            },
            
            # MySQL -> PostgreSQL
            (SupportedDialect.MYSQL, SupportedDialect.POSTGRESQL): {
                'IFNULL': 'COALESCE',
                'CONCAT': 'CONCAT',
                'DATE_FORMAT': 'TO_CHAR',
                'STR_TO_DATE': 'TO_DATE',
            },
            
            # PostgreSQL -> MySQL
            (SupportedDialect.POSTGRESQL, SupportedDialect.MYSQL): {
                'COALESCE': 'IFNULL',
                'TO_CHAR': 'DATE_FORMAT',
                'TO_DATE': 'STR_TO_DATE',
                'EXTRACT': 'DATE_PART',
            }
        }
    
    def can_handle(self, sql: str) -> bool:
        """检查是否包含需要映射的函数。"""
        mappings = self.function_mappings.get((self.source_dialect, self.target_dialect), {})
        
        for source_func in mappings.keys():
            if re.search(r'\b' + re.escape(source_func) + r'\b', sql, re.IGNORECASE):
                return True
        
        return False
    
    def transform(self, sql: str) -> Tuple[str, List[str]]:
        """转换函数名。"""
        warnings = []
        mappings = self.function_mappings.get((self.source_dialect, self.target_dialect), {})
        
        if not mappings:
            return sql, warnings
        
        transformed_sql = sql
        
        for source_func, target_func in mappings.items():
            pattern = r'\b' + re.escape(source_func) + r'\b'
            if re.search(pattern, transformed_sql, re.IGNORECASE):
                transformed_sql = re.sub(pattern, target_func, transformed_sql, flags=re.IGNORECASE)
                warnings.append(f"Function {source_func} mapped to {target_func}")
        
        return transformed_sql, warnings


class SyntaxProcessor:
    """语法处理器管理器。"""
    
    def __init__(self, source_dialect: SupportedDialect, target_dialect: SupportedDialect):
        """
        初始化语法处理器。
        
        Args:
            source_dialect: 源方言
            target_dialect: 目标方言
        """
        self.source_dialect = source_dialect
        self.target_dialect = target_dialect
        self.logger = logging.getLogger(__name__ + ".SyntaxProcessor")
        
        # 初始化处理器链
        self.handlers = self._create_handlers()
    
    def _create_handlers(self) -> List[SyntaxHandler]:
        """创建处理器链。"""
        handlers = []
        
        # 添加各种语法处理器
        handlers.append(ClickHouseGlobalJoinHandler(self.source_dialect, self.target_dialect))
        handlers.append(ClickHouseArrayJoinHandler(self.source_dialect, self.target_dialect))
        handlers.append(MySQLLimitHandler(self.source_dialect, self.target_dialect))
        handlers.append(MySQLIdentifierQuotingHandler(self.source_dialect, self.target_dialect))
        handlers.append(FunctionMappingHandler(self.source_dialect, self.target_dialect))
        
        return handlers
    
    def process(self, sql: str) -> Tuple[str, List[str]]:
        """
        处理SQL语法转换。
        
        Args:
            sql: 原始SQL
            
        Returns:
            (转换后的SQL, 所有警告列表)
        """
        current_sql = sql
        all_warnings = []
        
        for handler in self.handlers:
            if handler.can_handle(current_sql):
                try:
                    current_sql, warnings = handler.transform(current_sql)
                    all_warnings.extend(warnings)
                    
                    self.logger.debug(
                        f"Applied {handler.__class__.__name__}: {len(warnings)} warnings"
                    )
                except Exception as e:
                    self.logger.error(f"Handler {handler.__class__.__name__} failed: {e}")
                    # 继续处理，不中断整个转换过程
        
        return current_sql, all_warnings