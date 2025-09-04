"""
查询执行器工厂

提供执行器创建、注册和管理功能。
Epic 2 Story 2.4 实现。
"""

import logging
from typing import Dict, Any, Optional, List
from enum import Enum

from ..config.models import DataSourceType
from .base import QueryExecutor, ExecutionContext, QueryResult
from .exceptions import ExecutorConfigurationError, ExecutorError

logger = logging.getLogger(__name__)


class ExecutorFactory:
    """查询执行器工厂"""
    
    def __init__(self):
        self._executors: Dict[DataSourceType, type] = {}
        self._executor_instances: Dict[str, QueryExecutor] = {}
    
    def register_executor(self, 
                         datasource_type: DataSourceType,
                         executor_class: type) -> None:
        """
        注册执行器类
        
        Args:
            datasource_type: 数据源类型
            executor_class: 执行器类
        """
        if not issubclass(executor_class, QueryExecutor):
            raise ExecutorConfigurationError(
                f"执行器类必须继承自QueryExecutor: {executor_class}"
            )
        
        self._executors[datasource_type] = executor_class
        logger.info(f"注册执行器: {datasource_type.value} -> {executor_class.__name__}")
    
    def create_executor(self, 
                       name: str,
                       datasource_type: DataSourceType,
                       config: Dict[str, Any]) -> QueryExecutor:
        """
        创建执行器实例
        
        Args:
            name: 执行器名称
            datasource_type: 数据源类型
            config: 执行器配置
            
        Returns:
            执行器实例
        """
        if datasource_type not in self._executors:
            raise ExecutorConfigurationError(
                f"不支持的数据源类型: {datasource_type}"
            )
        
        executor_class = self._executors[datasource_type]
        
        try:
            executor = executor_class(name, config)
            self._executor_instances[name] = executor
            
            logger.info(f"创建执行器实例: {name} ({datasource_type.value})")
            return executor
            
        except Exception as e:
            logger.error(f"创建执行器失败 [{name}]: {e}")
            raise ExecutorConfigurationError(f"创建执行器失败: {e}")
    
    def get_executor(self, name: str) -> Optional[QueryExecutor]:
        """获取执行器实例"""
        return self._executor_instances.get(name)
    
    def get_supported_types(self) -> List[DataSourceType]:
        """获取支持的数据源类型"""
        return list(self._executors.keys())
    
    def is_supported(self, datasource_type: DataSourceType) -> bool:
        """检查是否支持指定数据源类型"""
        return datasource_type in self._executors
    
    def list_executors(self) -> Dict[str, Dict[str, Any]]:
        """列出所有执行器实例"""
        result = {}
        for name, executor in self._executor_instances.items():
            result[name] = {
                'name': executor.name,
                'class': executor.__class__.__name__,
                'running_queries': executor.get_query_count(),
                'config': {k: v for k, v in executor.config.items() if not k.startswith('_')}
            }
        return result


class ExecutorManager:
    """执行器管理器"""
    
    def __init__(self, factory: Optional[ExecutorFactory] = None):
        self.factory = factory or ExecutorFactory()
        self._datasource_executors: Dict[str, str] = {}  # datasource_name -> executor_name
        self._default_executor: Optional[str] = None
    
    def register_datasource_executor(self, 
                                   datasource_name: str,
                                   executor_name: str) -> None:
        """
        注册数据源对应的执行器
        
        Args:
            datasource_name: 数据源名称
            executor_name: 执行器名称
        """
        self._datasource_executors[datasource_name] = executor_name
        logger.info(f"注册数据源执行器映射: {datasource_name} -> {executor_name}")
    
    def set_default_executor(self, executor_name: str) -> None:
        """设置默认执行器"""
        self._default_executor = executor_name
        logger.info(f"设置默认执行器: {executor_name}")
    
    def get_executor_for_datasource(self, datasource_name: str) -> Optional[QueryExecutor]:
        """
        获取数据源对应的执行器
        
        Args:
            datasource_name: 数据源名称
            
        Returns:
            执行器实例
        """
        executor_name = self._datasource_executors.get(datasource_name)
        
        if not executor_name:
            # 使用默认执行器
            executor_name = self._default_executor
        
        if not executor_name:
            return None
        
        return self.factory.get_executor(executor_name)
    
    async def execute_query(self, 
                          datasource_name: str,
                          query: str,
                          parameters: Optional[Dict[str, Any]] = None,
                          **kwargs) -> QueryResult:
        """
        通过管理器执行查询
        
        Args:
            datasource_name: 数据源名称
            query: SQL查询
            parameters: 查询参数
            **kwargs: 其他执行参数
            
        Returns:
            查询结果
        """
        executor = self.get_executor_for_datasource(datasource_name)
        if not executor:
            raise ExecutorError(f"找不到数据源对应的执行器: {datasource_name}")
        
        # 创建执行上下文
        context = ExecutionContext(
            query_id="",  # 将自动生成
            query=query,
            parameters=parameters,
            datasource_name=datasource_name,
            **kwargs
        )
        
        # 执行查询
        return await executor.execute_with_retry(context)
    
    async def execute_streaming_query(self,
                                    datasource_name: str,
                                    query: str,
                                    parameters: Optional[Dict[str, Any]] = None,
                                    **kwargs):
        """
        通过管理器执行流式查询
        
        Args:
            datasource_name: 数据源名称
            query: SQL查询
            parameters: 查询参数
            **kwargs: 其他执行参数
            
        Returns:
            异步迭代器
        """
        executor = self.get_executor_for_datasource(datasource_name)
        if not executor:
            raise ExecutorError(f"找不到数据源对应的执行器: {datasource_name}")
        
        # 创建执行上下文
        context = ExecutionContext(
            query_id="",  # 将自动生成
            query=query,
            parameters=parameters,
            datasource_name=datasource_name,
            streaming=True,
            **kwargs
        )
        
        # 执行流式查询
        async for result in executor.execute_streaming_query(context):
            yield result
    
    async def cancel_query(self, 
                          datasource_name: str,
                          query_id: str) -> bool:
        """
        取消查询
        
        Args:
            datasource_name: 数据源名称
            query_id: 查询ID
            
        Returns:
            是否成功取消
        """
        executor = self.get_executor_for_datasource(datasource_name)
        if not executor:
            return False
        
        return await executor.cancel_query(query_id)
    
    def get_running_queries(self, 
                          datasource_name: Optional[str] = None) -> Dict[str, List[str]]:
        """
        获取正在运行的查询
        
        Args:
            datasource_name: 数据源名称（可选）
            
        Returns:
            执行器名称到查询ID列表的映射
        """
        result = {}
        
        if datasource_name:
            # 获取指定数据源的查询
            executor = self.get_executor_for_datasource(datasource_name)
            if executor:
                result[executor.name] = executor.get_running_queries()
        else:
            # 获取所有执行器的查询
            for executor_name in self.factory._executor_instances:
                executor = self.factory.get_executor(executor_name)
                if executor:
                    result[executor_name] = executor.get_running_queries()
        
        return result
    
    def get_stats(self) -> Dict[str, Any]:
        """获取管理器统计信息"""
        stats = {
            'total_executors': len(self.factory._executor_instances),
            'datasource_mappings': len(self._datasource_executors),
            'default_executor': self._default_executor,
            'supported_types': [t.value for t in self.factory.get_supported_types()],
            'executors': {}
        }
        
        # 收集每个执行器的统计信息
        for executor_name, executor in self.factory._executor_instances.items():
            stats['executors'][executor_name] = {
                'running_queries': executor.get_query_count(),
                'config': {
                    'default_timeout': executor.default_timeout,
                    'max_retries': executor.max_retries,
                    'max_result_size': executor.max_result_size
                }
            }
        
        return stats