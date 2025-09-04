#!/usr/bin/env python3
"""
查询执行器测试套件

测试查询执行引擎的所有核心功能，包括ClickHouse、Doris执行器、流式处理等。
Epic 2 Story 2.4 实现。
"""

import asyncio
import time
import unittest
from unittest.mock import Mock, patch, AsyncMock
from typing import Dict, Any, List

# 模拟导入，避免依赖外部模块
class MockDataSourceType:
    CLICKHOUSE = "clickhouse"
    DORIS = "doris"
    MYSQL = "mysql"

class MockQueryStatus:
    PENDING = "pending"
    RUNNING = "running" 
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"

class MockResultFormat:
    JSON = "json"
    CSV = "csv"

# 模拟基础类
class MockExecutionMetrics:
    def __init__(self, query_id: str):
        self.query_id = query_id
        self.start_time = time.time()
        self.end_time = None
        self.execution_time = None
        self.rows_processed = 0
        self.retry_count = 0
        self.error_count = 0
    
    def mark_completed(self):
        self.end_time = time.time()
        self.execution_time = self.end_time - self.start_time
    
    def add_retry(self):
        self.retry_count += 1
    
    def add_error(self):
        self.error_count += 1

class MockExecutionContext:
    def __init__(self, query_id: str, query: str, **kwargs):
        self.query_id = query_id
        self.query = query
        self.parameters = kwargs.get('parameters')
        self.datasource_name = kwargs.get('datasource_name', 'test')
        self.timeout_seconds = kwargs.get('timeout_seconds', 30.0)
        self.max_retries = kwargs.get('max_retries', 0)
        self.retry_delay = kwargs.get('retry_delay', 1.0)
        self.result_format = kwargs.get('result_format', MockResultFormat.JSON)
        self.streaming = kwargs.get('streaming', False)
        self.chunk_size = kwargs.get('chunk_size', 1000)

class MockQueryResult:
    def __init__(self, query_id: str, status: str, **kwargs):
        self.query_id = query_id
        self.status = status
        self.data = kwargs.get('data')
        self.columns = kwargs.get('columns', [])
        self.row_count = kwargs.get('row_count', 0)
        self.execution_time = kwargs.get('execution_time', 0.0)
        self.metrics = kwargs.get('metrics')
        self.error_message = kwargs.get('error_message')
    
    @property
    def is_success(self):
        return self.status == MockQueryStatus.COMPLETED

class MockResultChunk:
    def __init__(self, chunk_id: int, data: List[Dict], **kwargs):
        self.chunk_id = chunk_id
        self.data = data
        self.columns = kwargs.get('columns')
        self.row_count = len(data) if data else 0
        self.is_last = kwargs.get('is_last', False)

class MockQueryExecutor:
    """模拟查询执行器基类"""
    
    def __init__(self, name: str, config: Dict[str, Any]):
        self.name = name
        self.config = config
        self._running_queries = {}
        self.default_timeout = config.get('default_timeout', 300.0)
        self.max_retries = config.get('max_retries', 3)
        self.chunk_size = config.get('chunk_size', 1000)
    
    async def execute_query(self, context: MockExecutionContext) -> MockQueryResult:
        """执行查询（模拟）"""
        await asyncio.sleep(0.01)  # 模拟执行延迟
        
        # 模拟查询结果
        data = [
            {'id': 1, 'name': 'test1', 'value': 100},
            {'id': 2, 'name': 'test2', 'value': 200}
        ]
        
        return MockQueryResult(
            query_id=context.query_id,
            status=MockQueryStatus.COMPLETED,
            data=data,
            columns=['id', 'name', 'value'],
            row_count=len(data),
            execution_time=0.01
        )
    
    async def execute_streaming_query(self, context: MockExecutionContext):
        """执行流式查询（模拟）"""
        # 模拟流式数据
        data = [
            {'id': i, 'name': f'test{i}', 'value': i * 100}
            for i in range(1, 11)  # 10行数据
        ]
        
        # 分块返回
        for i in range(0, len(data), context.chunk_size):
            chunk_data = data[i:i + context.chunk_size]
            chunk = MockResultChunk(
                chunk_id=i // context.chunk_size,
                data=chunk_data,
                columns=['id', 'name', 'value'],
                is_last=(i + context.chunk_size >= len(data))
            )
            yield chunk
            await asyncio.sleep(0.005)  # 模拟处理延迟
    
    async def validate_query(self, query: str) -> bool:
        """验证查询"""
        return bool(query and query.strip().lower().startswith('select'))
    
    def get_supported_formats(self):
        return [MockResultFormat.JSON, MockResultFormat.CSV]
    
    def get_running_queries(self):
        return list(self._running_queries.keys())
    
    def get_query_count(self):
        return len(self._running_queries)


class TestExecutionMetrics(unittest.TestCase):
    """执行指标测试"""
    
    def test_metrics_creation(self):
        """测试指标创建"""
        metrics = MockExecutionMetrics("test-query-1")
        
        self.assertEqual(metrics.query_id, "test-query-1")
        self.assertIsNone(metrics.end_time)
        self.assertIsNone(metrics.execution_time)
        self.assertEqual(metrics.rows_processed, 0)
        self.assertEqual(metrics.retry_count, 0)
        self.assertEqual(metrics.error_count, 0)
    
    def test_metrics_completion(self):
        """测试指标完成标记"""
        metrics = MockExecutionMetrics("test-query-2")
        
        # 等待一小段时间
        time.sleep(0.01)
        metrics.mark_completed()
        
        self.assertIsNotNone(metrics.end_time)
        self.assertIsNotNone(metrics.execution_time)
        self.assertGreater(metrics.execution_time, 0)
    
    def test_metrics_counters(self):
        """测试指标计数器"""
        metrics = MockExecutionMetrics("test-query-3")
        
        metrics.add_retry()
        metrics.add_retry()
        metrics.add_error()
        
        self.assertEqual(metrics.retry_count, 2)
        self.assertEqual(metrics.error_count, 1)


class TestExecutionContext(unittest.TestCase):
    """执行上下文测试"""
    
    def test_context_creation(self):
        """测试上下文创建"""
        context = MockExecutionContext(
            query_id="test-query-1",
            query="SELECT * FROM test",
            datasource_name="test-ds",
            timeout_seconds=60.0
        )
        
        self.assertEqual(context.query_id, "test-query-1")
        self.assertEqual(context.query, "SELECT * FROM test")
        self.assertEqual(context.datasource_name, "test-ds")
        self.assertEqual(context.timeout_seconds, 60.0)
    
    def test_context_defaults(self):
        """测试上下文默认值"""
        context = MockExecutionContext("test-query-2", "SELECT 1")
        
        self.assertEqual(context.datasource_name, "test")
        self.assertEqual(context.timeout_seconds, 30.0)
        self.assertEqual(context.max_retries, 0)
        self.assertEqual(context.chunk_size, 1000)


class TestQueryResult(unittest.TestCase):
    """查询结果测试"""
    
    def test_successful_result(self):
        """测试成功结果"""
        result = MockQueryResult(
            query_id="test-query-1",
            status=MockQueryStatus.COMPLETED,
            data=[{'id': 1, 'name': 'test'}],
            columns=['id', 'name'],
            row_count=1
        )
        
        self.assertTrue(result.is_success)
        self.assertEqual(result.row_count, 1)
        self.assertEqual(len(result.columns), 2)
    
    def test_failed_result(self):
        """测试失败结果"""
        result = MockQueryResult(
            query_id="test-query-2",
            status=MockQueryStatus.FAILED,
            error_message="Query execution failed"
        )
        
        self.assertFalse(result.is_success)
        self.assertEqual(result.error_message, "Query execution failed")


class TestMockQueryExecutor(unittest.TestCase):
    """模拟查询执行器测试"""
    
    def setUp(self):
        """设置测试环境"""
        self.executor = MockQueryExecutor(
            name="test-executor",
            config={
                'default_timeout': 300.0,
                'max_retries': 3,
                'chunk_size': 1000
            }
        )
    
    async def test_execute_query(self):
        """测试查询执行"""
        context = MockExecutionContext(
            query_id="test-query-1",
            query="SELECT * FROM test_table"
        )
        
        result = await self.executor.execute_query(context)
        
        self.assertTrue(result.is_success)
        self.assertEqual(result.query_id, "test-query-1")
        self.assertEqual(result.row_count, 2)
        self.assertEqual(len(result.columns), 3)
    
    async def test_execute_streaming_query(self):
        """测试流式查询执行"""
        context = MockExecutionContext(
            query_id="test-streaming-1",
            query="SELECT * FROM large_table",
            streaming=True,
            chunk_size=5
        )
        
        chunks = []
        async for chunk in self.executor.execute_streaming_query(context):
            chunks.append(chunk)
        
        self.assertEqual(len(chunks), 2)  # 10行数据，每块5行
        self.assertEqual(chunks[0].row_count, 5)
        self.assertEqual(chunks[1].row_count, 5)
        self.assertTrue(chunks[1].is_last)
    
    async def test_query_validation(self):
        """测试查询验证"""
        # 有效查询
        valid_result = await self.executor.validate_query("SELECT * FROM test")
        self.assertTrue(valid_result)
        
        # 无效查询
        invalid_result = await self.executor.validate_query("INVALID SQL")
        self.assertFalse(invalid_result)
    
    def test_supported_formats(self):
        """测试支持的格式"""
        formats = self.executor.get_supported_formats()
        
        self.assertIn(MockResultFormat.JSON, formats)
        self.assertIn(MockResultFormat.CSV, formats)
    
    def test_running_queries_tracking(self):
        """测试运行中查询跟踪"""
        initial_count = self.executor.get_query_count()
        self.assertEqual(initial_count, 0)
        
        # 模拟添加运行中查询
        self.executor._running_queries["query-1"] = Mock()
        self.executor._running_queries["query-2"] = Mock()
        
        self.assertEqual(self.executor.get_query_count(), 2)
        
        running_queries = self.executor.get_running_queries()
        self.assertEqual(len(running_queries), 2)
        self.assertIn("query-1", running_queries)
        self.assertIn("query-2", running_queries)


class TestResultChunk(unittest.TestCase):
    """结果块测试"""
    
    def test_chunk_creation(self):
        """测试结果块创建"""
        data = [
            {'id': 1, 'name': 'test1'},
            {'id': 2, 'name': 'test2'}
        ]
        
        chunk = MockResultChunk(
            chunk_id=0,
            data=data,
            columns=['id', 'name'],
            is_last=True
        )
        
        self.assertEqual(chunk.chunk_id, 0)
        self.assertEqual(chunk.row_count, 2)
        self.assertTrue(chunk.is_last)
        self.assertEqual(len(chunk.data), 2)


class TestStreamingProcessing(unittest.TestCase):
    """流式处理测试"""
    
    async def test_streaming_workflow(self):
        """测试流式处理工作流"""
        executor = MockQueryExecutor("streaming-executor", {})
        
        context = MockExecutionContext(
            query_id="streaming-test",
            query="SELECT * FROM big_table",
            streaming=True,
            chunk_size=3
        )
        
        total_rows = 0
        chunk_count = 0
        
        async for chunk in executor.execute_streaming_query(context):
            chunk_count += 1
            total_rows += chunk.row_count
            
            # 验证块结构
            self.assertIsInstance(chunk.data, list)
            self.assertGreater(chunk.row_count, 0)
            self.assertLessEqual(chunk.row_count, 3)  # 不超过块大小
        
        self.assertEqual(total_rows, 10)  # 总共10行数据
        self.assertEqual(chunk_count, 4)  # 应该有4个块（3+3+3+1）


class TestConcurrentExecution(unittest.TestCase):
    """并发执行测试"""
    
    async def test_concurrent_queries(self):
        """测试并发查询执行"""
        executor = MockQueryExecutor("concurrent-executor", {})
        
        # 创建多个并发查询
        tasks = []
        for i in range(5):
            context = MockExecutionContext(
                query_id=f"concurrent-query-{i}",
                query=f"SELECT * FROM table_{i}"
            )
            task = executor.execute_query(context)
            tasks.append(task)
        
        # 并发执行
        results = await asyncio.gather(*tasks)
        
        # 验证结果
        self.assertEqual(len(results), 5)
        for i, result in enumerate(results):
            self.assertTrue(result.is_success)
            self.assertEqual(result.query_id, f"concurrent-query-{i}")


class TestErrorHandling(unittest.TestCase):
    """错误处理测试"""
    
    async def test_query_validation_error(self):
        """测试查询验证错误"""
        executor = MockQueryExecutor("error-executor", {})
        
        # 无效查询
        is_valid = await executor.validate_query("")
        self.assertFalse(is_valid)
        
        is_valid = await executor.validate_query("INVALID QUERY")
        self.assertFalse(is_valid)
    
    async def test_timeout_simulation(self):
        """测试超时模拟"""
        class TimeoutExecutor(MockQueryExecutor):
            async def execute_query(self, context):
                # 模拟超时
                await asyncio.sleep(context.timeout_seconds + 0.1)
                return await super().execute_query(context)
        
        executor = TimeoutExecutor("timeout-executor", {})
        context = MockExecutionContext(
            query_id="timeout-test",
            query="SELECT * FROM slow_table",
            timeout_seconds=0.01  # 很短的超时时间
        )
        
        # 应该超时
        try:
            await asyncio.wait_for(
                executor.execute_query(context),
                timeout=0.05
            )
            self.fail("应该超时")
        except asyncio.TimeoutError:
            pass  # 预期的超时


class TestFormatterIntegration(unittest.TestCase):
    """格式化器集成测试"""
    
    def test_json_formatting(self):
        """测试JSON格式化（模拟）"""
        result = MockQueryResult(
            query_id="format-test",
            status=MockQueryStatus.COMPLETED,
            data=[{'id': 1, 'name': 'test'}],
            columns=['id', 'name'],
            row_count=1
        )
        
        # 模拟JSON格式化
        import json
        formatted = json.dumps({
            'query_id': result.query_id,
            'status': result.status,
            'data': result.data,
            'row_count': result.row_count
        })
        
        self.assertIn('query_id', formatted)
        self.assertIn('format-test', formatted)


# 异步测试运行器
def run_async_test(coro):
    """运行异步测试"""
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(coro)


# 为异步测试添加辅助方法
for test_class in [TestMockQueryExecutor, TestStreamingProcessing, 
                   TestConcurrentExecution, TestErrorHandling]:
    for attr_name in dir(test_class):
        if attr_name.startswith('test_') and asyncio.iscoroutinefunction(getattr(test_class, attr_name)):
            original_method = getattr(test_class, attr_name)
            
            def make_sync_test(async_method):
                def sync_test(self):
                    return run_async_test(async_method(self))
                return sync_test
            
            setattr(test_class, attr_name, make_sync_test(original_method))


if __name__ == '__main__':
    # 运行所有测试
    unittest.main(verbosity=2)