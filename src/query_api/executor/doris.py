"""
Doris查询执行器

提供Doris数据源的查询执行功能，基于MySQL协议。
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


class DorisQueryExecutor(QueryExecutor):
    """Doris查询执行器"""
    
    def __init__(self, name: str, config: Dict[str, Any]):
        super().__init__(name, config)
        
        # Doris特定配置
        self.pool_manager: Optional[PoolManager] = config.get('pool_manager')
        self.supported_formats = [ResultFormat.JSON, ResultFormat.CSV]
        
        # Doris特性配置
        self.enable_stream_load = config.get('enable_stream_load', True)
        self.enable_vectorized_engine = config.get('enable_vectorized_engine', True)
        self.fe_host = config.get('fe_host', 'localhost')
        
        logger.info(f"Doris执行器初始化: {name}")
    
    async def execute_query(self, context: ExecutionContext) -> QueryResult:
        """
        执行Doris查询
        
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
            
            # 处理Doris特定查询
            processed_query = self._process_doris_query(context.query)
            
            # 获取连接池
            pool = self.pool_manager.get_pool(context.datasource_name) if self.pool_manager else None
            if not pool:
                raise QueryExecutionError(
                    f"Doris连接池不可用: {context.datasource_name}",
                    query=context.query,
                    datasource=context.datasource_name
                )
            
            logger.info(f"执行Doris查询: {context.query_id}")
            
            # 检查是否为Stream Load查询
            if self._is_stream_load_query(processed_query):
                result_data = await self._execute_stream_load(
                    pool, processed_query, context
                )
            else:
                # 执行标准查询
                result_data = await pool.execute_query(
                    processed_query,
                    parameters=context.parameters,
                    timeout=context.timeout_seconds or self.default_timeout
                )
            
            # 处理结果
            formatted_data, columns = self._process_doris_result(result_data)
            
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
                metrics=metrics,
                metadata={
                    'doris_version': await self._get_doris_version(pool),
                    'vectorized_engine': self.enable_vectorized_engine
                }
            )
            
            logger.info(
                f"Doris查询完成: {context.query_id}, "
                f"行数: {result.row_count}, 耗时: {result.execution_time:.3f}s"
            )
            
            return result
            
        except Exception as e:
            metrics.add_error()
            metrics.mark_completed()
            
            logger.error(f"Doris查询失败 [{context.query_id}]: {e}")
            
            if isinstance(e, QueryExecutionError):
                raise e
            else:
                raise QueryExecutionError(
                    f"Doris查询执行失败: {e}",
                    query=context.query,
                    datasource=context.datasource_name,
                    original_error=e
                )
    
    async def execute_streaming_query(self, context: ExecutionContext) -> AsyncIterator[ResultChunk]:
        """
        执行Doris流式查询
        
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
                    f"Doris连接池不可用: {context.datasource_name}",
                    query=context.query,
                    datasource=context.datasource_name
                )
            
            logger.info(f"执行Doris流式查询: {context.query_id}")
            
            # 处理查询
            processed_query = self._process_doris_query(context.query)
            
            # 执行查询
            result_data = await pool.execute_query(
                processed_query,
                parameters=context.parameters,
                timeout=context.timeout_seconds or self.default_timeout
            )
            
            # 处理结果为流式数据
            formatted_data, columns = self._process_doris_result(result_data)
            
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
                f"Doris流式查询完成: {context.query_id}, "
                f"总行数: {metrics.rows_processed}, 耗时: {metrics.execution_time:.3f}s"
            )
            
        except Exception as e:
            metrics.add_error()
            metrics.mark_completed()
            
            logger.error(f"Doris流式查询失败 [{context.query_id}]: {e}")
            raise QueryExecutionError(
                f"Doris流式查询执行失败: {e}",
                query=context.query,
                datasource=context.datasource_name,
                original_error=e
            )
    
    async def validate_query(self, query: str) -> bool:
        """
        验证Doris查询语法
        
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
            
            # 检查是否为合法的查询语句
            query_lower = query.lower()
            allowed_statements = [
                'select', 'show', 'describe', 'desc', 'explain', 
                'load', 'stream'  # Doris特有的加载语句
            ]
            
            # 移除注释和多余空格
            clean_query = re.sub(r'/\*.*?\*/', '', query_lower, flags=re.DOTALL)
            clean_query = re.sub(r'--.*$', '', clean_query, flags=re.MULTILINE)
            clean_query = ' '.join(clean_query.split())
            
            if not any(clean_query.startswith(stmt) for stmt in allowed_statements):
                return False
            
            # 检查Doris特定的语法
            if self._is_stream_load_query(clean_query):
                return self._validate_stream_load_query(clean_query)
            
            # 检查危险的操作
            dangerous_patterns = [
                r'\bdrop\s+(table|database|view)\b',
                r'\bdelete\s+from\b',
                r'\btruncate\s+table\b',
                r'\balter\s+(table|database)\b',
                r'\bcreate\s+(table|database)\b'
            ]
            
            for pattern in dangerous_patterns:
                if re.search(pattern, clean_query):
                    return False
            
            return True
            
        except Exception as e:
            logger.warning(f"Doris查询验证异常: {e}")
            return False
    
    def get_supported_formats(self) -> List[ResultFormat]:
        """获取支持的结果格式"""
        return self.supported_formats.copy()
    
    def _process_doris_query(self, query: str) -> str:
        """
        处理Doris查询，应用Doris特定的优化和转换
        
        Args:
            query: 原始查询
            
        Returns:
            处理后的查询
        """
        processed_query = query.strip()
        
        # Doris SQL方言处理
        processed_query = self._convert_doris_functions(processed_query)
        
        # 添加Doris特定的优化Hint
        if self.enable_vectorized_engine and 'select' in processed_query.lower():
            # 启用向量化引擎
            if not re.search(r'/\*.*vectorized.*\*/', processed_query, re.IGNORECASE):
                processed_query = f"/*+SET_VAR(enable_vectorized_engine=true)*/ {processed_query}"
        
        return processed_query
    
    def _convert_doris_functions(self, query: str) -> str:
        """
        转换Doris特定函数
        
        Args:
            query: 原始查询
            
        Returns:
            转换后的查询
        """
        # Doris函数映射和转换
        doris_conversions = {
            # 示例转换，实际可根据需要扩展
            r'\bnow\(\)': 'now()',
            r'\bcurrent_timestamp\(\)': 'now()',
        }
        
        converted_query = query
        for pattern, replacement in doris_conversions.items():
            converted_query = re.sub(pattern, replacement, converted_query, flags=re.IGNORECASE)
        
        return converted_query
    
    def _is_stream_load_query(self, query: str) -> bool:
        """检查是否为Stream Load查询"""
        query_lower = query.lower().strip()
        return (query_lower.startswith('load') and 'label' in query_lower) or \
               query_lower.startswith('stream load')
    
    def _validate_stream_load_query(self, query: str) -> bool:
        """验证Stream Load查询语法"""
        # Stream Load查询的基本格式检查
        query_lower = query.lower()
        
        if query_lower.startswith('load'):
            # LOAD LABEL格式
            return 'label' in query_lower and 'into' in query_lower
        elif query_lower.startswith('stream load'):
            # STREAM LOAD格式
            return 'into' in query_lower
        
        return False
    
    async def _execute_stream_load(self, pool, query: str, context: ExecutionContext) -> Any:
        """
        执行Stream Load查询
        
        Args:
            pool: 连接池
            query: Stream Load查询
            context: 执行上下文
            
        Returns:
            Stream Load执行结果
        """
        if not self.enable_stream_load:
            raise QueryExecutionError(
                "Stream Load功能未启用",
                query=query,
                datasource=context.datasource_name
            )
        
        logger.info(f"执行Doris Stream Load: {query}")
        
        # 这里会调用Doris特定的Stream Load API
        # 实际实现中需要使用Doris的Stream Load HTTP接口
        result = await pool.execute_doris_query(
            query,
            use_stream_load=True,
            timeout=context.timeout_seconds or self.default_timeout
        )
        
        return result
    
    def _process_doris_result(self, result_data: Any) -> tuple:
        """
        处理Doris查询结果
        
        Args:
            result_data: 原始结果数据
            
        Returns:
            (formatted_data, columns) 元组
        """
        if not result_data:
            return [], []
        
        # 处理MySQL协议格式的结果
        if isinstance(result_data, list):
            if result_data and isinstance(result_data[0], dict):
                columns = list(result_data[0].keys())
                # 应用Doris特定的数据类型转换
                converted_data = self._convert_doris_types(result_data)
                return converted_data, columns
            else:
                return result_data, []
        
        elif isinstance(result_data, dict):
            # Stream Load结果或单行结果
            if 'status' in result_data and 'loaded_rows' in result_data:
                # Stream Load结果
                return [result_data], ['status', 'loaded_rows', 'filtered_rows', 'error_url']
            else:
                # 普通单行结果
                columns = list(result_data.keys())
                converted_data = self._convert_doris_types([result_data])
                return converted_data, columns
        
        else:
            # 其他格式，转换为字符串
            return [{'result': str(result_data)}], ['result']
    
    def _convert_doris_types(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        转换Doris特定数据类型
        
        Args:
            data: 原始数据
            
        Returns:
            转换后的数据
        """
        converted_data = []
        
        for row in data:
            converted_row = {}
            for key, value in row.items():
                # 处理Doris特定类型
                converted_value = self._convert_doris_value(value)
                converted_row[key] = converted_value
            
            converted_data.append(converted_row)
        
        return converted_data
    
    def _convert_doris_value(self, value: Any) -> Any:
        """
        转换单个Doris值
        
        Args:
            value: 原始值
            
        Returns:
            转换后的值
        """
        # Doris特定类型转换逻辑
        if value is None:
            return None
        elif isinstance(value, (list, tuple)):
            # 处理数组类型（Doris支持Array类型）
            return [self._convert_doris_value(item) for item in value]
        elif isinstance(value, dict):
            # 处理JSON类型
            return {k: self._convert_doris_value(v) for k, v in value.items()}
        else:
            # 基本类型直接返回
            return value
    
    async def _get_doris_version(self, pool) -> str:
        """
        获取Doris版本信息
        
        Args:
            pool: 连接池
            
        Returns:
            Doris版本字符串
        """
        try:
            result = await pool.execute_query("SELECT VERSION()", timeout=5.0)
            if result and isinstance(result, list) and result:
                return str(result[0].get('VERSION()', 'Unknown'))
            return 'Unknown'
        except Exception:
            return 'Unknown'