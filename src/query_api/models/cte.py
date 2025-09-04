"""
CTE (Common Table Expression) 模型定义

用于支持WITH子句和公共表表达式功能。
"""

from typing import Optional, List, Dict, Any, Union, TYPE_CHECKING
from pydantic import Field, field_validator, model_validator
from enum import Enum

from .base import BaseModel

if TYPE_CHECKING:
    from .query import QueryObject


class CteColumnSpec(BaseModel):
    """
    CTE列规格定义，用于显式指定CTE的列名。
    
    Examples:
        WITH cte_name (col1, col2, col3) AS (SELECT ...)
    """
    
    name: str = Field(
        ...,
        description="列名",
        examples=["id", "name", "total_count"]
    )
    
    @field_validator('name')
    @classmethod
    def validate_column_name(cls, v: str) -> str:
        """验证列名格式"""
        if not v or not v.strip():
            raise ValueError("列名不能为空")
        
        name = v.strip()
        if not name.replace('_', '').isalnum():
            raise ValueError("列名包含无效字符")
        
        return name


class CteDefinition(BaseModel):
    """
    单个CTE定义。
    
    Examples:
        WITH user_stats AS (SELECT user_id, COUNT(*) as order_count FROM orders GROUP BY user_id)
        WITH RECURSIVE tree AS (SELECT id, parent_id, name FROM categories WHERE parent_id IS NULL 
                               UNION ALL SELECT c.id, c.parent_id, c.name FROM categories c 
                               JOIN tree t ON c.parent_id = t.id)
    """
    
    name: str = Field(
        ...,
        description="CTE名称",
        examples=["user_stats", "monthly_totals", "recursive_tree"]
    )
    
    columns: Optional[List[CteColumnSpec]] = Field(
        None,
        description="显式列定义（可选）",
        examples=[
            [{"name": "user_id"}, {"name": "order_count"}],
            [{"name": "id"}, {"name": "parent_id"}, {"name": "name"}]
        ]
    )
    
    query: Union[str, 'QueryObject'] = Field(
        ...,
        description="CTE查询定义，可以是SQL字符串或QueryObject",
        examples=[
            "SELECT user_id, COUNT(*) as order_count FROM orders GROUP BY user_id",
            "SELECT id, parent_id, name FROM categories WHERE parent_id IS NULL"
        ]
    )
    
    recursive: bool = Field(
        False,
        description="是否为递归CTE"
    )
    
    materialized: Optional[bool] = Field(
        None,
        description="是否物化CTE（某些数据库支持MATERIALIZED/NOT MATERIALIZED提示）"
    )
    
    @field_validator('name')
    @classmethod
    def validate_cte_name(cls, v: str) -> str:
        """验证CTE名称格式"""
        if not v or not v.strip():
            raise ValueError("CTE名称不能为空")
        
        name = v.strip()
        if not name.replace('_', '').isalnum():
            raise ValueError("CTE名称包含无效字符")
        
        # 避免SQL关键字冲突
        reserved_keywords = {
            'select', 'from', 'where', 'group', 'order', 'having', 'union', 
            'with', 'as', 'table', 'view', 'recursive', 'materialized'
        }
        if name.lower() in reserved_keywords:
            raise ValueError(f"CTE名称不能使用SQL保留关键字: {name}")
        
        return name
    
    @field_validator('query')
    @classmethod
    def validate_cte_query(cls, v: Union[str, 'QueryObject']) -> Union[str, 'QueryObject']:
        """验证CTE查询定义"""
        if isinstance(v, str):
            query_str = v.strip()
            if not query_str:
                raise ValueError("CTE查询不能为空")
            
            # 基础SQL验证
            query_upper = query_str.upper().strip()
            if not query_upper.startswith('SELECT'):
                raise ValueError("CTE查询必须以SELECT开头")
            
            return query_str
        
        # QueryObject验证由Pydantic自动处理
        return v
    
    @model_validator(mode='after')
    def validate_recursive_cte(self) -> 'CteDefinition':
        """验证递归CTE的特殊要求"""
        if self.recursive:
            # 递归CTE需要特殊的查询结构验证
            if isinstance(self.query, str):
                query_upper = self.query.upper()
                if 'UNION' not in query_upper and 'UNION ALL' not in query_upper:
                    raise ValueError("递归CTE通常需要包含UNION或UNION ALL")
        
        return self
    
    def get_column_names(self) -> List[str]:
        """
        获取CTE的列名列表。
        
        Returns:
            列名列表，如果未显式指定则为空列表
        """
        if self.columns:
            return [col.name for col in self.columns]
        return []
    
    def has_explicit_columns(self) -> bool:
        """
        检查是否有显式列定义。
        
        Returns:
            如果有显式列定义则返回True
        """
        return self.columns is not None and len(self.columns) > 0


class WithClause(BaseModel):
    """
    完整的WITH子句定义，包含一个或多个CTE。
    
    Examples:
        WITH cte1 AS (SELECT ...), cte2 AS (SELECT ...)
        WITH RECURSIVE tree AS (SELECT ... UNION ALL SELECT ...)
    """
    
    ctes: List[CteDefinition] = Field(
        ...,
        min_length=1,
        description="CTE定义列表",
        examples=[
            [{"name": "user_stats", "query": "SELECT user_id, COUNT(*) FROM orders GROUP BY user_id"}],
            [
                {"name": "active_users", "query": "SELECT * FROM users WHERE active = true"},
                {"name": "user_orders", "query": "SELECT u.name, COUNT(o.id) FROM active_users u LEFT JOIN orders o ON u.id = o.user_id GROUP BY u.id, u.name"}
            ]
        ]
    )
    
    recursive: bool = Field(
        False,
        description="是否包含递归CTE（影响WITH RECURSIVE语法）"
    )
    
    @model_validator(mode='after')
    def validate_with_clause(self) -> 'WithClause':
        """验证WITH子句的完整性和一致性"""
        
        # 检查CTE名称唯一性
        cte_names = [cte.name for cte in self.ctes]
        if len(cte_names) != len(set(cte_names)):
            raise ValueError("CTE名称必须唯一")
        
        # 检查递归标志一致性
        has_recursive_cte = any(cte.recursive for cte in self.ctes)
        if has_recursive_cte != self.recursive:
            if has_recursive_cte:
                # 自动设置为递归
                object.__setattr__(self, 'recursive', True)
            else:
                raise ValueError("递归标志与CTE定义不一致")
        
        # 验证CTE相互引用的合法性
        self._validate_cte_references()
        
        return self
    
    def _validate_cte_references(self) -> None:
        """
        验证CTE之间的引用关系，检查循环引用。
        
        注意：这是一个简化的验证，完整的实现需要解析SQL语句
        """
        cte_names = set(cte.name for cte in self.ctes)
        
        # 简单的引用检查（基于字符串匹配）
        for i, cte in enumerate(self.ctes):
            if isinstance(cte.query, str):
                query_upper = cte.query.upper()
                
                # 检查是否引用了后面定义的CTE（不允许前向引用）
                for j in range(i + 1, len(self.ctes)):
                    later_cte_name = self.ctes[j].name.upper()
                    if f' {later_cte_name} ' in f' {query_upper} ':
                        raise ValueError(f"CTE '{cte.name}' 不能引用后面定义的CTE '{self.ctes[j].name}'")
    
    def get_cte_names(self) -> List[str]:
        """
        获取所有CTE名称列表。
        
        Returns:
            CTE名称列表
        """
        return [cte.name for cte in self.ctes]
    
    def get_cte_by_name(self, name: str) -> Optional[CteDefinition]:
        """
        根据名称获取CTE定义。
        
        Args:
            name: CTE名称
            
        Returns:
            CTE定义，如果找不到则返回None
        """
        for cte in self.ctes:
            if cte.name == name:
                return cte
        return None
    
    def has_recursive_cte(self) -> bool:
        """
        检查是否包含递归CTE。
        
        Returns:
            如果包含递归CTE则返回True
        """
        return self.recursive or any(cte.recursive for cte in self.ctes)
    
    def get_referenced_tables(self) -> List[str]:
        """
        获取WITH子句中引用的所有表名（不包括CTE自身）。
        
        Returns:
            引用的表名列表
        """
        tables = []
        
        for cte in self.ctes:
            if isinstance(cte.query, str):
                # 简单的表名提取（实际实现需要SQL解析）
                # 这里只是示例，实际需要更完善的SQL解析
                pass
            # 如果query是QueryObject类型，可以调用其get_referenced_tables方法
            
        return tables


# 更新from_clause.py中的CteReference以使用新的模型
class CteReference(BaseModel):
    """
    CTE引用，用于FROM子句中引用已定义的CTE。
    
    Examples:
        WITH user_stats AS (...) SELECT * FROM user_stats
    """
    
    name: str = Field(
        ...,
        description="CTE名称",
        examples=["user_stats", "monthly_totals", "recursive_data"]
    )
    
    @field_validator('name')
    @classmethod
    def validate_cte_name(cls, v: str) -> str:
        """验证CTE引用名称格式"""
        if not v or not v.strip():
            raise ValueError("CTE名称不能为空")
        
        name = v.strip()
        if not name.replace('_', '').isalnum():
            raise ValueError("CTE名称包含无效字符")
        
        return name


# 前向引用解决方案 - 需要在QueryObject定义后调用model_rebuild()
def rebuild_cte_models():
    """重建CTE模型以解决前向引用问题"""
    try:
        from .query import QueryObject
        CteDefinition.model_rebuild()
    except ImportError:
        pass  # QueryObject还未定义时忽略