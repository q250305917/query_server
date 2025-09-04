"""
监控功能测试模块。

测试Prometheus指标收集、中间件和监控收集器的功能。
"""

import pytest
import asyncio
import time
from unittest.mock import Mock, patch, AsyncMock
from fastapi.testclient import TestClient
from fastapi import FastAPI

from src.query_api.monitoring.metrics import MetricsRegistry, get_metrics_registry
from src.query_api.monitoring.middleware import PrometheusMiddleware, setup_metrics_endpoint
from src.query_api.monitoring.collector import (
    ConnectionPoolCollector,
    QueryPerformanceCollector,
    APIMetricsCollector,
    get_connection_pool_collector,
    get_query_performance_collector,
    get_api_metrics_collector
)
from src.query_api.monitoring.decorators import (
    monitor_connection_pool_operation,
    monitor_query_execution,
    ConnectionPoolMonitor
)


class TestMetricsRegistry:
    """测试指标注册中心。"""
    
    def test_metrics_registry_initialization(self):
        """测试指标注册中心初始化。"""
        registry = MetricsRegistry()
        
        # 检查基础指标是否已注册
        expected_metrics = [
            "app_info",
            "http_requests_total", 
            "http_request_duration_seconds",
            "db_pool_active_connections",
            "db_pool_idle_connections",
            "db_pool_wait_time_seconds",
            "query_execution_total",
            "query_execution_duration_seconds",
            "query_result_rows",
            "errors_total",
            "active_requests"
        ]
        
        metric_names = registry.get_metrics_names()
        for expected in expected_metrics:
            assert expected in metric_names
    
    def test_http_request_recording(self):
        """测试HTTP请求指标记录。"""
        registry = MetricsRegistry()
        
        # 记录HTTP请求
        registry.record_http_request(
            method="GET",
            endpoint="api_query",
            status_code=200,
            duration=0.5
        )
        
        # 生成指标输出并验证
        output = registry.generate_metrics_output().decode('utf-8')
        assert 'http_requests_total{endpoint="api_query",method="GET",status_code="200"} 1.0' in output
        assert 'http_request_duration_seconds_bucket' in output
    
    def test_query_execution_recording(self):
        """测试查询执行指标记录。"""
        registry = MetricsRegistry()
        
        # 记录查询执行
        registry.record_query_execution(
            database_type="mysql",
            query_type="SELECT",
            status="success",
            duration=1.2,
            result_rows=100
        )
        
        # 验证指标
        output = registry.generate_metrics_output().decode('utf-8')
        assert 'query_execution_total{database_type="mysql",query_type="SELECT",status="success"} 1.0' in output
    
    def test_connection_pool_metrics(self):
        """测试连接池指标。"""
        registry = MetricsRegistry()
        
        # 更新连接池指标
        registry.update_connection_pool_metrics(
            pool_name="test_pool",
            database_type="mysql",
            active_connections=5,
            idle_connections=3
        )
        
        # 记录连接等待时间
        registry.record_connection_wait_time(
            pool_name="test_pool",
            database_type="mysql",
            wait_time=0.1
        )
        
        # 验证指标
        output = registry.generate_metrics_output().decode('utf-8')
        assert 'db_pool_active_connections{database_type="mysql",pool_name="test_pool"} 5.0' in output
        assert 'db_pool_idle_connections{database_type="mysql",pool_name="test_pool"} 3.0' in output
    
    def test_error_recording(self):
        """测试错误指标记录。"""
        registry = MetricsRegistry()
        
        # 记录错误
        registry.record_error("validation_error", "api_endpoint")
        registry.record_error("connection_timeout", "connection_pool")
        
        # 验证指标
        output = registry.generate_metrics_output().decode('utf-8')
        assert 'errors_total{component="api_endpoint",error_type="validation_error"} 1.0' in output
        assert 'errors_total{component="connection_pool",error_type="connection_timeout"} 1.0' in output
    
    def test_active_requests_tracking(self):
        """测试活跃请求跟踪。"""
        registry = MetricsRegistry()
        
        # 设置活跃请求数
        registry.set_active_requests(15)
        
        # 验证指标
        output = registry.generate_metrics_output().decode('utf-8')
        assert 'active_requests 15.0' in output
    
    def test_custom_metric_registration(self):
        """测试自定义指标注册。"""
        from prometheus_client import Counter
        
        registry = MetricsRegistry()
        
        # 创建自定义指标
        custom_counter = Counter(
            'custom_test_counter',
            'Test custom counter',
            registry=registry._registry
        )
        
        # 注册自定义指标
        registry.register_custom_metric('custom_test_counter', custom_counter)
        
        # 验证注册
        assert registry.has_metric('custom_test_counter')
        assert registry.get_metric('custom_test_counter') is custom_counter
    
    def test_global_registry_singleton(self):
        """测试全局注册中心单例。"""
        registry1 = get_metrics_registry()
        registry2 = get_metrics_registry()
        
        # 应该是同一个实例
        assert registry1 is registry2


class TestPrometheusMiddleware:
    """测试Prometheus中间件。"""
    
    @pytest.fixture
    def app_with_middleware(self):
        """创建带中间件的测试应用。"""
        app = FastAPI()
        
        # 添加监控中间件
        app.add_middleware(PrometheusMiddleware)
        
        # 添加测试端点
        @app.get("/test")
        async def test_endpoint():
            return {"message": "test"}
        
        @app.get("/test_error")
        async def test_error_endpoint():
            raise ValueError("Test error")
        
        # 添加metrics端点
        setup_metrics_endpoint(app)
        
        return app
    
    def test_middleware_request_tracking(self, app_with_middleware):
        """测试中间件请求跟踪。"""
        client = TestClient(app_with_middleware)
        
        # 发送测试请求
        response = client.get("/test")
        assert response.status_code == 200
        
        # 检查metrics端点
        metrics_response = client.get("/metrics")
        assert metrics_response.status_code == 200
        
        metrics_content = metrics_response.content.decode('utf-8')
        
        # 验证HTTP请求指标被记录
        assert 'http_requests_total' in metrics_content
        assert 'http_request_duration_seconds' in metrics_content
        assert 'endpoint="other"' in metrics_content  # /test会被归类为other
    
    def test_middleware_error_handling(self, app_with_middleware):
        """测试中间件错误处理。"""
        client = TestClient(app_with_middleware)
        
        # 发送会导致错误的请求
        with pytest.raises(ValueError):
            client.get("/test_error")
        
        # 检查metrics
        metrics_response = client.get("/metrics")
        metrics_content = metrics_response.content.decode('utf-8')
        
        # 应该记录了错误请求
        assert 'http_requests_total' in metrics_content
    
    def test_endpoint_normalization(self):
        """测试端点路径标准化。"""
        app = FastAPI()
        middleware = PrometheusMiddleware(app)
        
        # 测试各种路径的标准化
        test_cases = [
            ("/", "root"),
            ("/docs", "docs"),
            ("/metrics", "metrics"),
            ("/api/v1/query", "api_query"),
            ("/api/v1/health", "api_health"),
            ("/static/test.css", "static"),
            ("/unknown/path", "other")
        ]
        
        for path, expected in test_cases:
            result = middleware._normalize_endpoint(path)
            assert result == expected


class TestConnectionPoolCollector:
    """测试连接池收集器。"""
    
    def test_pool_status_update(self):
        """测试连接池状态更新。"""
        collector = ConnectionPoolCollector()
        
        # 更新连接池状态
        collector.update_pool_status(
            pool_name="test_pool",
            database_type="mysql",
            active_connections=5,
            idle_connections=3,
            max_connections=10
        )
        
        # 获取统计信息
        stats = collector.get_pool_statistics()
        assert "mysql:test_pool" in stats
        
        pool_stats = stats["mysql:test_pool"]
        assert pool_stats["active_connections"] == 5
        assert pool_stats["idle_connections"] == 3
        assert pool_stats["total_connections"] == 8
        assert pool_stats["max_connections"] == 10
    
    def test_connection_acquisition_recording(self):
        """测试连接获取记录。"""
        collector = ConnectionPoolCollector()
        
        # 记录成功的连接获取
        collector.record_connection_acquisition(
            pool_name="test_pool",
            database_type="mysql",
            wait_time=0.05,
            success=True
        )
        
        # 记录失败的连接获取
        collector.record_connection_acquisition(
            pool_name="test_pool",
            database_type="mysql",
            wait_time=1.0,
            success=False
        )
        
        # 应该记录到全局指标中
        registry = get_metrics_registry()
        output = registry.generate_metrics_output().decode('utf-8')
        assert 'db_pool_wait_time_seconds' in output


class TestQueryPerformanceCollector:
    """测试查询性能收集器。"""
    
    @pytest.mark.asyncio
    async def test_query_execution_tracking(self):
        """测试查询执行跟踪。"""
        collector = QueryPerformanceCollector()
        
        # 使用上下文管理器跟踪查询
        with collector.track_query_execution(
            database_type="mysql",
            query_type="SELECT"
        ) as context:
            # 模拟查询执行
            await asyncio.sleep(0.1)
            context.result_rows = 50
        
        # 验证指标记录
        registry = get_metrics_registry()
        output = registry.generate_metrics_output().decode('utf-8')
        assert 'query_execution_total{database_type="mysql",query_type="SELECT",status="success"}' in output
        assert 'query_execution_duration_seconds' in output
    
    @pytest.mark.asyncio 
    async def test_query_execution_error_tracking(self):
        """测试查询执行错误跟踪。"""
        collector = QueryPerformanceCollector()
        
        # 模拟查询执行失败
        with pytest.raises(ValueError):
            with collector.track_query_execution(
                database_type="mysql",
                query_type="SELECT"
            ) as context:
                await asyncio.sleep(0.05)
                raise ValueError("Test query error")
        
        # 验证错误被记录
        registry = get_metrics_registry()
        output = registry.generate_metrics_output().decode('utf-8')
        assert 'query_execution_total{database_type="mysql",query_type="SELECT",status="error"}' in output
    
    def test_active_queries_tracking(self):
        """测试活跃查询跟踪。"""
        collector = QueryPerformanceCollector()
        
        # 初始状态应该没有活跃查询
        assert collector.get_active_queries_count() == 0
        
        # TODO: 需要实现更复杂的并发查询测试
        # 这里只验证基本的计数功能
        queries_info = collector.get_active_queries_info()
        assert isinstance(queries_info, list)
        assert len(queries_info) == 0


class TestAPIMetricsCollector:
    """测试API指标收集器。"""
    
    def test_api_request_recording(self):
        """测试API请求记录。"""
        collector = APIMetricsCollector()
        
        # 记录成功请求
        collector.record_api_request(
            endpoint="query",
            method="POST", 
            status_code=200,
            processing_time=0.25
        )
        
        # 记录失败请求
        collector.record_api_request(
            endpoint="query",
            method="POST",
            status_code=400,
            processing_time=0.05,
            error_type="validation_error"
        )
        
        # 获取统计信息
        stats = collector.get_api_statistics()
        assert stats["total_requests"] == 2
        assert stats["successful_requests"] == 1
        assert stats["failed_requests"] == 1
        assert stats["validation_errors"] == 1
        assert stats["authentication_errors"] == 0
    
    def test_query_operation_recording(self):
        """测试查询操作记录。"""
        collector = APIMetricsCollector()
        
        # 记录查询操作
        collector.record_query_operation(
            operation_type="dryrun",
            database_dialect="mysql",
            success=True,
            processing_time=0.1
        )
        
        collector.record_query_operation(
            operation_type="validate",
            database_dialect="clickhouse",
            success=False,
            processing_time=0.05,
            error_type="syntax_error"
        )
        
        # 功能已实现但当前为空实现，验证不会抛出异常
        # 未来版本可以添加更多断言


class TestMonitoringDecorators:
    """测试监控装饰器。"""
    
    @pytest.mark.asyncio
    async def test_connection_pool_monitor(self):
        """测试连接池监控器。"""
        monitor = ConnectionPoolMonitor("test_pool", "mysql")
        
        # 更新连接池状态
        monitor.update_pool_status(
            active_connections=3,
            idle_connections=2,
            max_connections=5
        )
        
        # 使用上下文管理器跟踪连接获取
        async with monitor.track_connection_acquisition():
            await asyncio.sleep(0.05)  # 模拟连接获取时间
        
        # 验证指标被记录
        collector = get_connection_pool_collector()
        stats = collector.get_pool_statistics()
        assert "mysql:test_pool" in stats
    
    @pytest.mark.asyncio
    async def test_monitor_query_execution_decorator(self):
        """测试查询执行监控装饰器。"""
        
        @monitor_query_execution("mysql", "SELECT")
        async def mock_query_function():
            await asyncio.sleep(0.1)
            return {"rows": [{"id": 1}, {"id": 2}]}
        
        # 执行被装饰的函数
        result = await mock_query_function()
        assert result["rows"] is not None
        
        # 验证监控指标被记录
        registry = get_metrics_registry()
        output = registry.generate_metrics_output().decode('utf-8')
        assert 'query_execution_total' in output
    
    def test_monitor_connection_pool_operation_decorator(self):
        """测试连接池操作监控装饰器。"""
        
        @monitor_connection_pool_operation("test_pool", "mysql")
        def mock_get_connection():
            time.sleep(0.05)  # 模拟连接获取时间
            return "mock_connection"
        
        # 执行被装饰的函数
        result = mock_get_connection()
        assert result == "mock_connection"
        
        # 验证监控指标被记录
        registry = get_metrics_registry()
        output = registry.generate_metrics_output().decode('utf-8')
        assert 'db_pool_wait_time_seconds' in output


class TestGlobalCollectors:
    """测试全局收集器单例。"""
    
    def test_global_collectors_singleton(self):
        """测试全局收集器单例模式。"""
        # 连接池收集器
        collector1 = get_connection_pool_collector()
        collector2 = get_connection_pool_collector()
        assert collector1 is collector2
        
        # 查询性能收集器  
        collector3 = get_query_performance_collector()
        collector4 = get_query_performance_collector()
        assert collector3 is collector4
        
        # API指标收集器
        collector5 = get_api_metrics_collector()
        collector6 = get_api_metrics_collector()
        assert collector5 is collector6
    
    def test_collectors_have_same_registry(self):
        """测试收集器使用相同的指标注册中心。"""
        conn_collector = get_connection_pool_collector()
        query_collector = get_query_performance_collector()
        api_collector = get_api_metrics_collector()
        
        # 所有收集器应该使用相同的全局注册中心
        global_registry = get_metrics_registry()
        
        assert conn_collector.metrics_registry is global_registry
        assert query_collector.metrics_registry is global_registry
        assert api_collector.metrics_registry is global_registry


class TestIntegrationScenarios:
    """集成测试场景。"""
    
    @pytest.mark.asyncio
    async def test_complete_monitoring_workflow(self):
        """测试完整的监控工作流程。"""
        # 获取所有收集器
        conn_collector = get_connection_pool_collector()
        query_collector = get_query_performance_collector()
        api_collector = get_api_metrics_collector()
        registry = get_metrics_registry()
        
        # 1. 模拟连接池操作
        conn_collector.update_pool_status(
            pool_name="integration_pool",
            database_type="mysql",
            active_connections=8,
            idle_connections=2,
            max_connections=10
        )
        
        conn_collector.record_connection_acquisition(
            pool_name="integration_pool",
            database_type="mysql",
            wait_time=0.02,
            success=True
        )
        
        # 2. 模拟查询执行
        with query_collector.track_query_execution(
            database_type="mysql",
            query_type="SELECT"
        ) as context:
            await asyncio.sleep(0.05)
            context.result_rows = 25
        
        # 3. 模拟API请求
        api_collector.record_api_request(
            endpoint="query",
            method="POST",
            status_code=200,
            processing_time=0.1
        )
        
        # 4. 模拟HTTP请求
        registry.record_http_request(
            method="POST",
            endpoint="api_query", 
            status_code=200,
            duration=0.1
        )
        
        # 5. 验证所有指标都被正确记录
        output = registry.generate_metrics_output().decode('utf-8')
        
        # 检查连接池指标
        assert 'db_pool_active_connections{database_type="mysql",pool_name="integration_pool"} 8.0' in output
        assert 'db_pool_idle_connections{database_type="mysql",pool_name="integration_pool"} 2.0' in output
        assert 'db_pool_wait_time_seconds' in output
        
        # 检查查询执行指标
        assert 'query_execution_total{database_type="mysql",query_type="SELECT",status="success"}' in output
        assert 'query_execution_duration_seconds' in output
        assert 'query_result_rows' in output
        
        # 检查HTTP请求指标
        assert 'http_requests_total{endpoint="api_query",method="POST",status_code="200"}' in output
        assert 'http_request_duration_seconds' in output
        
        # 6. 检查API统计
        api_stats = api_collector.get_api_statistics()
        assert api_stats["total_requests"] >= 1
        assert api_stats["successful_requests"] >= 1
        
        # 7. 检查连接池统计
        pool_stats = conn_collector.get_pool_statistics()
        assert "mysql:integration_pool" in pool_stats
    
    def test_high_volume_metrics_performance(self):
        """测试高并发指标记录性能。"""
        registry = get_metrics_registry()
        start_time = time.time()
        
        # 模拟高并发指标记录
        for i in range(1000):
            registry.record_http_request(
                method="GET",
                endpoint="api_query",
                status_code=200,
                duration=0.01
            )
            
            if i % 10 == 0:  # 每10次记录一次错误
                registry.record_error("test_error", "test_component")
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # 性能验证：1000次记录应该在合理时间内完成
        assert total_time < 1.0  # 应该在1秒内完成
        
        # 验证指标正确性
        output = registry.generate_metrics_output().decode('utf-8')
        assert 'http_requests_total{endpoint="api_query",method="GET",status_code="200"} 1000.0' in output
        assert 'errors_total{component="test_component",error_type="test_error"} 100.0' in output


# 运行测试时的设置和清理
@pytest.fixture(autouse=True)
def reset_global_state():
    """在每个测试前后重置全局状态。"""
    # 测试前：重置全局收集器
    import src.query_api.monitoring.collector as collector_module
    import src.query_api.monitoring.metrics as metrics_module
    
    # 清理全局收集器
    collector_module._global_collectors.clear()
    metrics_module._global_metrics_registry = None
    
    yield
    
    # 测试后：再次清理
    collector_module._global_collectors.clear()
    metrics_module._global_metrics_registry = None