"""
窗口函数辅助工具

提供便捷的API来创建常用的窗口函数，简化开发者使用
"""

from typing import List, Optional, Union
from ..models.window_functions import (
    WindowFunctionCall, WindowSpec, WindowFrame, WindowFrameBoundary,
    PartitionByField, WindowSelectField
)
from ..models.ordering import OrderByField
from ..models.enums import (
    WindowFunction, WindowFrameType, WindowFrameBound, SortDirection
)


class WindowFunctionHelper:
    """
    窗口函数辅助类
    
    提供简化的API来构建常用窗口函数
    """
    
    @staticmethod
    def row_number(
        partition_by: Optional[List[str]] = None,
        order_by: Optional[List[Union[str, tuple]]] = None,
        alias: Optional[str] = None
    ) -> WindowSelectField:
        """
        创建ROW_NUMBER()窗口函数
        
        Args:
            partition_by: 分区字段列表
            order_by: 排序字段列表，可以是字符串或(字段名, 方向)元组
            alias: 结果别名
            
        Returns:
            窗口函数SELECT字段
        """
        window_spec = WindowFunctionHelper._build_window_spec(partition_by, order_by)
        
        window_call = WindowFunctionCall(
            function=WindowFunction.ROW_NUMBER,
            window_spec=window_spec,
            alias=alias
        )
        
        return WindowSelectField(window_function=window_call)
    
    @staticmethod
    def rank(
        field: str,
        partition_by: Optional[List[str]] = None,
        order_by: Optional[List[Union[str, tuple]]] = None,
        alias: Optional[str] = None
    ) -> WindowSelectField:
        """
        创建RANK()窗口函数
        
        Args:
            field: 排名字段
            partition_by: 分区字段列表
            order_by: 排序字段列表
            alias: 结果别名
            
        Returns:
            窗口函数SELECT字段
        """
        window_spec = WindowFunctionHelper._build_window_spec(partition_by, order_by)
        
        window_call = WindowFunctionCall(
            function=WindowFunction.RANK,
            field=field,
            window_spec=window_spec,
            alias=alias
        )
        
        return WindowSelectField(window_function=window_call)
    
    @staticmethod
    def dense_rank(
        field: str,
        partition_by: Optional[List[str]] = None,
        order_by: Optional[List[Union[str, tuple]]] = None,
        alias: Optional[str] = None
    ) -> WindowSelectField:
        """
        创建DENSE_RANK()窗口函数
        
        Args:
            field: 排名字段
            partition_by: 分区字段列表
            order_by: 排序字段列表
            alias: 结果别名
            
        Returns:
            窗口函数SELECT字段
        """
        window_spec = WindowFunctionHelper._build_window_spec(partition_by, order_by)
        
        window_call = WindowFunctionCall(
            function=WindowFunction.DENSE_RANK,
            field=field,
            window_spec=window_spec,
            alias=alias
        )
        
        return WindowSelectField(window_function=window_call)
    
    @staticmethod
    def lag(
        field: str,
        offset: int = 1,
        default_value: Optional[Union[str, int, float]] = None,
        partition_by: Optional[List[str]] = None,
        order_by: Optional[List[Union[str, tuple]]] = None,
        alias: Optional[str] = None
    ) -> WindowSelectField:
        """
        创建LAG()窗口函数
        
        Args:
            field: 目标字段
            offset: 偏移量，默认为1
            default_value: 默认值，用于第一行等无法获取前值的情况
            partition_by: 分区字段列表
            order_by: 排序字段列表
            alias: 结果别名
            
        Returns:
            窗口函数SELECT字段
        """
        window_spec = WindowFunctionHelper._build_window_spec(partition_by, order_by)
        
        arguments = [offset]
        if default_value is not None:
            arguments.append(default_value)
        
        window_call = WindowFunctionCall(
            function=WindowFunction.LAG,
            field=field,
            arguments=arguments,
            window_spec=window_spec,
            alias=alias
        )
        
        return WindowSelectField(window_function=window_call)
    
    @staticmethod
    def lead(
        field: str,
        offset: int = 1,
        default_value: Optional[Union[str, int, float]] = None,
        partition_by: Optional[List[str]] = None,
        order_by: Optional[List[Union[str, tuple]]] = None,
        alias: Optional[str] = None
    ) -> WindowSelectField:
        """
        创建LEAD()窗口函数
        
        Args:
            field: 目标字段
            offset: 偏移量，默认为1
            default_value: 默认值，用于最后一行等无法获取后值的情况
            partition_by: 分区字段列表
            order_by: 排序字段列表
            alias: 结果别名
            
        Returns:
            窗口函数SELECT字段
        """
        window_spec = WindowFunctionHelper._build_window_spec(partition_by, order_by)
        
        arguments = [offset]
        if default_value is not None:
            arguments.append(default_value)
        
        window_call = WindowFunctionCall(
            function=WindowFunction.LEAD,
            field=field,
            arguments=arguments,
            window_spec=window_spec,
            alias=alias
        )
        
        return WindowSelectField(window_function=window_call)
    
    @staticmethod
    def first_value(
        field: str,
        partition_by: Optional[List[str]] = None,
        order_by: Optional[List[Union[str, tuple]]] = None,
        alias: Optional[str] = None
    ) -> WindowSelectField:
        """
        创建FIRST_VALUE()窗口函数
        
        Args:
            field: 目标字段
            partition_by: 分区字段列表
            order_by: 排序字段列表
            alias: 结果别名
            
        Returns:
            窗口函数SELECT字段
        """
        window_spec = WindowFunctionHelper._build_window_spec(partition_by, order_by)
        
        window_call = WindowFunctionCall(
            function=WindowFunction.FIRST_VALUE,
            field=field,
            window_spec=window_spec,
            alias=alias
        )
        
        return WindowSelectField(window_function=window_call)
    
    @staticmethod
    def last_value(
        field: str,
        partition_by: Optional[List[str]] = None,
        order_by: Optional[List[Union[str, tuple]]] = None,
        alias: Optional[str] = None
    ) -> WindowSelectField:
        """
        创建LAST_VALUE()窗口函数
        
        Args:
            field: 目标字段
            partition_by: 分区字段列表
            order_by: 排序字段列表
            alias: 结果别名
            
        Returns:
            窗口函数SELECT字段
        """
        window_spec = WindowFunctionHelper._build_window_spec(partition_by, order_by)
        
        window_call = WindowFunctionCall(
            function=WindowFunction.LAST_VALUE,
            field=field,
            window_spec=window_spec,
            alias=alias
        )
        
        return WindowSelectField(window_function=window_call)
    
    @staticmethod
    def sum_window(
        field: str,
        partition_by: Optional[List[str]] = None,
        order_by: Optional[List[Union[str, tuple]]] = None,
        frame: Optional[WindowFrame] = None,
        alias: Optional[str] = None
    ) -> WindowSelectField:
        """
        创建SUM()窗口函数（累计求和）
        
        Args:
            field: 求和字段
            partition_by: 分区字段列表
            order_by: 排序字段列表
            frame: 窗口框架定义
            alias: 结果别名
            
        Returns:
            窗口函数SELECT字段
        """
        window_spec = WindowFunctionHelper._build_window_spec(partition_by, order_by, frame)
        
        window_call = WindowFunctionCall(
            function=WindowFunction.SUM_WINDOW,
            field=field,
            window_spec=window_spec,
            alias=alias
        )
        
        return WindowSelectField(window_function=window_call)
    
    @staticmethod
    def _build_window_spec(
        partition_by: Optional[List[str]] = None,
        order_by: Optional[List[Union[str, tuple]]] = None,
        frame: Optional[WindowFrame] = None
    ) -> WindowSpec:
        """
        构建窗口规范
        
        Args:
            partition_by: 分区字段列表
            order_by: 排序字段列表，可以是字符串或(字段名, 方向)元组
            frame: 窗口框架定义
            
        Returns:
            窗口规范对象
        """
        # 构建分区字段
        partition_fields = None
        if partition_by:
            partition_fields = [PartitionByField(field=field) for field in partition_by]
        
        # 构建排序字段
        order_fields = None
        if order_by:
            order_fields = []
            for order_item in order_by:
                if isinstance(order_item, str):
                    # 字符串形式，默认升序
                    order_fields.append(OrderByField(field=order_item, direction=SortDirection.ASC))
                elif isinstance(order_item, tuple) and len(order_item) == 2:
                    # 元组形式：(字段名, 方向)
                    field_name, direction = order_item
                    if isinstance(direction, str):
                        direction = SortDirection.DESC if direction.upper() == 'DESC' else SortDirection.ASC
                    order_fields.append(OrderByField(field=field_name, direction=direction))
                else:
                    raise ValueError(f"Invalid order_by item: {order_item}")
        
        return WindowSpec(
            partition_by=partition_fields,
            order_by=order_fields,
            frame=frame
        )
    
    @staticmethod
    def create_frame(
        frame_type: WindowFrameType,
        start_bound: WindowFrameBound,
        start_offset: Optional[int] = None,
        end_bound: Optional[WindowFrameBound] = None,
        end_offset: Optional[int] = None
    ) -> WindowFrame:
        """
        创建窗口框架
        
        Args:
            frame_type: 框架类型 (ROWS/RANGE)
            start_bound: 起始边界类型
            start_offset: 起始偏移量
            end_bound: 结束边界类型
            end_offset: 结束偏移量
            
        Returns:
            窗口框架对象
        """
        start_boundary = WindowFrameBoundary(
            bound_type=start_bound,
            offset=start_offset
        )
        
        end_boundary = None
        if end_bound:
            end_boundary = WindowFrameBoundary(
                bound_type=end_bound,
                offset=end_offset
            )
        
        return WindowFrame(
            frame_type=frame_type,
            start_boundary=start_boundary,
            end_boundary=end_boundary
        )