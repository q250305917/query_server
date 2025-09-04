"""
窗口函数模型定义

支持各种窗口函数的数据结构定义，包括：
- 基础排名函数：ROW_NUMBER, RANK, DENSE_RANK
- 分析函数：LAG, LEAD, FIRST_VALUE, LAST_VALUE
- OVER子句：PARTITION BY, ORDER BY, 窗口框架
"""

from typing import Optional, List, Union, Any
from pydantic import Field, field_validator, model_validator

from .base import BaseModel
from .enums import WindowFunction, WindowFrameType, WindowFrameBound, SortDirection
from .ordering import OrderByField


class WindowFrameBoundary(BaseModel):
    """
    窗口框架边界定义
    
    支持：
    - UNBOUNDED PRECEDING/FOLLOWING
    - N PRECEDING/FOLLOWING 
    - CURRENT ROW
    """
    
    bound_type: WindowFrameBound = Field(
        ...,
        description="边界类型"
    )
    
    offset: Optional[int] = Field(
        None,
        description="偏移量，用于 N PRECEDING/FOLLOWING",
        ge=0
    )
    
    @model_validator(mode='after')
    def validate_boundary_offset(self):
        """验证边界类型和偏移量的组合"""
        if self.bound_type in [WindowFrameBound.PRECEDING, WindowFrameBound.FOLLOWING]:
            if self.offset is None:
                raise ValueError(f"{self.bound_type} requires offset value")
        elif self.offset is not None:
            if self.bound_type not in [WindowFrameBound.PRECEDING, WindowFrameBound.FOLLOWING]:
                raise ValueError(f"{self.bound_type} does not accept offset")
        
        return self


class WindowFrame(BaseModel):
    """
    窗口框架定义
    
    支持 ROWS 和 RANGE 框架类型，以及起始和结束边界
    """
    
    frame_type: WindowFrameType = Field(
        ...,
        description="框架类型：ROWS 或 RANGE"
    )
    
    start_boundary: WindowFrameBoundary = Field(
        ...,
        description="框架起始边界"
    )
    
    end_boundary: Optional[WindowFrameBoundary] = Field(
        None,
        description="框架结束边界，默认为 CURRENT ROW"
    )
    
    @model_validator(mode='after')
    def validate_frame_boundaries(self):
        """验证框架边界的合理性"""
        # 如果没有指定结束边界，默认为 CURRENT ROW
        if self.end_boundary is None:
            self.end_boundary = WindowFrameBoundary(bound_type=WindowFrameBound.CURRENT_ROW)
        
        return self


class PartitionByField(BaseModel):
    """
    PARTITION BY 字段定义
    
    用于窗口函数的分区字段
    """
    
    field: str = Field(
        ...,
        description="分区字段名",
        examples=["user_id", "department", "category"]
    )
    
    @field_validator('field')
    @classmethod
    def validate_field(cls, v: str) -> str:
        """验证字段名格式"""
        if not v or not v.strip():
            raise ValueError("Field name cannot be empty")
        return v.strip()


class WindowSpec(BaseModel):
    """
    窗口规范定义 (OVER 子句内容)
    
    包含 PARTITION BY、ORDER BY 和窗口框架定义
    """
    
    partition_by: Optional[List[PartitionByField]] = Field(
        None,
        description="PARTITION BY 字段列表"
    )
    
    order_by: Optional[List[OrderByField]] = Field(
        None,
        description="ORDER BY 字段列表"
    )
    
    frame: Optional[WindowFrame] = Field(
        None,
        description="窗口框架定义"
    )
    
    @field_validator('partition_by')
    @classmethod
    def validate_partition_fields(cls, v):
        """验证分区字段，允许空列表"""
        # 空列表是允许的，表示不分区
        return v
    
    @field_validator('order_by')
    @classmethod
    def validate_order_fields(cls, v):
        """验证排序字段，允许空列表"""
        # 空列表是允许的，表示不排序
        return v


class WindowFunctionCall(BaseModel):
    """
    窗口函数调用定义
    
    包含函数类型、参数和窗口规范
    """
    
    function: WindowFunction = Field(
        ...,
        description="窗口函数类型"
    )
    
    field: Optional[str] = Field(
        None,
        description="主要字段参数（某些函数需要）",
        examples=["amount", "salary", "created_at"]
    )
    
    arguments: Optional[List[Union[str, int, float]]] = Field(
        None,
        description="额外函数参数，如 LAG(field, offset, default)",
        examples=[1, "default_value"]
    )
    
    window_spec: WindowSpec = Field(
        ...,
        description="窗口规范 (OVER 子句)"
    )
    
    alias: Optional[str] = Field(
        None,
        description="结果别名",
        examples=["row_num", "prev_amount", "running_total"]
    )
    
    @field_validator('field')
    @classmethod
    def validate_field(cls, v):
        """验证字段名格式"""
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError("Field name cannot be empty")
        return v
    
    @model_validator(mode='after')
    def validate_function_requirements(self):
        """验证不同函数的参数要求"""
        # 排名函数不需要 field 参数
        ranking_functions = [WindowFunction.ROW_NUMBER]
        
        # 需要 field 参数的函数
        field_required_functions = [
            WindowFunction.RANK, WindowFunction.DENSE_RANK,
            WindowFunction.LAG, WindowFunction.LEAD,
            WindowFunction.FIRST_VALUE, WindowFunction.LAST_VALUE,
            WindowFunction.NTH_VALUE,
            WindowFunction.SUM_WINDOW, WindowFunction.AVG_WINDOW,
            WindowFunction.COUNT_WINDOW, WindowFunction.MIN_WINDOW,
            WindowFunction.MAX_WINDOW
        ]
        
        if self.function in ranking_functions:
            if self.field is not None:
                raise ValueError(f"{self.function.value} does not accept field parameter")
        
        elif self.function in field_required_functions:
            if self.field is None:
                raise ValueError(f"{self.function.value} requires field parameter")
        
        # LAG/LEAD 函数参数验证
        if self.function in [WindowFunction.LAG, WindowFunction.LEAD]:
            if self.arguments and len(self.arguments) > 2:
                raise ValueError(f"{self.function.value} accepts at most 2 arguments (offset, default)")
            if self.arguments and len(self.arguments) >= 1:
                offset = self.arguments[0]
                if not isinstance(offset, int) or offset < 1:
                    raise ValueError("Offset must be positive integer")
        
        # NTH_VALUE 函数参数验证
        if self.function == WindowFunction.NTH_VALUE:
            if not self.arguments or len(self.arguments) != 1:
                raise ValueError("NTH_VALUE requires exactly one argument (n)")
            n = self.arguments[0]
            if not isinstance(n, int) or n < 1:
                raise ValueError("NTH_VALUE argument must be positive integer")
        
        return self


class WindowSelectField(BaseModel):
    """
    包含窗口函数的 SELECT 字段
    
    扩展了原有的 SELECT 字段类型，支持窗口函数调用
    """
    
    window_function: WindowFunctionCall = Field(
        ...,
        description="窗口函数调用定义"
    )
    
    def get_alias(self) -> Optional[str]:
        """获取字段别名"""
        return self.window_function.alias