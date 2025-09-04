"""
特定数据库方言适配器实现。

为不同数据库方言提供专门的适配器，处理方言特定的转换逻辑。
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, Tuple
import re
import logging

from .base import DialectTranslator, TranslationResult, DialectConfig, SupportedDialect
from .sqlglot_translator import SQLGlotTranslator
from .exceptions import DialectTranslationError, UnsupportedDialectError


class DialectAdapter(ABC):
    """方言适配器抽象基类。"""
    
    def __init__(self, dialect: SupportedDialect):
        """
        初始化方言适配器。
        
        Args:
            dialect: 支持的方言
        """
        self.dialect = dialect
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        
    @abstractmethod
    def get_dialect_features(self) -> Dict[str, Any]:
        """获取方言特性信息。"""
        pass
    
    @abstractmethod
    def preprocess_sql(self, sql: str) -> str:
        """预处理SQL，处理方言特定语法。"""
        pass
    
    @abstractmethod
    def postprocess_sql(self, sql: str) -> str:
        """后处理SQL，应用方言特定优化。"""
        pass
    
    @abstractmethod
    def validate_dialect_specific(self, sql: str) -> List[str]:
        """验证方言特定语法，返回警告列表。"""
        pass


class StandardAdapter(DialectAdapter):
    """标准SQL适配器。"""
    
    def __init__(self):
        super().__init__(SupportedDialect.STANDARD)
    
    def get_dialect_features(self) -> Dict[str, Any]:
        """获取标准SQL特性。"""
        return {
            "name": "Standard SQL",
            "version": "SQL-92/99",
            "features": [
                "SELECT", "FROM", "WHERE", "JOIN", "GROUP BY", 
                "HAVING", "ORDER BY", "LIMIT", "UNION", "CTE"
            ],
            "limitations": [
                "No vendor-specific functions",
                "Basic window function support"
            ]
        }
    
    def preprocess_sql(self, sql: str) -> str:
        """标准SQL预处理（基本清理）。"""
        # 移除多余空白字符
        sql = re.sub(r'\s+', ' ', sql.strip())
        return sql
    
    def postprocess_sql(self, sql: str) -> str:
        """标准SQL后处理。"""
        # 格式化输出
        return sql.strip()
    
    def validate_dialect_specific(self, sql: str) -> List[str]:
        """标准SQL验证。"""
        warnings = []
        
        # 检查是否使用了方言特定函数
        vendor_functions = [
            'IFNULL', 'ISNULL', 'COALESCE',  # NULL处理
            'CONCAT_WS', 'GROUP_CONCAT',      # 字符串函数
            'LIMIT', 'TOP', 'ROWNUM'          # 分页语法
        ]
        
        sql_upper = sql.upper()
        for func in vendor_functions:
            if func in sql_upper:
                warnings.append(f"Function {func} may not be portable across databases")
        
        return warnings


class MySQLAdapter(DialectAdapter):
    """MySQL方言适配器。"""
    
    def __init__(self):
        super().__init__(SupportedDialect.MYSQL)
        
        # MySQL特定的函数映射
        self.function_mappings = {
            # 字符串函数
            'CONCAT_WS': 'CONCAT_WS',
            'GROUP_CONCAT': 'GROUP_CONCAT',
            'SUBSTRING_INDEX': 'SUBSTRING_INDEX',
            
            # 日期函数
            'DATE_FORMAT': 'DATE_FORMAT',
            'STR_TO_DATE': 'STR_TO_DATE',
            'UNIX_TIMESTAMP': 'UNIX_TIMESTAMP',
            
            # 数学函数
            'RAND': 'RAND',
            'ROUND': 'ROUND'
        }
    
    def get_dialect_features(self) -> Dict[str, Any]:
        """获取MySQL特性。"""
        return {
            "name": "MySQL",
            "version": "8.0+",
            "features": [
                "SELECT", "FROM", "WHERE", "JOIN", "GROUP BY", "HAVING",
                "ORDER BY", "LIMIT", "UNION", "CTE", "WINDOW_FUNCTIONS",
                "JSON_FUNCTIONS", "FULL_TEXT_SEARCH", "SPATIAL_INDEX"
            ],
            "mysql_specific": [
                "LIMIT offset, count syntax",
                "Backtick identifier quoting",
                "GROUP_CONCAT function",
                "ON DUPLICATE KEY UPDATE"
            ],
            "limitations": [
                "No array data types",
                "Limited window function support (older versions)",
                "No FULL OUTER JOIN"
            ]
        }
    
    def preprocess_sql(self, sql: str) -> str:
        """MySQL SQL预处理。"""
        # 标准化标识符引用 (backticks)
        sql = self._normalize_mysql_identifiers(sql)
        
        # 处理MySQL特定的LIMIT语法
        sql = self._normalize_mysql_limit(sql)
        
        # 处理MySQL特定的JOIN语法
        sql = self._normalize_mysql_joins(sql)
        
        return sql.strip()
    
    def postprocess_sql(self, sql: str) -> str:
        """MySQL SQL后处理。"""
        # 确保使用backticks引用标识符
        sql = self._apply_mysql_identifier_quoting(sql)
        
        # 优化MySQL特定语法
        sql = self._optimize_mysql_syntax(sql)
        
        return sql
    
    def validate_dialect_specific(self, sql: str) -> List[str]:
        """MySQL特定验证。"""
        warnings = []
        sql_upper = sql.upper()
        
        # 检查不支持的JOIN类型
        if 'FULL OUTER JOIN' in sql_upper:
            warnings.append("FULL OUTER JOIN is not supported in MySQL")
        
        # 检查LIMIT语法
        limit_pattern = r'LIMIT\s+(\d+)\s*,\s*(\d+)'
        if re.search(limit_pattern, sql_upper):
            warnings.append("MySQL LIMIT offset,count syntax detected - consider using LIMIT count OFFSET offset")
        
        # 检查字符集和排序规则
        if re.search(r'CHARACTER\s+SET|COLLATE', sql_upper):
            warnings.append("Character set and collation specifications are MySQL-specific")
        
        return warnings
    
    def _normalize_mysql_identifiers(self, sql: str) -> str:
        """标准化MySQL标识符引用。"""
        # 将双引号标识符转换为backticks（如果需要）
        # 这里简化处理，实际应该更复杂的解析
        return sql
    
    def _normalize_mysql_limit(self, sql: str) -> str:
        """标准化MySQL LIMIT语法。"""
        # 转换 LIMIT offset, count 为 LIMIT count OFFSET offset
        pattern = r'LIMIT\s+(\d+)\s*,\s*(\d+)'
        def replace_limit(match):
            offset, count = match.groups()
            return f'LIMIT {count} OFFSET {offset}'
        
        return re.sub(pattern, replace_limit, sql, flags=re.IGNORECASE)
    
    def _normalize_mysql_joins(self, sql: str) -> str:
        """标准化MySQL JOIN语法。"""
        # MySQL支持简化的JOIN语法，这里标准化为显式语法
        return sql
    
    def _apply_mysql_identifier_quoting(self, sql: str) -> str:
        """应用MySQL风格的标识符引用。"""
        # 简化实现 - 实际应该解析SQL AST
        return sql
    
    def _optimize_mysql_syntax(self, sql: str) -> str:
        """优化MySQL特定语法。"""
        # 应用MySQL特定的查询优化
        return sql


class ClickHouseAdapter(DialectAdapter):
    """ClickHouse方言适配器。"""
    
    def __init__(self):
        super().__init__(SupportedDialect.CLICKHOUSE)
        
        # ClickHouse特定函数映射
        self.function_mappings = {
            # 数组函数
            'arrayJoin': 'arrayJoin',
            'arrayMap': 'arrayMap',
            'arrayFilter': 'arrayFilter',
            'arrayReduce': 'arrayReduce',
            
            # 字符串函数
            'splitByChar': 'splitByChar',
            'extractAll': 'extractAll',
            
            # 聚合函数
            'uniq': 'uniq',
            'uniqHLL12': 'uniqHLL12',
            'quantile': 'quantile',
            
            # 时间函数
            'toYYYYMM': 'toYYYYMM',
            'toStartOfMonth': 'toStartOfMonth'
        }
        
        # ClickHouse特定语法模式
        self.clickhouse_patterns = {
            'global_join': r'\bGLOBAL\s+(LEFT|RIGHT|INNER|FULL)?\s*JOIN\b',
            'array_join': r'\bARRAY\s+JOIN\b',
            'final_modifier': r'\bFINAL\b',
            'sample_clause': r'\bSAMPLE\b',
        }
    
    def get_dialect_features(self) -> Dict[str, Any]:
        """获取ClickHouse特性。"""
        return {
            "name": "ClickHouse",
            "version": "21.0+",
            "features": [
                "SELECT", "FROM", "WHERE", "JOIN", "GROUP BY", "HAVING",
                "ORDER BY", "LIMIT", "UNION", "CTE", "WINDOW_FUNCTIONS",
                "ARRAY_FUNCTIONS", "MATERIALIZED_VIEWS", "DISTRIBUTED_QUERIES"
            ],
            "clickhouse_specific": [
                "GLOBAL JOIN for distributed queries",
                "ARRAY JOIN clause",
                "FINAL modifier",
                "SAMPLE clause",
                "Extensive array functions",
                "Approximate aggregation functions",
                "TTL expressions"
            ],
            "limitations": [
                "No UPDATE/DELETE operations",
                "Limited transaction support", 
                "Different NULL handling",
                "No foreign key constraints"
            ]
        }
    
    def preprocess_sql(self, sql: str) -> str:
        """ClickHouse SQL预处理。"""
        # 处理ClickHouse特定的GLOBAL JOIN
        sql = self._handle_global_joins(sql)
        
        # 处理ARRAY JOIN语法
        sql = self._handle_array_joins(sql)
        
        # 处理FINAL修饰符
        sql = self._handle_final_modifier(sql)
        
        return sql.strip()
    
    def postprocess_sql(self, sql: str) -> str:
        """ClickHouse SQL后处理。"""
        # 应用ClickHouse特定的优化
        sql = self._optimize_clickhouse_syntax(sql)
        
        # 确保ClickHouse函数名正确
        sql = self._apply_clickhouse_functions(sql)
        
        return sql
    
    def validate_dialect_specific(self, sql: str) -> List[str]:
        """ClickHouse特定验证。"""
        warnings = []
        sql_upper = sql.upper()
        
        # 检查UPDATE/DELETE操作
        if re.search(r'\b(UPDATE|DELETE)\b', sql_upper):
            warnings.append("UPDATE/DELETE operations are not supported in ClickHouse")
        
        # 检查事务相关语句
        if re.search(r'\b(BEGIN|COMMIT|ROLLBACK|TRANSACTION)\b', sql_upper):
            warnings.append("Transaction statements are not supported in ClickHouse")
        
        # 检查外键约束
        if re.search(r'\bFOREIGN\s+KEY\b', sql_upper):
            warnings.append("Foreign key constraints are not supported in ClickHouse")
        
        # 检查GLOBAL JOIN的使用
        if re.search(self.clickhouse_patterns['global_join'], sql, re.IGNORECASE):
            warnings.append("GLOBAL JOIN detected - ensure it's needed for distributed queries")
        
        return warnings
    
    def _handle_global_joins(self, sql: str) -> str:
        """处理ClickHouse GLOBAL JOIN语法。"""
        # 保留GLOBAL JOIN语法（这是ClickHouse特有的）
        return sql
    
    def _handle_array_joins(self, sql: str) -> str:
        """处理ClickHouse ARRAY JOIN语法。"""
        # 保留ARRAY JOIN语法
        return sql
    
    def _handle_final_modifier(self, sql: str) -> str:
        """处理ClickHouse FINAL修饰符。"""
        # 保留FINAL修饰符
        return sql
    
    def _optimize_clickhouse_syntax(self, sql: str) -> str:
        """优化ClickHouse特定语法。"""
        # 应用ClickHouse查询优化建议
        return sql
    
    def _apply_clickhouse_functions(self, sql: str) -> str:
        """应用ClickHouse函数名映射。"""
        # 确保使用正确的ClickHouse函数名
        result = sql
        for standard_func, ch_func in self.function_mappings.items():
            pattern = r'\b' + re.escape(standard_func) + r'\b'
            result = re.sub(pattern, ch_func, result, flags=re.IGNORECASE)
        return result


class PostgreSQLAdapter(DialectAdapter):
    """PostgreSQL方言适配器。"""
    
    def __init__(self):
        super().__init__(SupportedDialect.POSTGRESQL)
    
    def get_dialect_features(self) -> Dict[str, Any]:
        """获取PostgreSQL特性。"""
        return {
            "name": "PostgreSQL", 
            "version": "12.0+",
            "features": [
                "SELECT", "FROM", "WHERE", "JOIN", "GROUP BY", "HAVING",
                "ORDER BY", "LIMIT", "UNION", "CTE", "WINDOW_FUNCTIONS",
                "JSON_OPERATORS", "LATERAL_JOIN", "RECURSIVE_CTE",
                "ARRAY_TYPES", "JSONB", "FULL_TEXT_SEARCH"
            ],
            "postgresql_specific": [
                "Double quote identifier quoting",
                "JSON and JSONB operators",
                "LATERAL JOIN support",
                "Recursive CTE support",
                "Array data types",
                "Generate_series function"
            ],
            "limitations": [
                "Different regex syntax",
                "Case-sensitive identifiers",
                "Different date/time functions"
            ]
        }
    
    def preprocess_sql(self, sql: str) -> str:
        """PostgreSQL预处理。"""
        return sql.strip()
    
    def postprocess_sql(self, sql: str) -> str:
        """PostgreSQL后处理。"""
        return sql
    
    def validate_dialect_specific(self, sql: str) -> List[str]:
        """PostgreSQL特定验证。"""
        warnings = []
        # PostgreSQL特定验证逻辑
        return warnings