"""
CTE (Common Table Expression) 构建器

处理WITH子句的SQL生成，支持普通CTE和递归CTE。
"""

from typing import Dict, Any, Tuple, List
from ..models.cte import WithClause, CteDefinition, CteColumnSpec
from ..models.query import QueryObject
from .base import BaseQueryBuilder, DatabaseDialect
from .recursive_cte_helper import RecursiveCteHelper


class CteBuilder:
    """
    CTE构建器，负责生成WITH子句的SQL。
    
    支持功能：
    - 普通CTE定义
    - 递归CTE（WITH RECURSIVE）
    - 显式列定义
    - CTE相互引用验证
    - 物化提示（MATERIALIZED/NOT MATERIALIZED）
    """
    
    def __init__(self, quote_identifiers: bool = True, dialect: DatabaseDialect = DatabaseDialect.STANDARD):
        """
        初始化CTE构建器。
        
        Args:
            quote_identifiers: 是否自动引用标识符
            dialect: 数据库方言
        """
        self.dialect = dialect
        self.quote_identifiers = quote_identifiers
        self._current_cte_context = set()  # 用于跟踪当前可用的CTE名称
        self.recursive_helper = RecursiveCteHelper(dialect)  # 递归CTE助手
        self._parameters = {}  # 参数字典
    
    def _reset(self):
        """重置构建器状态"""
        self._parameters.clear()
        self._current_cte_context.clear()
    
    def _quote_identifier(self, identifier: str) -> str:
        """引用标识符"""
        if self.quote_identifiers and not self._is_quoted(identifier):
            return f'"{identifier}"'
        return identifier
    
    def _is_quoted(self, identifier: str) -> bool:
        """检查标识符是否已被引用"""
        return (identifier.startswith('"') and identifier.endswith('"')) or \
               (identifier.startswith('`') and identifier.endswith('`'))
    
    def _add_parameter(self, value: Any, prefix: str = "param") -> str:
        """添加参数"""
        param_name = f"{prefix}_{len(self._parameters)}"
        self._parameters[param_name] = value
        return param_name
    
    def build(self, with_clause: WithClause) -> Tuple[str, Dict[str, Any]]:
        """
        构建WITH子句SQL。
        
        Args:
            with_clause: WITH子句模型
            
        Returns:
            元组 (WITH子句SQL, 参数字典)
        """
        self._reset()
        
        if not with_clause.ctes:
            return "", {}
        
        # 生成WITH关键字
        with_keyword = "WITH RECURSIVE" if with_clause.has_recursive_cte() else "WITH"
        
        # 构建每个CTE
        cte_clauses = []
        for cte in with_clause.ctes:
            cte_sql, cte_params = self._build_single_cte(cte)
            cte_clauses.append(cte_sql)
            self._parameters.update(cte_params)
            
            # 添加到当前CTE上下文中（后续CTE可以引用）
            self._current_cte_context.add(cte.name)
        
        # 组合所有CTE定义（使用空格连接，去除换行）
        ctes_sql = ", ".join(cte_clauses)
        full_sql = f"{with_keyword} {ctes_sql}"
        
        return full_sql, self._parameters
    
    def _build_single_cte(self, cte: CteDefinition) -> Tuple[str, Dict[str, Any]]:
        """
        构建单个CTE定义。
        
        Args:
            cte: CTE定义模型
            
        Returns:
            元组 (CTE SQL, 参数字典)
        """
        cte_params = {}
        
        # 构建CTE名称部分
        cte_name = self._quote_identifier(cte.name) if self.quote_identifiers else cte.name
        
        # 添加显式列定义（如果有）
        columns_part = ""
        if cte.has_explicit_columns():
            column_names = []
            for col in cte.columns:
                col_name = self._quote_identifier(col.name) if self.quote_identifiers else col.name
                column_names.append(col_name)
            columns_part = f" ({', '.join(column_names)})"
        
        # 添加物化提示（如果支持）
        materialized_hint = self._build_materialized_hint(cte)
        
        # 构建查询部分
        query_sql, query_params = self._build_cte_query(cte)
        cte_params.update(query_params)
        
        # 组合CTE定义（单行格式，去除换行和缩进）
        cte_sql = f"{cte_name}{columns_part}{materialized_hint} AS ({query_sql})"
        
        return cte_sql, cte_params
    
    def _build_materialized_hint(self, cte: CteDefinition) -> str:
        """
        构建物化提示（MATERIALIZED/NOT MATERIALIZED）。
        
        Args:
            cte: CTE定义
            
        Returns:
            物化提示字符串
        """
        if cte.materialized is None:
            return ""
        
        # 检查数据库是否支持物化提示
        if self.dialect in [DatabaseDialect.POSTGRESQL, DatabaseDialect.CLICKHOUSE]:
            return " MATERIALIZED" if cte.materialized else " NOT MATERIALIZED"
        
        # 其他数据库不支持，忽略提示
        return ""
    
    def _build_cte_query(self, cte: CteDefinition) -> Tuple[str, Dict[str, Any]]:
        """
        构建CTE的查询部分。
        
        Args:
            cte: CTE定义
            
        Returns:
            元组 (查询SQL, 参数字典)
        """
        if isinstance(cte.query, str):
            # 简单的字符串查询
            return cte.query, {}
        
        elif isinstance(cte.query, QueryObject):
            # QueryObject查询 - 需要递归调用SQL构建器
            # 这里需要导入SQLBuilder，但为避免循环导入，使用延迟导入
            from .sql_builder import SQLBuilder
            
            sql_builder = SQLBuilder(self.dialect)
            result = sql_builder.build_query(cte.query)
            
            return result.query.sql, result.query.parameters
        
        else:
            raise ValueError(f"不支持的CTE查询类型: {type(cte.query)}")
    
    def validate_cte_references(self, with_clause: WithClause, main_query_tables: List[str]) -> List[str]:
        """
        验证CTE引用的完整性。
        
        Args:
            with_clause: WITH子句
            main_query_tables: 主查询中引用的表名
            
        Returns:
            验证警告列表
        """
        warnings = []
        available_ctes = set()
        
        for cte in with_clause.ctes:
            # 检查CTE查询中的引用
            if isinstance(cte.query, str):
                cte_warnings = self._validate_string_query_references(cte, available_ctes)
                warnings.extend(cte_warnings)
            
            # 添加到可用CTE集合
            available_ctes.add(cte.name)
        
        # 检查主查询是否引用了不存在的CTE
        for table_name in main_query_tables:
            if table_name in with_clause.get_cte_names():
                continue  # CTE引用正确
            # 这里可以添加更多验证逻辑
        
        return warnings
    
    def _validate_string_query_references(self, cte: CteDefinition, available_ctes: set) -> List[str]:
        """
        验证字符串查询中的CTE引用。
        
        Args:
            cte: CTE定义
            available_ctes: 当前可用的CTE名称集合
            
        Returns:
            验证警告列表
        """
        warnings = []
        
        if not isinstance(cte.query, str):
            return warnings
        
        query_upper = cte.query.upper()
        
        # 简单的引用检查（实际实现需要完整的SQL解析）
        for available_cte in available_ctes:
            cte_pattern = f" {available_cte.upper()} "
            if cte_pattern in f" {query_upper} ":
                # 找到有效引用
                continue
        
        # 检查是否引用了不存在的CTE或后定义的CTE
        # 这里只是简化实现，实际需要完整的SQL解析器
        
        return warnings
    
    def build_recursive_cte_template(self, cte_name: str, columns: List[str], 
                                   anchor_query: str, recursive_query: str) -> str:
        """
        构建递归CTE模板。
        
        Args:
            cte_name: CTE名称
            columns: 列名列表
            anchor_query: 锚定查询（基础查询）
            recursive_query: 递归查询
            
        Returns:
            递归CTE的SQL字符串
        """
        quoted_name = self._quote_identifier(cte_name) if self.quote_identifiers else cte_name
        
        # 构建列定义
        columns_part = ""
        if columns:
            quoted_columns = []
            for col in columns:
                quoted_col = self._quote_identifier(col) if self.quote_identifiers else col
                quoted_columns.append(quoted_col)
            columns_part = f" ({', '.join(quoted_columns)})"
        
        # 构建递归CTE
        template = f"""WITH RECURSIVE {quoted_name}{columns_part} AS (
    {anchor_query}
    UNION ALL
    {recursive_query}
)"""
        
        return template
    
    def estimate_cte_complexity(self, with_clause: WithClause) -> int:
        """
        估算CTE的复杂度。
        
        Args:
            with_clause: WITH子句
            
        Returns:
            复杂度评分（1-10）
        """
        complexity = 1
        
        # 基础复杂度：CTE数量
        complexity += len(with_clause.ctes)
        
        # 递归CTE增加复杂度
        if with_clause.has_recursive_cte():
            complexity += 3
        
        # 相互引用增加复杂度
        for cte in with_clause.ctes:
            if isinstance(cte.query, str):
                # 检查是否引用其他CTE（简化检查）
                for other_cte in with_clause.ctes:
                    if other_cte.name != cte.name and other_cte.name.upper() in cte.query.upper():
                        complexity += 1
        
        return min(complexity, 10)  # 最大复杂度为10
    
    def get_cte_dependencies(self, with_clause: WithClause) -> Dict[str, List[str]]:
        """
        分析CTE的依赖关系。
        
        Args:
            with_clause: WITH子句
            
        Returns:
            依赖关系字典，键为CTE名称，值为其依赖的CTE名称列表
        """
        dependencies = {}
        cte_names = with_clause.get_cte_names()
        
        for cte in with_clause.ctes:
            cte_deps = []
            
            if isinstance(cte.query, str):
                query_upper = cte.query.upper()
                
                # 检查对其他CTE的引用（简化实现）
                for other_cte_name in cte_names:
                    if other_cte_name != cte.name:
                        # 简单的字符串匹配检查
                        if f" {other_cte_name.upper()} " in f" {query_upper} ":
                            cte_deps.append(other_cte_name)
            
            dependencies[cte.name] = cte_deps
        
        return dependencies
    
    def validate_recursive_ctes(self, with_clause: WithClause) -> List[str]:
        """
        验证递归CTE的定义和兼容性。
        
        Args:
            with_clause: WITH子句
            
        Returns:
            验证警告和建议列表
        """
        all_warnings = []
        
        for cte in with_clause.ctes:
            if cte.recursive:
                warnings = self.recursive_helper.validate_recursive_cte(cte)
                all_warnings.extend([f"CTE '{cte.name}': {w}" for w in warnings])
                
                # 添加优化建议
                suggestions = self.recursive_helper.suggest_optimizations(cte)
                all_warnings.extend([f"CTE '{cte.name}' 优化建议: {s}" for s in suggestions])
        
        return all_warnings
    
    def build_enhanced(self, with_clause: WithClause, validate_recursion: bool = True) -> Tuple[str, Dict[str, Any], List[str]]:
        """
        增强的CTE构建方法，包含验证和优化建议。
        
        Args:
            with_clause: WITH子句模型
            validate_recursion: 是否验证递归CTE
            
        Returns:
            元组 (WITH子句SQL, 参数字典, 警告列表)
        """
        sql, params = self.build(with_clause)
        warnings = []
        
        if validate_recursion:
            recursive_warnings = self.validate_recursive_ctes(with_clause)
            warnings.extend(recursive_warnings)
        
        return sql, params, warnings