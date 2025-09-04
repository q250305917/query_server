"""
查询指纹生成器。

用于生成查询的唯一标识符，作为缓存键使用。
"""

import hashlib
import json
import re
from typing import Dict, Any, Optional, List
from dataclasses import dataclass


@dataclass
class QueryContext:
    """查询上下文信息。"""
    query_text: str                           # 查询SQL文本
    parameters: Optional[Dict[str, Any]] = None  # 查询参数
    database_type: Optional[str] = None       # 数据库类型
    database_name: Optional[str] = None       # 数据库名
    user_id: Optional[str] = None             # 用户ID（用于权限相关缓存）
    query_mode: str = "execute"               # 查询模式（execute, dryrun, validate）
    metadata: Optional[Dict[str, Any]] = None # 额外元数据


class QueryFingerprint:
    """查询指纹生成器。"""
    
    def __init__(
        self,
        include_whitespace: bool = False,
        normalize_case: bool = True,
        include_comments: bool = False,
        include_user_context: bool = True,
        hash_algorithm: str = "sha256"
    ):
        """
        初始化查询指纹生成器。
        
        Args:
            include_whitespace: 是否包含空白字符
            normalize_case: 是否规范化大小写
            include_comments: 是否包含SQL注释
            include_user_context: 是否包含用户上下文
            hash_algorithm: 哈希算法（md5, sha1, sha256）
        """
        self.include_whitespace = include_whitespace
        self.normalize_case = normalize_case
        self.include_comments = include_comments
        self.include_user_context = include_user_context
        
        # 支持的哈希算法
        self.hash_algorithms = {
            "md5": hashlib.md5,
            "sha1": hashlib.sha1,
            "sha256": hashlib.sha256,
            "sha512": hashlib.sha512
        }
        
        if hash_algorithm not in self.hash_algorithms:
            raise ValueError(f"不支持的哈希算法: {hash_algorithm}")
        
        self.hash_algorithm = hash_algorithm
        self.hasher = self.hash_algorithms[hash_algorithm]
    
    def normalize_sql(self, sql: str) -> str:
        """
        规范化SQL语句。
        
        Args:
            sql: 原始SQL语句
            
        Returns:
            规范化后的SQL语句
        """
        normalized = sql
        
        # 移除注释（如果不包含注释）
        if not self.include_comments:
            # 移除单行注释
            normalized = re.sub(r'--.*$', '', normalized, flags=re.MULTILINE)
            # 移除多行注释
            normalized = re.sub(r'/\*.*?\*/', '', normalized, flags=re.DOTALL)
        
        # 规范化大小写（如果启用）
        if self.normalize_case:
            # 将SQL关键字转换为大写
            sql_keywords = [
                'SELECT', 'FROM', 'WHERE', 'JOIN', 'INNER', 'LEFT', 'RIGHT', 'OUTER',
                'ON', 'GROUP', 'BY', 'HAVING', 'ORDER', 'LIMIT', 'OFFSET',
                'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'DROP', 'ALTER',
                'AND', 'OR', 'NOT', 'IN', 'EXISTS', 'BETWEEN', 'LIKE',
                'AS', 'IS', 'NULL', 'DISTINCT', 'COUNT', 'SUM', 'AVG', 'MAX', 'MIN'
            ]
            
            for keyword in sql_keywords:
                # 使用单词边界确保完整匹配
                pattern = r'\b' + keyword.lower() + r'\b'
                normalized = re.sub(
                    pattern, keyword, normalized, flags=re.IGNORECASE
                )
        
        # 规范化空白字符（如果不包含空白）
        if not self.include_whitespace:
            # 将多个空白字符替换为单个空格
            normalized = re.sub(r'\s+', ' ', normalized)
            # 移除首尾空白
            normalized = normalized.strip()
        
        return normalized
    
    def normalize_parameters(self, parameters: Optional[Dict[str, Any]]) -> str:
        """
        规范化查询参数。
        
        Args:
            parameters: 查询参数字典
            
        Returns:
            规范化后的参数字符串
        """
        if not parameters:
            return ""
        
        # 按键名排序以确保一致性
        sorted_params = dict(sorted(parameters.items()))
        
        # 序列化为JSON字符串
        try:
            return json.dumps(sorted_params, sort_keys=True, separators=(',', ':'))
        except TypeError:
            # 如果包含不可序列化的对象，转换为字符串
            str_params = {}
            for key, value in sorted_params.items():
                try:
                    # 尝试JSON序列化单个值
                    json.dumps(value)
                    str_params[key] = value
                except TypeError:
                    str_params[key] = str(value)
            
            return json.dumps(str_params, sort_keys=True, separators=(',', ':'))
    
    def generate_cache_key(
        self, 
        context: QueryContext,
        key_prefix: str = "query"
    ) -> str:
        """
        生成缓存键。
        
        Args:
            context: 查询上下文
            key_prefix: 键前缀
            
        Returns:
            缓存键
        """
        # 规范化SQL
        normalized_sql = self.normalize_sql(context.query_text)
        
        # 规范化参数
        normalized_params = self.normalize_parameters(context.parameters)
        
        # 构建指纹组件
        components = [
            f"sql:{normalized_sql}",
            f"params:{normalized_params}",
            f"mode:{context.query_mode}"
        ]
        
        # 添加数据库相关信息
        if context.database_type:
            components.append(f"db_type:{context.database_type}")
        
        if context.database_name:
            components.append(f"db_name:{context.database_name}")
        
        # 添加用户上下文（如果启用）
        if self.include_user_context and context.user_id:
            components.append(f"user:{context.user_id}")
        
        # 添加元数据
        if context.metadata:
            metadata_str = json.dumps(
                context.metadata, sort_keys=True, separators=(',', ':')
            )
            components.append(f"meta:{metadata_str}")
        
        # 组合所有组件
        fingerprint_data = "|".join(components)
        
        # 生成哈希
        hash_obj = self.hasher(fingerprint_data.encode('utf-8'))
        hash_hex = hash_obj.hexdigest()
        
        # 返回带前缀的缓存键
        return f"{key_prefix}:{hash_hex}"
    
    def generate_short_key(
        self, 
        context: QueryContext,
        key_prefix: str = "q",
        length: int = 16
    ) -> str:
        """
        生成短缓存键。
        
        Args:
            context: 查询上下文
            key_prefix: 键前缀
            length: 哈希长度（字符数）
            
        Returns:
            短缓存键
        """
        full_key = self.generate_cache_key(context, "")
        # 取哈希的前N个字符
        short_hash = full_key[:length] if not key_prefix else full_key.split(":", 1)[1][:length]
        return f"{key_prefix}:{short_hash}"
    
    def analyze_query_complexity(self, sql: str) -> Dict[str, Any]:
        """
        分析查询复杂度，用于辅助缓存策略决策。
        
        Args:
            sql: SQL查询语句
            
        Returns:
            查询复杂度分析结果
        """
        sql_upper = sql.upper()
        
        # 基本统计
        analysis = {
            "query_length": len(sql),
            "estimated_complexity": 0,
            "has_joins": False,
            "has_subqueries": False,
            "has_aggregations": False,
            "has_window_functions": False,
            "table_count": 0,
            "where_conditions": 0
        }
        
        # 检查JOIN
        join_keywords = ['JOIN', 'INNER JOIN', 'LEFT JOIN', 'RIGHT JOIN', 'FULL JOIN']
        for keyword in join_keywords:
            if keyword in sql_upper:
                analysis["has_joins"] = True
                analysis["estimated_complexity"] += 2
                break
        
        # 检查子查询
        if '(' in sql and ('SELECT' in sql_upper):
            subquery_count = sql_upper.count('SELECT') - 1  # 减去主查询
            if subquery_count > 0:
                analysis["has_subqueries"] = True
                analysis["estimated_complexity"] += subquery_count * 3
        
        # 检查聚合函数
        agg_functions = ['COUNT', 'SUM', 'AVG', 'MAX', 'MIN', 'GROUP BY']
        for func in agg_functions:
            if func in sql_upper:
                analysis["has_aggregations"] = True
                analysis["estimated_complexity"] += 1
                break
        
        # 检查窗口函数
        window_keywords = ['OVER', 'PARTITION BY', 'ROW_NUMBER', 'RANK', 'DENSE_RANK']
        for keyword in window_keywords:
            if keyword in sql_upper:
                analysis["has_window_functions"] = True
                analysis["estimated_complexity"] += 2
                break
        
        # 估算表数量
        from_count = sql_upper.count('FROM')
        join_count = sum(sql_upper.count(join) for join in join_keywords)
        analysis["table_count"] = from_count + join_count
        analysis["estimated_complexity"] += analysis["table_count"]
        
        # 估算WHERE条件数量
        where_count = sql_upper.count('WHERE')
        and_count = sql_upper.count(' AND ')
        or_count = sql_upper.count(' OR ')
        analysis["where_conditions"] = where_count + and_count + or_count
        analysis["estimated_complexity"] += analysis["where_conditions"]
        
        return analysis
    
    def suggest_cache_ttl(
        self, 
        context: QueryContext,
        base_ttl: int = 3600
    ) -> int:
        """
        根据查询特征建议缓存TTL。
        
        Args:
            context: 查询上下文
            base_ttl: 基础TTL（秒）
            
        Returns:
            建议的TTL（秒）
        """
        analysis = self.analyze_query_complexity(context.query_text)
        
        # 基础TTL
        suggested_ttl = base_ttl
        
        # 复杂查询缓存时间更长
        complexity = analysis["estimated_complexity"]
        if complexity > 10:
            suggested_ttl *= 2  # 复杂查询缓存2倍时间
        elif complexity > 5:
            suggested_ttl *= 1.5  # 中等复杂查询缓存1.5倍时间
        
        # 聚合查询通常缓存时间更长
        if analysis["has_aggregations"]:
            suggested_ttl *= 1.2
        
        # 有参数的查询缓存时间可能需要缩短（更具体）
        if context.parameters:
            param_count = len(context.parameters)
            if param_count > 5:
                suggested_ttl *= 0.8  # 参数多的查询缓存时间短一些
        
        return int(suggested_ttl)