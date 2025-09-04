"""
结果格式化器

提供多种格式的查询结果格式化功能，支持JSON、CSV等格式。
Epic 2 Story 2.4 实现。
"""

import json
import csv
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Union
from io import StringIO
from datetime import datetime, date
from decimal import Decimal

from .base import QueryResult, ResultFormat
from .stream import ResultChunk
from .exceptions import ResultProcessingError


class ResultFormatter(ABC):
    """结果格式化器抽象基类"""
    
    @abstractmethod
    def format_result(self, result: QueryResult) -> Any:
        """
        格式化查询结果
        
        Args:
            result: 查询结果
            
        Returns:
            格式化后的结果
        """
        pass
    
    @abstractmethod
    def format_chunk(self, chunk: ResultChunk) -> Any:
        """
        格式化结果块
        
        Args:
            chunk: 结果数据块
            
        Returns:
            格式化后的数据块
        """
        pass
    
    @abstractmethod
    def get_content_type(self) -> str:
        """获取内容类型"""
        pass


class JSONResultFormatter(ResultFormatter):
    """JSON结果格式化器"""
    
    def __init__(self, ensure_ascii: bool = False, indent: Optional[int] = None):
        self.ensure_ascii = ensure_ascii
        self.indent = indent
    
    def format_result(self, result: QueryResult) -> str:
        """格式化为JSON字符串"""
        try:
            result_dict = {
                'query_id': result.query_id,
                'status': result.status.value,
                'data': self._serialize_data(result.data),
                'columns': result.columns,
                'row_count': result.row_count,
                'execution_time': result.execution_time,
                'metadata': result.metadata
            }
            
            if result.is_failed:
                result_dict['error'] = {
                    'message': result.error_message,
                    'code': result.error_code
                }
            
            if result.metrics:
                result_dict['metrics'] = {
                    'rows_processed': result.metrics.rows_processed,
                    'bytes_processed': result.metrics.bytes_processed,
                    'memory_usage': result.metrics.memory_usage,
                    'retry_count': result.metrics.retry_count,
                    'error_count': result.metrics.error_count
                }
            
            return json.dumps(
                result_dict, 
                ensure_ascii=self.ensure_ascii,
                indent=self.indent,
                default=self._json_serializer
            )
            
        except Exception as e:
            raise ResultProcessingError(
                f"JSON格式化失败: {e}",
                format_type="json",
                original_error=e
            )
    
    def format_chunk(self, chunk: ResultChunk) -> str:
        """格式化结果块为JSON"""
        try:
            chunk_dict = {
                'chunk_id': chunk.chunk_id,
                'data': self._serialize_data(chunk.data),
                'columns': chunk.columns,
                'row_count': chunk.row_count,
                'is_last': chunk.is_last,
                'metadata': chunk.metadata
            }
            
            return json.dumps(
                chunk_dict,
                ensure_ascii=self.ensure_ascii,
                indent=self.indent,
                default=self._json_serializer
            )
            
        except Exception as e:
            raise ResultProcessingError(
                f"JSON块格式化失败: {e}",
                format_type="json",
                original_error=e
            )
    
    def get_content_type(self) -> str:
        """获取JSON内容类型"""
        return "application/json"
    
    def _serialize_data(self, data: Any) -> Any:
        """序列化数据，处理特殊类型"""
        if isinstance(data, list):
            return [self._serialize_item(item) for item in data]
        else:
            return self._serialize_item(data)
    
    def _serialize_item(self, item: Any) -> Any:
        """序列化单个数据项"""
        if isinstance(item, dict):
            return {k: self._serialize_value(v) for k, v in item.items()}
        else:
            return self._serialize_value(item)
    
    def _serialize_value(self, value: Any) -> Any:
        """序列化单个值"""
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        elif isinstance(value, Decimal):
            return float(value)
        elif hasattr(value, '__dict__'):
            # 对象转换为字典
            return self._serialize_item(value.__dict__)
        else:
            return value
    
    def _json_serializer(self, obj: Any) -> Any:
        """JSON序列化器，处理不可序列化的对象"""
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        elif isinstance(obj, Decimal):
            return float(obj)
        elif hasattr(obj, '__dict__'):
            return obj.__dict__
        else:
            return str(obj)


class CSVResultFormatter(ResultFormatter):
    """CSV结果格式化器"""
    
    def __init__(self, 
                 delimiter: str = ',',
                 quotechar: str = '"',
                 include_header: bool = True):
        self.delimiter = delimiter
        self.quotechar = quotechar
        self.include_header = include_header
    
    def format_result(self, result: QueryResult) -> str:
        """格式化为CSV字符串"""
        try:
            if not result.data or not isinstance(result.data, list):
                return ""
            
            output = StringIO()
            
            # 确定列名
            columns = result.columns
            if not columns and result.data:
                # 从第一行数据推断列名
                first_row = result.data[0]
                if isinstance(first_row, dict):
                    columns = list(first_row.keys())
                else:
                    columns = [f"column_{i}" for i in range(len(first_row))]
            
            if not columns:
                return ""
            
            writer = csv.writer(
                output,
                delimiter=self.delimiter,
                quotechar=self.quotechar,
                quoting=csv.QUOTE_MINIMAL
            )
            
            # 写入标题行
            if self.include_header:
                writer.writerow(columns)
            
            # 写入数据行
            for row in result.data:
                if isinstance(row, dict):
                    csv_row = [self._serialize_csv_value(row.get(col, '')) for col in columns]
                else:
                    csv_row = [self._serialize_csv_value(val) for val in row]
                writer.writerow(csv_row)
            
            return output.getvalue()
            
        except Exception as e:
            raise ResultProcessingError(
                f"CSV格式化失败: {e}",
                format_type="csv", 
                original_error=e
            )
    
    def format_chunk(self, chunk: ResultChunk) -> str:
        """格式化结果块为CSV"""
        try:
            if not chunk.data:
                return ""
            
            output = StringIO()
            
            # 确定列名
            columns = chunk.columns
            if not columns and chunk.data:
                first_row = chunk.data[0]
                if isinstance(first_row, dict):
                    columns = list(first_row.keys())
                else:
                    columns = [f"column_{i}" for i in range(len(first_row))]
            
            if not columns:
                return ""
            
            writer = csv.writer(
                output,
                delimiter=self.delimiter,
                quotechar=self.quotechar,
                quoting=csv.QUOTE_MINIMAL
            )
            
            # 对于第一个块且包含标题时，写入标题行
            if chunk.chunk_id == 0 and self.include_header:
                writer.writerow(columns)
            
            # 写入数据行
            for row in chunk.data:
                if isinstance(row, dict):
                    csv_row = [self._serialize_csv_value(row.get(col, '')) for col in columns]
                else:
                    csv_row = [self._serialize_csv_value(val) for val in row]
                writer.writerow(csv_row)
            
            return output.getvalue()
            
        except Exception as e:
            raise ResultProcessingError(
                f"CSV块格式化失败: {e}",
                format_type="csv",
                original_error=e
            )
    
    def get_content_type(self) -> str:
        """获取CSV内容类型"""
        return "text/csv"
    
    def _serialize_csv_value(self, value: Any) -> str:
        """序列化CSV值"""
        if value is None:
            return ""
        elif isinstance(value, bool):
            return "true" if value else "false"
        elif isinstance(value, (datetime, date)):
            return value.isoformat()
        elif isinstance(value, Decimal):
            return str(value)
        elif isinstance(value, (list, dict)):
            return json.dumps(value, ensure_ascii=False)
        else:
            return str(value)


class FormatterFactory:
    """格式化器工厂"""
    
    _formatters = {
        ResultFormat.JSON: JSONResultFormatter,
        ResultFormat.CSV: CSVResultFormatter,
    }
    
    @classmethod
    def create_formatter(cls, 
                        result_format: ResultFormat, 
                        **kwargs) -> ResultFormatter:
        """
        创建格式化器
        
        Args:
            result_format: 结果格式
            **kwargs: 格式化器参数
            
        Returns:
            格式化器实例
        """
        if result_format not in cls._formatters:
            raise ResultProcessingError(
                f"不支持的格式: {result_format}",
                format_type=result_format.value
            )
        
        formatter_class = cls._formatters[result_format]
        return formatter_class(**kwargs)
    
    @classmethod
    def get_supported_formats(cls) -> List[ResultFormat]:
        """获取支持的格式列表"""
        return list(cls._formatters.keys())
    
    @classmethod
    def register_formatter(cls, 
                          result_format: ResultFormat,
                          formatter_class: type) -> None:
        """
        注册自定义格式化器
        
        Args:
            result_format: 结果格式
            formatter_class: 格式化器类
        """
        if not issubclass(formatter_class, ResultFormatter):
            raise ValueError("格式化器类必须继承自ResultFormatter")
        
        cls._formatters[result_format] = formatter_class