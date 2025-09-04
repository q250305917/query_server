"""
递归CTE助手模块

提供递归CTE的高级功能，包括递归查询模板、优化建议和验证。
"""

from typing import Dict, List, Optional, Tuple, Any
from enum import Enum
from dataclasses import dataclass

from ..models.cte import CteDefinition, WithClause
from ..models.query import QueryObject
from .base import DatabaseDialect


class RecursivePattern(Enum):
    """递归CTE的常见模式"""
    TREE_TRAVERSAL = "tree_traversal"        # 树遍历
    GRAPH_TRAVERSAL = "graph_traversal"      # 图遍历  
    HIERARCHICAL = "hierarchical"            # 分层结构
    ACCUMULATION = "accumulation"            # 累积计算
    SEQUENCE_GENERATION = "sequence"         # 序列生成


@dataclass
class RecursiveQueryTemplate:
    """递归查询模板"""
    name: str
    pattern: RecursivePattern
    description: str
    anchor_template: str
    recursive_template: str
    example_usage: str
    required_columns: List[str]
    optional_columns: List[str]
    termination_condition: str


class RecursiveCteHelper:
    """
    递归CTE助手类。
    
    提供递归CTE的构建、验证和优化功能。
    """
    
    def __init__(self, dialect: DatabaseDialect = DatabaseDialect.STANDARD):
        """
        初始化递归CTE助手。
        
        Args:
            dialect: 数据库方言
        """
        self.dialect = dialect
        self._templates = self._load_recursive_templates()
    
    def _load_recursive_templates(self) -> Dict[RecursivePattern, RecursiveQueryTemplate]:
        """加载递归CTE模板"""
        templates = {}
        
        # 树遍历模板
        templates[RecursivePattern.TREE_TRAVERSAL] = RecursiveQueryTemplate(
            name="树遍历",
            pattern=RecursivePattern.TREE_TRAVERSAL,
            description="遍历树形结构，如组织架构、分类体系等",
            anchor_template="""
    SELECT id, parent_id, name, 1 as level, CAST(name AS VARCHAR(1000)) as path
    FROM {table_name}
    WHERE parent_id IS NULL
            """.strip(),
            recursive_template="""
    SELECT c.id, c.parent_id, c.name, p.level + 1, 
           CAST(p.path || ' -> ' || c.name AS VARCHAR(1000))
    FROM {table_name} c
    JOIN {cte_name} p ON c.parent_id = p.id
    WHERE p.level < {max_depth}
            """.strip(),
            example_usage="WITH RECURSIVE category_tree AS (...) SELECT * FROM category_tree",
            required_columns=["id", "parent_id", "name"],
            optional_columns=["level", "path"],
            termination_condition="p.level < max_depth"
        )
        
        # 图遍历模板
        templates[RecursivePattern.GRAPH_TRAVERSAL] = RecursiveQueryTemplate(
            name="图遍历",
            pattern=RecursivePattern.GRAPH_TRAVERSAL,
            description="遍历图结构，避免循环引用",
            anchor_template="""
    SELECT start_node as current_node, end_node, 1 as distance, 
           ARRAY[start_node] as visited_path
    FROM {table_name}
    WHERE start_node = {start_point}
            """.strip(),
            recursive_template="""
    SELECT g.start_node, g.end_node, p.distance + 1,
           p.visited_path || g.start_node
    FROM {table_name} g
    JOIN {cte_name} p ON g.start_node = p.end_node
    WHERE g.start_node <> ALL(p.visited_path)
      AND p.distance < {max_distance}
            """.strip(),
            example_usage="WITH RECURSIVE graph_path AS (...) SELECT * FROM graph_path",
            required_columns=["start_node", "end_node"],
            optional_columns=["distance", "visited_path"],
            termination_condition="避免循环 + 距离限制"
        )
        
        # 分层结构模板
        templates[RecursivePattern.HIERARCHICAL] = RecursiveQueryTemplate(
            name="分层结构",
            pattern=RecursivePattern.HIERARCHICAL,
            description="处理分层数据，如员工层级、权限继承等",
            anchor_template="""
    SELECT employee_id, manager_id, name, salary, 1 as level
    FROM {table_name}
    WHERE manager_id IS NULL
            """.strip(),
            recursive_template="""
    SELECT e.employee_id, e.manager_id, e.name, e.salary, h.level + 1
    FROM {table_name} e
    JOIN {cte_name} h ON e.manager_id = h.employee_id
            """.strip(),
            example_usage="WITH RECURSIVE hierarchy AS (...) SELECT * FROM hierarchy",
            required_columns=["employee_id", "manager_id", "name"],
            optional_columns=["level", "salary"],
            termination_condition="自然终止"
        )
        
        # 累积计算模板
        templates[RecursivePattern.ACCUMULATION] = RecursiveQueryTemplate(
            name="累积计算",
            pattern=RecursivePattern.ACCUMULATION,
            description="计算累积值，如运行总计、复利等",
            anchor_template="""
    SELECT 1 as period, {initial_value} as value, {initial_value} as cumulative
            """.strip(),
            recursive_template="""
    SELECT period + 1, {calculation_formula} as value, 
           cumulative + {calculation_formula} as cumulative
    FROM {cte_name}
    WHERE period < {max_periods}
            """.strip(),
            example_usage="WITH RECURSIVE accumulator AS (...) SELECT * FROM accumulator",
            required_columns=["period", "value"],
            optional_columns=["cumulative"],
            termination_condition="period < max_periods"
        )
        
        # 序列生成模板
        templates[RecursivePattern.SEQUENCE_GENERATION] = RecursiveQueryTemplate(
            name="序列生成",
            pattern=RecursivePattern.SEQUENCE_GENERATION,
            description="生成数字序列、日期序列等",
            anchor_template="""
    SELECT {start_value} as value
            """.strip(),
            recursive_template="""
    SELECT value + {increment}
    FROM {cte_name}
    WHERE value + {increment} <= {end_value}
            """.strip(),
            example_usage="WITH RECURSIVE sequence AS (...) SELECT * FROM sequence",
            required_columns=["value"],
            optional_columns=[],
            termination_condition="value <= end_value"
        )
        
        return templates
    
    def get_template(self, pattern: RecursivePattern) -> Optional[RecursiveQueryTemplate]:
        """
        获取递归CTE模板。
        
        Args:
            pattern: 递归模式
            
        Returns:
            递归查询模板，如果不存在则返回None
        """
        return self._templates.get(pattern)
    
    def generate_recursive_cte(self, 
                              pattern: RecursivePattern,
                              cte_name: str,
                              table_name: str,
                              parameters: Dict[str, Any],
                              columns: Optional[List[str]] = None) -> str:
        """
        生成递归CTE的SQL。
        
        Args:
            pattern: 递归模式
            cte_name: CTE名称
            table_name: 基表名称
            parameters: 模板参数
            columns: 显式列定义
            
        Returns:
            完整的递归CTE SQL
        """
        template = self.get_template(pattern)
        if not template:
            raise ValueError(f"不支持的递归模式: {pattern}")
        
        # 填充模板参数
        anchor_sql = template.anchor_template.format(
            table_name=table_name,
            cte_name=cte_name,
            **parameters
        )
        
        recursive_sql = template.recursive_template.format(
            table_name=table_name,
            cte_name=cte_name,
            **parameters
        )
        
        # 构建列定义
        columns_part = ""
        if columns:
            columns_part = f" ({', '.join(columns)})"
        
        # 组装完整CTE
        cte_sql = f"""WITH RECURSIVE {cte_name}{columns_part} AS (
{anchor_sql}
    UNION ALL
{recursive_sql}
)"""
        
        return cte_sql
    
    def validate_recursive_cte(self, cte: CteDefinition) -> List[str]:
        """
        验证递归CTE的定义。
        
        Args:
            cte: CTE定义
            
        Returns:
            验证警告和建议列表
        """
        warnings = []
        
        if not cte.recursive:
            return warnings
        
        if not isinstance(cte.query, str):
            warnings.append("递归CTE建议使用字符串查询定义以便更好的控制")
            return warnings
        
        query_upper = cte.query.upper()
        
        # 检查UNION/UNION ALL
        if 'UNION' not in query_upper:
            warnings.append("递归CTE通常需要UNION或UNION ALL来连接锚定查询和递归查询")
        
        # 检查终止条件
        termination_indicators = ['<', '>', '<=', '>=', 'LIMIT', 'WHERE']
        has_termination = any(indicator in query_upper for indicator in termination_indicators)
        if not has_termination:
            warnings.append("递归CTE建议包含终止条件以避免无限递归")
        
        # 检查自引用
        if cte.name.upper() not in query_upper:
            warnings.append("递归CTE应该引用自身")
        
        # 检查数据库兼容性
        db_warnings = self._check_recursive_compatibility(cte)
        warnings.extend(db_warnings)
        
        return warnings
    
    def _check_recursive_compatibility(self, cte: CteDefinition) -> List[str]:
        """
        检查递归CTE的数据库兼容性。
        
        Args:
            cte: CTE定义
            
        Returns:
            兼容性警告列表
        """
        warnings = []
        
        if self.dialect == DatabaseDialect.MYSQL:
            warnings.append("MySQL 8.0+才支持递归CTE")
        
        elif self.dialect == DatabaseDialect.CLICKHOUSE:
            warnings.append("ClickHouse对递归CTE的支持有限，建议验证具体语法")
        
        elif self.dialect == DatabaseDialect.DORIS:
            warnings.append("Apache Doris对递归CTE的支持可能有限，建议测试")
        
        # 检查特定语法特性
        if isinstance(cte.query, str):
            query_upper = cte.query.upper()
            
            # ARRAY类型（PostgreSQL特有）
            if 'ARRAY[' in query_upper and self.dialect != DatabaseDialect.POSTGRESQL:
                warnings.append("ARRAY语法是PostgreSQL特有的，其他数据库可能不支持")
            
            # CAST到VARCHAR(max)
            if 'VARCHAR(' in query_upper:
                if self.dialect == DatabaseDialect.CLICKHOUSE:
                    warnings.append("ClickHouse使用String类型而不是VARCHAR")
        
        return warnings
    
    def suggest_optimizations(self, cte: CteDefinition) -> List[str]:
        """
        为递归CTE提供优化建议。
        
        Args:
            cte: CTE定义
            
        Returns:
            优化建议列表
        """
        suggestions = []
        
        if not cte.recursive:
            return suggestions
        
        # 基础优化建议
        suggestions.extend([
            "在递归查询中使用索引来优化JOIN性能",
            "设置合理的递归深度限制以防止无限递归",
            "考虑使用LIMIT来限制结果集大小",
            "在可能的情况下，使用UNION ALL代替UNION以提升性能"
        ])
        
        # 物化建议
        if cte.materialized is None:
            suggestions.append("考虑使用MATERIALIZED提示来缓存中间结果（PostgreSQL支持）")
        
        # 数据库特定建议
        if self.dialect == DatabaseDialect.POSTGRESQL:
            suggestions.extend([
                "PostgreSQL递归CTE支持SEARCH子句用于深度优先/广度优先遍历",
                "可以使用CYCLE子句来检测和处理循环引用"
            ])
        
        elif self.dialect == DatabaseDialect.CLICKHOUSE:
            suggestions.extend([
                "ClickHouse建议使用arrayJoin来处理数组展开",
                "考虑使用JOIN而不是递归CTE来优化性能"
            ])
        
        return suggestions
    
    def generate_tree_traversal_cte(self,
                                   cte_name: str,
                                   table_name: str,
                                   id_column: str = "id",
                                   parent_column: str = "parent_id",
                                   name_column: str = "name",
                                   max_depth: int = 10) -> str:
        """
        生成树遍历递归CTE的便捷方法。
        
        Args:
            cte_name: CTE名称
            table_name: 表名
            id_column: ID列名
            parent_column: 父ID列名  
            name_column: 名称列名
            max_depth: 最大深度
            
        Returns:
            树遍历CTE的SQL
        """
        return self.generate_recursive_cte(
            pattern=RecursivePattern.TREE_TRAVERSAL,
            cte_name=cte_name,
            table_name=table_name,
            parameters={
                "max_depth": max_depth
            },
            columns=[id_column, parent_column, name_column, "level", "path"]
        )
    
    def generate_sequence_cte(self,
                             cte_name: str,
                             start_value: int,
                             end_value: int,
                             increment: int = 1) -> str:
        """
        生成数字序列递归CTE的便捷方法。
        
        Args:
            cte_name: CTE名称
            start_value: 起始值
            end_value: 结束值
            increment: 增量
            
        Returns:
            序列生成CTE的SQL
        """
        return self.generate_recursive_cte(
            pattern=RecursivePattern.SEQUENCE_GENERATION,
            cte_name=cte_name,
            table_name="",  # 序列生成不需要表
            parameters={
                "start_value": start_value,
                "end_value": end_value,
                "increment": increment
            },
            columns=["value"]
        )
    
    def analyze_recursion_depth(self, query_sql: str) -> Dict[str, Any]:
        """
        分析递归CTE可能的递归深度。
        
        Args:
            query_sql: 递归CTE SQL
            
        Returns:
            分析结果字典
        """
        analysis = {
            "has_depth_limit": False,
            "estimated_max_depth": None,
            "termination_conditions": [],
            "risk_level": "unknown"
        }
        
        query_upper = query_sql.upper()
        
        # 检查深度限制条件
        depth_patterns = [
            ("level <", "level限制"),
            ("depth <", "depth限制"), 
            ("< 10", "硬编码限制"),
            ("LIMIT", "结果集限制")
        ]
        
        for pattern, description in depth_patterns:
            if pattern in query_upper:
                analysis["has_depth_limit"] = True
                analysis["termination_conditions"].append(description)
        
        # 估算风险级别
        if analysis["has_depth_limit"]:
            analysis["risk_level"] = "low"
        elif "UNION" in query_upper:
            analysis["risk_level"] = "medium"  # 有UNION但无深度限制
        else:
            analysis["risk_level"] = "high"    # 可能无限递归
        
        return analysis