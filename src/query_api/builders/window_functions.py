"""
窗口函数构建器实现

负责将窗口函数模型转换为SQL语句，包括：
- 窗口函数调用的SQL生成
- OVER子句的构建
- PARTITION BY和ORDER BY的处理
- 窗口框架的SQL生成
"""

from typing import List, Optional
from ..models.window_functions import (
    WindowFunctionCall, WindowSpec, WindowFrame, 
    WindowFrameBoundary, PartitionByField
)
from ..models.ordering import OrderByField
from ..models.enums import (
    WindowFunction, WindowFrameType, WindowFrameBound, SortDirection
)


class WindowFunctionBuilder:
    """
    窗口函数SQL构建器
    
    将窗口函数模型对象转换为SQL OVER子句语句
    """
    
    def __init__(self, quote_identifiers: bool = True):
        """
        初始化窗口函数构建器
        
        Args:
            quote_identifiers: 是否引用SQL标识符
        """
        self.quote_identifiers = quote_identifiers
    
    def build_window_function(self, window_call: WindowFunctionCall) -> str:
        """
        构建完整的窗口函数SQL语句
        
        Args:
            window_call: 窗口函数调用模型
            
        Returns:
            完整的窗口函数SQL语句，如：ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY created_at)
        """
        # 构建函数调用部分
        function_sql = self._build_function_call(window_call)
        
        # 构建OVER子句
        over_sql = self._build_over_clause(window_call.window_spec)
        
        # 组合完整的窗口函数
        window_sql = f"{function_sql} OVER ({over_sql})"
        
        # 添加别名
        if window_call.alias:
            alias = self._quote_identifier(window_call.alias) if self.quote_identifiers else window_call.alias
            window_sql = f"{window_sql} AS {alias}"
        
        return window_sql
    
    def _build_function_call(self, window_call: WindowFunctionCall) -> str:
        """
        构建窗口函数调用部分
        
        Args:
            window_call: 窗口函数调用模型
            
        Returns:
            函数调用SQL，如：ROW_NUMBER(), LAG(amount, 1)
        """
        function_name = self._get_function_sql_name(window_call.function)
        
        # 构建函数参数
        args = []
        
        # 添加主字段参数（如果需要）
        if window_call.field is not None:
            field_name = window_call.field
            if self.quote_identifiers and not self._is_function_call(field_name):
                field_name = self._quote_identifier(field_name)
            args.append(field_name)
        
        # 添加额外参数
        if window_call.arguments:
            for arg in window_call.arguments:
                if isinstance(arg, str):
                    # 字符串参数加引号
                    args.append(f"'{arg}'")
                else:
                    # 数值参数直接添加
                    args.append(str(arg))
        
        # 组装函数调用
        args_sql = ", ".join(args) if args else ""
        return f"{function_name}({args_sql})"
    
    def _build_over_clause(self, window_spec: WindowSpec) -> str:
        """
        构建OVER子句内容
        
        Args:
            window_spec: 窗口规范模型
            
        Returns:
            OVER子句内容SQL
        """
        over_parts = []
        
        # 构建PARTITION BY子句
        if window_spec.partition_by and len(window_spec.partition_by) > 0:
            partition_sql = self._build_partition_by(window_spec.partition_by)
            over_parts.append(partition_sql)
        
        # 构建ORDER BY子句
        if window_spec.order_by and len(window_spec.order_by) > 0:
            order_sql = self._build_order_by(window_spec.order_by)
            over_parts.append(order_sql)
        
        # 构建窗口框架子句
        if window_spec.frame:
            frame_sql = self._build_window_frame(window_spec.frame)
            over_parts.append(frame_sql)
        
        return " ".join(over_parts)
    
    def _build_partition_by(self, partition_fields: List[PartitionByField]) -> str:
        """
        构建PARTITION BY子句
        
        Args:
            partition_fields: 分区字段列表
            
        Returns:
            PARTITION BY子句SQL
        """
        field_parts = []
        for field in partition_fields:
            field_name = field.field
            if self.quote_identifiers and not self._is_function_call(field_name):
                field_name = self._quote_identifier(field_name)
            field_parts.append(field_name)
        
        fields_sql = ", ".join(field_parts)
        return f"PARTITION BY {fields_sql}"
    
    def _build_order_by(self, order_fields: List[OrderByField]) -> str:
        """
        构建ORDER BY子句
        
        Args:
            order_fields: 排序字段列表
            
        Returns:
            ORDER BY子句SQL
        """
        field_parts = []
        for field in order_fields:
            field_name = field.field
            if self.quote_identifiers and not self._is_function_call(field_name):
                field_name = self._quote_identifier(field_name)
            
            direction = "DESC" if field.direction == SortDirection.DESC else "ASC"
            field_parts.append(f"{field_name} {direction}")
        
        fields_sql = ", ".join(field_parts)
        return f"ORDER BY {fields_sql}"
    
    def _build_window_frame(self, frame: WindowFrame) -> str:
        """
        构建窗口框架子句
        
        Args:
            frame: 窗口框架模型
            
        Returns:
            窗口框架SQL，如：ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        """
        frame_type = str(frame.frame_type).upper()
        start_boundary = self._build_frame_boundary(frame.start_boundary)
        
        if frame.end_boundary:
            end_boundary = self._build_frame_boundary(frame.end_boundary)
            return f"{frame_type} BETWEEN {start_boundary} AND {end_boundary}"
        else:
            return f"{frame_type} {start_boundary}"
    
    def _build_frame_boundary(self, boundary: WindowFrameBoundary) -> str:
        """
        构建窗口框架边界
        
        Args:
            boundary: 框架边界模型
            
        Returns:
            框架边界SQL
        """
        if boundary.bound_type == WindowFrameBound.UNBOUNDED_PRECEDING:
            return "UNBOUNDED PRECEDING"
        elif boundary.bound_type == WindowFrameBound.UNBOUNDED_FOLLOWING:
            return "UNBOUNDED FOLLOWING"
        elif boundary.bound_type == WindowFrameBound.CURRENT_ROW:
            return "CURRENT ROW"
        elif boundary.bound_type == WindowFrameBound.PRECEDING:
            return f"{boundary.offset} PRECEDING"
        elif boundary.bound_type == WindowFrameBound.FOLLOWING:
            return f"{boundary.offset} FOLLOWING"
        else:
            raise ValueError(f"Unsupported frame boundary: {boundary.bound_type}")
    
    def _get_function_sql_name(self, function: WindowFunction) -> str:
        """
        获取窗口函数的SQL名称
        
        Args:
            function: 窗口函数枚举
            
        Returns:
            SQL函数名称
        """
        function_mapping = {
            # 排名函数
            WindowFunction.ROW_NUMBER: "ROW_NUMBER",
            WindowFunction.RANK: "RANK",
            WindowFunction.DENSE_RANK: "DENSE_RANK",
            
            # 分析函数
            WindowFunction.LAG: "LAG",
            WindowFunction.LEAD: "LEAD",
            WindowFunction.FIRST_VALUE: "FIRST_VALUE",
            WindowFunction.LAST_VALUE: "LAST_VALUE",
            WindowFunction.NTH_VALUE: "NTH_VALUE",
            
            # 聚合函数作为窗口函数
            WindowFunction.SUM_WINDOW: "SUM",
            WindowFunction.AVG_WINDOW: "AVG",
            WindowFunction.COUNT_WINDOW: "COUNT",
            WindowFunction.MIN_WINDOW: "MIN",
            WindowFunction.MAX_WINDOW: "MAX",
        }
        
        return function_mapping.get(function, str(function).upper())
    
    def _is_function_call(self, field_name: str) -> bool:
        """
        检查字段名是否为函数调用
        
        Args:
            field_name: 字段名
            
        Returns:
            如果看起来像函数调用返回True
        """
        return "(" in field_name and ")" in field_name
    
    def _quote_identifier(self, identifier: str) -> str:
        """
        使用反引号引用SQL标识符
        
        Args:
            identifier: 要引用的标识符
            
        Returns:
            引用后的标识符
        """
        # 处理限定标识符 (table.field)
        if "." in identifier:
            parts = identifier.split(".")
            quoted_parts = [f"`{part}`" for part in parts]
            return ".".join(quoted_parts)
        
        return f"`{identifier}`"