"""
ClickHouse查询执行器

提供ClickHouse数据源的查询执行功能。
Epic 2 Story 2.4 实现。
"""

import logging
import re
from typing import Any, Dict, List, Optional, AsyncIterator

from ..database.factory import PoolManager
from ..config.models import DataSourceType
from .base import QueryExecutor, QueryResult, ExecutionContext, QueryStatus, ResultFormat, ExecutionMetrics
from .stream import StreamingResult, ResultChunk, StreamProcessor
from .exceptions import QueryExecutionError, QueryTimeoutError
from .formatter import FormatterFactory

logger = logging.getLogger(__name__)


class ClickHouseQueryExecutor(QueryExecutor):
    """ClickHouse查询执行器"""
    
    def __init__(self, name: str, config: Dict[str, Any]):
        super().__init__(name, config)
        
        # ClickHouse特定配置
        self.pool_manager: Optional[PoolManager] = config.get('pool_manager')
        self.supported_formats = [ResultFormat.JSON, ResultFormat.CSV]
        
        # 查询优化配置
        self.optimize_queries = config.get('optimize_queries', True)
        self.enable_compression = config.get('enable_compression', True)
        
        logger.info(f"ClickHouse执行器初始化: {name}")
    
    async def execute_query(self, context: ExecutionContext) -> QueryResult:
        """
        执行ClickHouse查询
        
        Args:
            context: 执行上下文
            
        Returns:
            查询结果
        """
        metrics = self.create_metrics(context.query_id)
        
        try:
            # 验证查询
            if not await self.validate_query(context.query):
                raise QueryExecutionError(
                    "查询语法验证失败",
                    query=context.query,
                    datasource=context.datasource_name
                )
            
            # 优化查询
            optimized_query = self._optimize_query(context.query) if self.optimize_queries else context.query
            
            # 获取连接池
            pool = self.pool_manager.get_pool(context.datasource_name) if self.pool_manager else None
            if not pool:
                raise QueryExecutionError(
                    f"连接池不可用: {context.datasource_name}",
                    query=context.query,
                    datasource=context.datasource_name
                )
            
            # 执行查询
            logger.info(f"执行ClickHouse查询: {context.query_id}")
            
            result_data = await pool.execute_query(
                optimized_query,
                parameters=context.parameters,
                timeout=context.timeout_seconds or self.default_timeout
            )
            
            # 处理结果
            formatted_data, columns = self._process_clickhouse_result(result_data)
            
            # 更新指标
            metrics.rows_processed = len(formatted_data) if formatted_data else 0
            metrics.mark_completed()
            
            # 创建查询结果
            result = self.create_result(
                query_id=context.query_id,
                status=QueryStatus.COMPLETED,
                data=formatted_data,
                columns=columns,
                row_count=metrics.rows_processed,
                execution_time=metrics.execution_time,
                metrics=metrics
            )
            
            logger.info(
                f"ClickHouse查询完成: {context.query_id}, "
                f"行数: {result.row_count}, 耗时: {result.execution_time:.3f}s"
            )
            
            return result
            
        except Exception as e:
            metrics.add_error()
            metrics.mark_completed()
            
            logger.error(f"ClickHouse查询失败 [{context.query_id}]: {e}")
            
            if isinstance(e, QueryExecutionError):
                raise e
            else:
                raise QueryExecutionError(
                    f"ClickHouse查询执行失败: {e}",
                    query=context.query,
                    datasource=context.datasource_name,
                    original_error=e
                )
    
    async def execute_streaming_query(self, context: ExecutionContext) -> AsyncIterator[ResultChunk]:
        """
        执行ClickHouse流式查询
        
        Args:
            context: 执行上下文
            
        Yields:
            结果数据块
        """
        metrics = self.create_metrics(context.query_id)
        
        try:
            # 验证查询
            if not await self.validate_query(context.query):
                raise QueryExecutionError(
                    "流式查询语法验证失败",
                    query=context.query,
                    datasource=context.datasource_name
                )
            
            # 获取连接池
            pool = self.pool_manager.get_pool(context.datasource_name) if self.pool_manager else None
            if not pool:
                raise QueryExecutionError(
                    f"连接池不可用: {context.datasource_name}",
                    query=context.query,
                    datasource=context.datasource_name
                )
            
            logger.info(f"执行ClickHouse流式查询: {context.query_id}")
            
            # 模拟流式查询执行
            # 实际实现中，这里会调用真正的ClickHouse流式接口
            result_data = await pool.execute_query(
                context.query,
                parameters=context.parameters,
                timeout=context.timeout_seconds or self.default_timeout
            )
            
            # 处理结果为流式数据
            formatted_data, columns = self._process_clickhouse_result(result_data)
            
            if formatted_data:
                # 创建流式结果处理器
                streaming_result = StreamingResult(
                    query_id=context.query_id,
                    chunk_size=context.chunk_size
                )
                
                # 添加数据
                await streaming_result.add_data(formatted_data, columns)
                await streaming_result.finalize()
                
                # 返回数据块
                async for chunk in streaming_result.get_chunks():
                    metrics.rows_processed += chunk.row_count
                    yield chunk
            
            metrics.mark_completed()
            
            logger.info(
                f"ClickHouse流式查询完成: {context.query_id}, "
                f"总行数: {metrics.rows_processed}, 耗时: {metrics.execution_time:.3f}s"
            )
            
        except Exception as e:
            metrics.add_error()
            metrics.mark_completed()
            
            logger.error(f"ClickHouse流式查询失败 [{context.query_id}]: {e}")
            raise QueryExecutionError(
                f"ClickHouse流式查询执行失败: {e}",
                query=context.query,
                datasource=context.datasource_name,
                original_error=e
            )
    
    async def validate_query(self, query: str) -> bool:
        """
        验证ClickHouse查询语法
        
        Args:
            query: SQL查询语句
            
        Returns:
            是否有效
        """
        try:
            # 基本的SQL语法检查
            query = query.strip()
            
            if not query:
                return False
            
            # 检查是否为DQL（数据查询语言）
            query_lower = query.lower()
            allowed_statements = ['select', 'show', 'describe', 'explain']
            
            # 移除注释和多余空格
            clean_query = re.sub(r'/\*.*?\*/', '', query_lower, flags=re.DOTALL)
            clean_query = re.sub(r'--.*$', '', clean_query, flags=re.MULTILINE)
            clean_query = ' '.join(clean_query.split())
            
            if not any(clean_query.startswith(stmt) for stmt in allowed_statements):
                return False
            
            # 检查危险的操作
            dangerous_patterns = [
                r'\bdrop\s+table\b',
                r'\bdelete\s+from\b', 
                r'\btruncate\s+table\b',
                r'\balter\s+table\b',
                r'\bcreate\s+table\b'
            ]
            
            for pattern in dangerous_patterns:
                if re.search(pattern, clean_query):
                    return False
            
            return True
            
        except Exception as e:
            logger.warning(f"查询验证异常: {e}")
            return False
    
    def get_supported_formats(self) -> List[ResultFormat]:
        """获取支持的结果格式"""
        return self.supported_formats.copy()
    
    def _optimize_query(self, query: str) -> str:
        """
        优化ClickHouse查询
        
        Args:
            query: 原始查询
            
        Returns:
            优化后的查询
        """
        # 简单的查询优化
        optimized_query = query.strip()
        
        # 添加FORMAT子句（如果没有的话）
        if not re.search(r'\bformat\s+\w+\s*$', optimized_query.lower()):
            # ClickHouse默认使用JSONEachRow格式便于处理
            optimized_query += " FORMAT JSONEachRow"
        
        # 其他优化可以在这里添加
        
        return optimized_query
    
    def _process_clickhouse_result(self, result_data: Any) -> tuple:
        """
        处理ClickHouse查询结果
        
        Args:
            result_data: 原始结果数据
            
        Returns:
            (formatted_data, columns) 元组
        """
        if not result_data:
            return [], []
        
        # 如果结果是列表，直接返回
        if isinstance(result_data, list):
            if result_data and isinstance(result_data[0], dict):
                columns = list(result_data[0].keys())
                return result_data, columns
            else:
                return result_data, []
        
        # 如果结果是单个字典，包装成列表
        elif isinstance(result_data, dict):
            columns = list(result_data.keys())
            return [result_data], columns
        
        # 其他格式，转换为字符串
        else:
            return [{'result': str(result_data)}], ['result']
    
    def _convert_clickhouse_types(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        转换ClickHouse特定数据类型
        
        Args:
            data: 原始数据
            
        Returns:
            转换后的数据
        """
        converted_data = []
        
        for row in data:
            converted_row = {}
            for key, value in row.items():
                # 处理ClickHouse特定类型
                converted_value = self._convert_clickhouse_value(value)
                converted_row[key] = converted_value
            
            converted_data.append(converted_row)
        
        return converted_data
    
    def _convert_clickhouse_value(self, value: Any) -> Any:
        """
        转换单个ClickHouse值
        
        Args:
            value: 原始值
            
        Returns:
            转换后的值
        """
        # 这里可以添加ClickHouse特定类型的转换逻辑
        # 例如：DateTime64、Decimal、Array等
        
        if value is None:
            return None
        elif isinstance(value, (list, tuple)):
            # 处理数组类型
            return [self._convert_clickhouse_value(item) for item in value]
        elif isinstance(value, dict):
            # 处理嵌套结构
            return {k: self._convert_clickhouse_value(v) for k, v in value.items()}
        else:
            # 基本类型直接返回
            return value