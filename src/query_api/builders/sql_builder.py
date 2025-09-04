"""
Main SQL builder implementation.

Provides a complete SQL query builder that combines all clause builders
to generate full SQL queries from QueryObject models.
"""

from typing import Dict, Any, List
from ..models import QueryObject, OrderByClause, PaginationClause
from ..models.enums import SortDirection

from .base import BaseQueryBuilder, QueryResult, ParameterizedQuery, DatabaseDialect
from .select import SelectBuilder
from .from_builder import FromBuilder
from .where import WhereBuilder
from .join_builder import JoinBuilder
from .group_by_builder import GroupByBuilder
from .having_builder import HavingBuilder
from .cte_builder import CteBuilder


class SQLBuilder(BaseQueryBuilder):
    """
    Complete SQL query builder.
    
    Combines all clause builders to generate full SQL queries with
    proper parameterization and security measures.
    """
    
    def __init__(self, dialect: DatabaseDialect = DatabaseDialect.STANDARD):
        """
        Initialize SQL builder.
        
        Args:
            dialect: Database dialect for SQL generation
        """
        super().__init__(dialect)
        self.cte_builder = CteBuilder(quote_identifiers=True, dialect=dialect)
        self.select_builder = SelectBuilder(quote_identifiers=True)
        self.from_builder = FromBuilder(quote_identifiers=True) 
        self.where_builder = WhereBuilder(quote_identifiers=True)
        self.join_builder = JoinBuilder(quote_identifiers=True, dialect=dialect)
        self.group_by_builder = GroupByBuilder(quote_identifiers=True)
        self.having_builder = HavingBuilder(quote_identifiers=True)
    
    def build_query(self, query_object: QueryObject) -> QueryResult:
        """
        Build complete SQL query from QueryObject.
        
        Args:
            query_object: Complete query definition
            
        Returns:
            QueryResult with generated SQL and metadata
        """
        self._reset()
        
        sql_parts = []
        
        # Build WITH clause first if present
        if query_object.with_clause:
            with_sql, with_params = self.cte_builder.build(query_object.with_clause)
            sql_parts.append(with_sql)
            self._parameters.update(with_params)
        
        # Build individual clauses
        select_sql = self.build_select_clause(query_object.select)
        from_sql = self.build_from_clause(query_object.from_clause)
        
        sql_parts.extend([select_sql, from_sql])
        
        # Add JOIN clauses if present
        if query_object.joins:
            if isinstance(query_object.joins, list):
                # 新格式：创建临时的JoinsClause来兼容现有的构建器
                from ..models.joins import JoinsClause
                joins_clause = JoinsClause(joins=query_object.joins)
                join_sql, join_params = self.join_builder.build(joins_clause)
                sql_parts.append(join_sql)
                self._parameters.update(join_params)
            else:
                # 旧格式：直接使用JoinsClause对象
                join_sql, join_params = self.join_builder.build(query_object.joins)
                sql_parts.append(join_sql)
                self._parameters.update(join_params)
        
        # Add WHERE clause if present
        if query_object.where:
            where_sql, where_params = self.where_builder.build(query_object.where)
            sql_parts.append(where_sql)
            self._parameters.update(where_params)
        
        # Add GROUP BY clause if present
        if query_object.group_by:
            group_by_sql = self.build_group_by_clause(query_object.group_by)
            if group_by_sql:
                sql_parts.append(group_by_sql)
        
        # Add HAVING clause if present
        if query_object.having:
            having_sql, having_params = self.build_having_clause(query_object.having)
            if having_sql:
                sql_parts.append(having_sql)
                self._parameters.update(having_params)
        
        # Add ORDER BY clause if present
        if query_object.order_by:
            order_by_sql = self.build_order_by_clause(query_object.order_by)
            sql_parts.append(order_by_sql)
        
        # Add LIMIT/OFFSET clause if present
        if query_object.pagination:
            limit_sql = self.build_limit_clause(query_object.pagination)
            if limit_sql:
                sql_parts.append(limit_sql)
        
        # Combine all parts (使用空格连接，避免换行)
        full_sql = " ".join(sql_parts)
        
        # Create parameterized query
        param_query = ParameterizedQuery(
            sql=full_sql,
            parameters=self._parameters,
            parameter_order=list(self._parameters.keys())
        )
        
        # Get referenced tables
        tables = query_object.get_referenced_tables()
        self._tables_referenced.extend(tables)
        
        # Estimate complexity
        complexity = self.estimate_query_complexity(query_object)
        
        return QueryResult(
            query=param_query,
            dialect=self.dialect,
            tables_referenced=self._tables_referenced,
            estimated_complexity=complexity
        )
    
    def build_select_clause(self, select_clause) -> str:
        """
        Build SELECT clause.
        
        Args:
            select_clause: SelectClause model
            
        Returns:
            SQL SELECT clause
        """
        return self.select_builder.build(select_clause)
    
    def build_from_clause(self, from_clause) -> str:
        """
        Build FROM clause.
        
        Args:
            from_clause: FromClause model
            
        Returns:
            SQL FROM clause
        """
        return self.from_builder.build(from_clause)
    
    def build_where_clause(self, where_clause) -> str:
        """
        Build WHERE clause.
        
        Args:
            where_clause: WhereClause model
            
        Returns:
            SQL WHERE clause
        """
        where_sql, where_params = self.where_builder.build(where_clause)
        self._parameters.update(where_params)
        return where_sql
    
    def build_group_by_clause(self, group_by_clause) -> str:
        """
        Build GROUP BY clause.
        
        Args:
            group_by_clause: GroupByClause model
            
        Returns:
            SQL GROUP BY clause
        """
        return self.group_by_builder.build(group_by_clause)
    
    def build_having_clause(self, having_clause) -> tuple[str, dict]:
        """
        Build HAVING clause.
        
        Args:
            having_clause: HavingClause model
            
        Returns:
            Tuple of (SQL HAVING clause, parameters dict)
        """
        return self.having_builder.build(having_clause)
    
    def build_order_by_clause(self, order_by_clause: OrderByClause) -> str:
        """
        Build ORDER BY clause.
        
        Args:
            order_by_clause: OrderByClause model
            
        Returns:
            SQL ORDER BY clause
        """
        if not order_by_clause.fields:
            return ""
        
        order_items = []
        for field in order_by_clause.fields:
            field_name = field.field
            
            # Quote identifier if needed
            if not self._is_expression(field_name):
                field_name = self._quote_identifier(field_name)
            
            direction = "ASC" if field.direction == SortDirection.ASC else "DESC"
            
            # Handle NULL ordering if specified
            null_clause = ""
            if field.nulls_first is not None:
                null_clause = " NULLS FIRST" if field.nulls_first else " NULLS LAST"
            
            order_items.append(f"{field_name} {direction}{null_clause}")
        
        return "ORDER BY " + ", ".join(order_items)
    
    def build_limit_clause(self, pagination_clause: PaginationClause) -> str:
        """
        Build LIMIT/OFFSET clause.
        
        Args:
            pagination_clause: PaginationClause model
            
        Returns:
            SQL LIMIT/OFFSET clause
        """
        if not pagination_clause.has_pagination():
            return ""
        
        parts = []
        
        # Add LIMIT if specified
        if pagination_clause.limit is not None:
            limit_param = self._add_parameter(pagination_clause.limit, "limit")
            parts.append(f"LIMIT :{limit_param}")
        
        # Add OFFSET if specified
        if pagination_clause.offset is not None:
            offset_param = self._add_parameter(pagination_clause.offset, "offset")
            parts.append(f"OFFSET :{offset_param}")
        
        return " ".join(parts)
    
    def _is_expression(self, field_name: str) -> bool:
        """
        Check if field name is an expression rather than simple identifier.
        
        Args:
            field_name: Field name to check
            
        Returns:
            True if field appears to be an expression
        """
        # Simple heuristic: contains function calls or operators
        expression_indicators = ["(", ")", "+", "-", "*", "/", " "]
        return any(indicator in field_name for indicator in expression_indicators)
    
    def estimate_query_complexity(self, query_object: QueryObject) -> int:
        """
        估算查询复杂度（增强版，支持CTE）。
        
        Args:
            query_object: 要分析的查询对象
            
        Returns:
            复杂度评分（1-10，1=简单，10=非常复杂）
        """
        complexity = 1
        
        # CTE复杂度（具有较高权重）
        if query_object.with_clause:
            cte_complexity = self.cte_builder.estimate_cte_complexity(query_object.with_clause)
            complexity += cte_complexity
        
        # 基础复杂度：SELECT字段数量
        complexity += len(query_object.select.fields) // 5
        
        # JOIN复杂度
        if query_object.joins:
            if isinstance(query_object.joins, list):
                # 新格式：直接是JoinClause列表
                complexity += len(query_object.joins) * 2
            else:
                # 旧格式：JoinsClause对象
                complexity += len(query_object.joins.joins) * 2
        
        # WHERE条件复杂度
        if query_object.where:
            where_conditions = query_object.where.flatten_conditions()
            complexity += len(where_conditions) // 3
        
        # GROUP BY复杂度
        if query_object.group_by:
            complexity += len(query_object.group_by.fields) // 2
        
        # HAVING复杂度
        if query_object.having:
            having_conditions = query_object.having.flatten_conditions()
            complexity += len(having_conditions) // 2
        
        # ORDER BY复杂度
        if query_object.order_by:
            complexity += len(query_object.order_by.fields) // 2
        
        # 分页不增加复杂度（简单操作）
        
        return min(complexity, 10)  # 最大复杂度为10