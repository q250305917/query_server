"""
窗口函数方言适配器

处理不同数据源对窗口函数的支持差异，提供统一的窗口函数SQL生成接口
"""

from typing import Dict, List, Optional, Set
from enum import Enum

from .base import SupportedDialect, DialectTranslator, DialectConfig, TranslationResult
from ..models.enums import WindowFunction, WindowFrameType, DataSourceType
from ..models.window_functions import WindowFunctionCall, WindowFrame
from ..builders.window_functions import WindowFunctionBuilder


class WindowFunctionSupport(str, Enum):
    """
    窗口函数支持级别
    """
    FULL = "full"          # 完全支持
    PARTIAL = "partial"    # 部分支持
    LIMITED = "limited"    # 有限支持
    NONE = "none"         # 不支持


class WindowDialectAdapter:
    """
    窗口函数方言适配器
    
    提供跨数据源的窗口函数兼容性处理
    """
    
    # 各数据源支持的窗口函数映射
    DATASOURCE_WINDOW_SUPPORT = {
        DataSourceType.CLICKHOUSE: {
            WindowFunction.ROW_NUMBER: WindowFunctionSupport.FULL,
            WindowFunction.RANK: WindowFunctionSupport.FULL,
            WindowFunction.DENSE_RANK: WindowFunctionSupport.FULL,
            WindowFunction.LAG: WindowFunctionSupport.FULL,
            WindowFunction.LEAD: WindowFunctionSupport.FULL,
            WindowFunction.FIRST_VALUE: WindowFunctionSupport.FULL,
            WindowFunction.LAST_VALUE: WindowFunctionSupport.FULL,
            WindowFunction.NTH_VALUE: WindowFunctionSupport.PARTIAL,  # 某些版本支持
            WindowFunction.SUM_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.AVG_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.COUNT_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.MIN_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.MAX_WINDOW: WindowFunctionSupport.FULL,
        },
        
        DataSourceType.MYSQL: {
            WindowFunction.ROW_NUMBER: WindowFunctionSupport.FULL,
            WindowFunction.RANK: WindowFunctionSupport.FULL,
            WindowFunction.DENSE_RANK: WindowFunctionSupport.FULL,
            WindowFunction.LAG: WindowFunctionSupport.FULL,
            WindowFunction.LEAD: WindowFunctionSupport.FULL,
            WindowFunction.FIRST_VALUE: WindowFunctionSupport.FULL,
            WindowFunction.LAST_VALUE: WindowFunctionSupport.FULL,
            WindowFunction.NTH_VALUE: WindowFunctionSupport.FULL,
            WindowFunction.SUM_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.AVG_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.COUNT_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.MIN_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.MAX_WINDOW: WindowFunctionSupport.FULL,
        },
        
        DataSourceType.POSTGRESQL: {
            WindowFunction.ROW_NUMBER: WindowFunctionSupport.FULL,
            WindowFunction.RANK: WindowFunctionSupport.FULL,
            WindowFunction.DENSE_RANK: WindowFunctionSupport.FULL,
            WindowFunction.LAG: WindowFunctionSupport.FULL,
            WindowFunction.LEAD: WindowFunctionSupport.FULL,
            WindowFunction.FIRST_VALUE: WindowFunctionSupport.FULL,
            WindowFunction.LAST_VALUE: WindowFunctionSupport.FULL,
            WindowFunction.NTH_VALUE: WindowFunctionSupport.FULL,
            WindowFunction.SUM_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.AVG_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.COUNT_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.MIN_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.MAX_WINDOW: WindowFunctionSupport.FULL,
        },
        
        DataSourceType.DORIS: {
            WindowFunction.ROW_NUMBER: WindowFunctionSupport.FULL,
            WindowFunction.RANK: WindowFunctionSupport.FULL,
            WindowFunction.DENSE_RANK: WindowFunctionSupport.FULL,
            WindowFunction.LAG: WindowFunctionSupport.FULL,
            WindowFunction.LEAD: WindowFunctionSupport.FULL,
            WindowFunction.FIRST_VALUE: WindowFunctionSupport.FULL,
            WindowFunction.LAST_VALUE: WindowFunctionSupport.FULL,
            WindowFunction.NTH_VALUE: WindowFunctionSupport.PARTIAL,  # 部分版本支持
            WindowFunction.SUM_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.AVG_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.COUNT_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.MIN_WINDOW: WindowFunctionSupport.FULL,
            WindowFunction.MAX_WINDOW: WindowFunctionSupport.FULL,
        }
    }
    
    # 各数据源对窗口框架的支持
    DATASOURCE_FRAME_SUPPORT = {
        DataSourceType.CLICKHOUSE: {
            WindowFrameType.ROWS: WindowFunctionSupport.FULL,
            WindowFrameType.RANGE: WindowFunctionSupport.LIMITED,  # 某些情况下支持
        },
        
        DataSourceType.MYSQL: {
            WindowFrameType.ROWS: WindowFunctionSupport.FULL,
            WindowFrameType.RANGE: WindowFunctionSupport.FULL,
        },
        
        DataSourceType.POSTGRESQL: {
            WindowFrameType.ROWS: WindowFunctionSupport.FULL,
            WindowFrameType.RANGE: WindowFunctionSupport.FULL,
        },
        
        DataSourceType.DORIS: {
            WindowFrameType.ROWS: WindowFunctionSupport.FULL,
            WindowFrameType.RANGE: WindowFunctionSupport.PARTIAL,
        }
    }
    
    # 数据源特定的函数名称映射
    DATASOURCE_FUNCTION_NAMES = {
        DataSourceType.CLICKHOUSE: {
            # ClickHouse使用不同的函数名
            WindowFunction.DENSE_RANK: "dense_rank",  # 小写
            WindowFunction.FIRST_VALUE: "any",  # 可能使用any()函数
            WindowFunction.LAST_VALUE: "anyLast",
        },
        
        DataSourceType.MYSQL: {
            # MySQL标准命名
        },
        
        DataSourceType.POSTGRESQL: {
            # PostgreSQL标准命名
        },
        
        DataSourceType.DORIS: {
            # Doris基本遵循MySQL语法
        }
    }
    
    def __init__(self, target_datasource: DataSourceType):
        """
        初始化窗口函数方言适配器
        
        Args:
            target_datasource: 目标数据源类型
        """
        self.target_datasource = target_datasource
        
    def check_window_function_support(self, window_function: WindowFunction) -> WindowFunctionSupport:
        """
        检查指定窗口函数在目标数据源中的支持情况
        
        Args:
            window_function: 窗口函数类型
            
        Returns:
            支持级别
        """
        datasource_support = self.DATASOURCE_WINDOW_SUPPORT.get(self.target_datasource, {})
        return datasource_support.get(window_function, WindowFunctionSupport.NONE)
    
    def check_frame_support(self, frame_type: WindowFrameType) -> WindowFunctionSupport:
        """
        检查指定窗口框架在目标数据源中的支持情况
        
        Args:
            frame_type: 窗口框架类型
            
        Returns:
            支持级别
        """
        frame_support = self.DATASOURCE_FRAME_SUPPORT.get(self.target_datasource, {})
        return frame_support.get(frame_type, WindowFunctionSupport.NONE)
    
    def get_adapted_function_name(self, window_function: WindowFunction) -> str:
        """
        获取适配后的函数名称
        
        Args:
            window_function: 窗口函数类型
            
        Returns:
            适配后的函数名称
        """
        # 检查数据源特定映射
        datasource_names = self.DATASOURCE_FUNCTION_NAMES.get(self.target_datasource, {})
        if window_function in datasource_names:
            return datasource_names[window_function]
        
        # 使用标准映射
        standard_mapping = {
            WindowFunction.ROW_NUMBER: "ROW_NUMBER",
            WindowFunction.RANK: "RANK",
            WindowFunction.DENSE_RANK: "DENSE_RANK",
            WindowFunction.LAG: "LAG",
            WindowFunction.LEAD: "LEAD",
            WindowFunction.FIRST_VALUE: "FIRST_VALUE",
            WindowFunction.LAST_VALUE: "LAST_VALUE",
            WindowFunction.NTH_VALUE: "NTH_VALUE",
            WindowFunction.SUM_WINDOW: "SUM",
            WindowFunction.AVG_WINDOW: "AVG",
            WindowFunction.COUNT_WINDOW: "COUNT",
            WindowFunction.MIN_WINDOW: "MIN",
            WindowFunction.MAX_WINDOW: "MAX",
        }
        
        return standard_mapping.get(window_function, str(window_function).upper())
    
    def validate_window_function(self, window_call: WindowFunctionCall) -> List[str]:
        """
        验证窗口函数调用的兼容性
        
        Args:
            window_call: 窗口函数调用
            
        Returns:
            验证警告列表
        """
        warnings = []
        
        # 检查函数支持
        support_level = self.check_window_function_support(window_call.function)
        
        if support_level == WindowFunctionSupport.NONE:
            warnings.append(f"Window function {window_call.function} is not supported in {self.target_datasource}")
        elif support_level == WindowFunctionSupport.LIMITED:
            warnings.append(f"Window function {window_call.function} has limited support in {self.target_datasource}")
        elif support_level == WindowFunctionSupport.PARTIAL:
            warnings.append(f"Window function {window_call.function} has partial support in {self.target_datasource}")
        
        # 检查窗口框架支持
        if window_call.window_spec.frame:
            frame_support = self.check_frame_support(window_call.window_spec.frame.frame_type)
            
            if frame_support == WindowFunctionSupport.NONE:
                warnings.append(f"Window frame type {window_call.window_spec.frame.frame_type} is not supported in {self.target_datasource}")
            elif frame_support != WindowFunctionSupport.FULL:
                warnings.append(f"Window frame type {window_call.window_spec.frame.frame_type} has {frame_support} support in {self.target_datasource}")
        
        # 数据源特定验证
        warnings.extend(self._validate_datasource_specific(window_call))
        
        return warnings
    
    def _validate_datasource_specific(self, window_call: WindowFunctionCall) -> List[str]:
        """
        数据源特定的验证逻辑
        
        Args:
            window_call: 窗口函数调用
            
        Returns:
            验证警告列表
        """
        warnings = []
        
        if self.target_datasource == DataSourceType.CLICKHOUSE:
            # ClickHouse特定验证
            if window_call.function == WindowFunction.NTH_VALUE:
                warnings.append("NTH_VALUE function may not be available in older ClickHouse versions")
            
            # ClickHouse对RANGE框架的支持有限
            if (window_call.window_spec.frame and 
                window_call.window_spec.frame.frame_type == WindowFrameType.RANGE):
                warnings.append("RANGE frames may have limited support in ClickHouse")
        
        elif self.target_datasource == DataSourceType.DORIS:
            # Doris特定验证
            if window_call.function == WindowFunction.NTH_VALUE:
                warnings.append("NTH_VALUE function may require specific Doris version")
        
        return warnings
    
    def get_optimized_sql_hints(self, window_call: WindowFunctionCall) -> List[str]:
        """
        获取针对目标数据源的SQL优化建议
        
        Args:
            window_call: 窗口函数调用
            
        Returns:
            优化建议列表
        """
        hints = []
        
        if self.target_datasource == DataSourceType.CLICKHOUSE:
            # ClickHouse优化建议
            if window_call.window_spec.partition_by:
                hints.append("Consider using appropriate ORDER BY in ClickHouse for better performance")
            
            if window_call.function in [WindowFunction.SUM_WINDOW, WindowFunction.COUNT_WINDOW]:
                hints.append("Aggregation window functions in ClickHouse may benefit from pre-sorting data")
        
        elif self.target_datasource == DataSourceType.MYSQL:
            # MySQL优化建议
            if (window_call.window_spec.partition_by and 
                len(window_call.window_spec.partition_by) > 3):
                hints.append("Large partition key sets may impact MySQL window function performance")
        
        return hints
    
    def create_adapted_builder(self) -> 'WindowFunctionBuilder':
        """
        创建适配目标数据源的窗口函数构建器
        
        Returns:
            适配的窗口函数构建器
        """
        builder = WindowFunctionBuilder(quote_identifiers=True)
        
        # 覆盖函数名称映射方法
        original_get_function_name = builder._get_function_sql_name
        
        def adapted_get_function_name(function: WindowFunction) -> str:
            return self.get_adapted_function_name(function)
        
        builder._get_function_sql_name = adapted_get_function_name
        
        return builder


class WindowCompatibilityChecker:
    """
    窗口函数兼容性检查器
    
    提供跨数据源窗口函数兼容性分析
    """
    
    @staticmethod
    def get_compatibility_matrix() -> Dict[DataSourceType, Dict[WindowFunction, WindowFunctionSupport]]:
        """
        获取完整的兼容性矩阵
        
        Returns:
            数据源到窗口函数支持映射的字典
        """
        return WindowDialectAdapter.DATASOURCE_WINDOW_SUPPORT.copy()
    
    @staticmethod
    def find_compatible_datasources(window_function: WindowFunction) -> List[DataSourceType]:
        """
        查找支持指定窗口函数的数据源列表
        
        Args:
            window_function: 窗口函数类型
            
        Returns:
            支持该函数的数据源列表
        """
        compatible = []
        
        for datasource, functions in WindowDialectAdapter.DATASOURCE_WINDOW_SUPPORT.items():
            support = functions.get(window_function, WindowFunctionSupport.NONE)
            if support in [WindowFunctionSupport.FULL, WindowFunctionSupport.PARTIAL]:
                compatible.append(datasource)
        
        return compatible
    
    @staticmethod
    def get_alternative_implementations(
        window_function: WindowFunction, 
        target_datasource: DataSourceType
    ) -> Optional[str]:
        """
        获取在不支持的数据源中的替代实现建议
        
        Args:
            window_function: 窗口函数类型
            target_datasource: 目标数据源
            
        Returns:
            替代实现建议，如果没有则返回None
        """
        # 基本的替代实现建议
        alternatives = {
            WindowFunction.DENSE_RANK: "Use RANK() with additional logic to handle ties",
            WindowFunction.FIRST_VALUE: "Use MIN() with appropriate window frame",
            WindowFunction.LAST_VALUE: "Use MAX() with appropriate window frame or subquery",
            WindowFunction.NTH_VALUE: "Use LAG/LEAD with calculated offset or subquery",
        }
        
        adapter = WindowDialectAdapter(target_datasource)
        support = adapter.check_window_function_support(window_function)
        
        if support == WindowFunctionSupport.NONE:
            return alternatives.get(window_function)
        
        return None