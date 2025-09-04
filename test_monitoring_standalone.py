#!/usr/bin/env python3
"""
独立的监控功能测试脚本。

不依赖主应用，专门测试监控组件。
"""

import asyncio
import time
import sys
import traceback
from typing import List, Dict, Any

# 添加src路径到Python路径
sys.path.insert(0, 'src')

try:
    from query_api.monitoring.metrics import MetricsRegistry, get_metrics_registry
    from query_api.monitoring.collector import (
        ConnectionPoolCollector,
        QueryPerformanceCollector,
        APIMetricsCollector,
        get_connection_pool_collector,
        get_query_performance_collector,
        get_api_metrics_collector
    )
    from query_api.monitoring.decorators import (
        ConnectionPoolMonitor,
        monitor_query_execution
    )
except ImportError as e:
    print(f"导入错误: {e}")
    print("请确保正确设置了Python路径")
    sys.exit(1)


class MonitoringTester:
    """监控功能测试器。"""
    
    def __init__(self):
        self.test_results: List[Dict[str, Any]] = []
        self.failed_tests = 0
        self.passed_tests = 0
    
    async def run_test(self, test_name: str, test_func):
        """运行单个测试。"""
        print(f"\n🧪 运行测试: {test_name}")
        
        try:
            if asyncio.iscoroutinefunction(test_func):
                result = await test_func()
            else:
                result = test_func()
            
            if result is not False:
                print(f"✅ {test_name} - 通过")
                self.passed_tests += 1
                self.test_results.append({
                    "name": test_name,
                    "status": "PASSED",
                    "result": result
                })
            else:
                print(f"❌ {test_name} - 失败")
                self.failed_tests += 1
                self.test_results.append({
                    "name": test_name,
                    "status": "FAILED",
                    "error": "Test returned False"
                })
                
        except Exception as e:
            print(f"❌ {test_name} - 异常: {e}")
            traceback.print_exc()
            self.failed_tests += 1
            self.test_results.append({
                "name": test_name,
                "status": "ERROR",
                "error": str(e)
            })
    
    def test_metrics_registry_basic(self):
        """测试指标注册中心基本功能。"""
        registry = MetricsRegistry()
        
        # 检查基础指标
        expected_metrics = [
            "app_info",
            "http_requests_total", 
            "http_request_duration_seconds",
            "db_pool_active_connections",
            "query_execution_total",
            "errors_total",
            "active_requests"
        ]
        
        metric_names = registry.get_metrics_names()
        for expected in expected_metrics:
            if expected not in metric_names:
                print(f"缺少预期指标: {expected}")
                return False
        
        print(f"✓ 找到 {len(metric_names)} 个基础指标")
        return True
    
    def test_http_request_metrics(self):
        """测试HTTP请求指标。"""
        registry = MetricsRegistry()
        
        # 记录几个HTTP请求
        registry.record_http_request("GET", "api_query", 200, 0.5)
        registry.record_http_request("POST", "api_query", 400, 0.1)
        registry.record_http_request("GET", "api_health", 200, 0.01)
        
        # 生成并检查输出
        output = registry.generate_metrics_output().decode('utf-8')
        
        checks = [
            'http_requests_total{endpoint="api_query",method="GET",status_code="200"} 1.0',
            'http_requests_total{endpoint="api_query",method="POST",status_code="400"} 1.0',
            'http_requests_total{endpoint="api_health",method="GET",status_code="200"} 1.0',
            'http_request_duration_seconds_bucket'
        ]
        
        for check in checks:
            if check not in output:
                print(f"缺少预期输出: {check}")
                return False
        
        print("✓ HTTP请求指标正确记录")
        return True
    
    def test_database_connection_pool_metrics(self):
        """测试数据库连接池指标。"""
        registry = MetricsRegistry()
        
        # 更新连接池指标
        registry.update_connection_pool_metrics(
            pool_name="mysql_pool",
            database_type="mysql",
            active_connections=5,
            idle_connections=3
        )
        
        registry.record_connection_wait_time(
            pool_name="mysql_pool",
            database_type="mysql", 
            wait_time=0.025
        )
        
        # 检查输出
        output = registry.generate_metrics_output().decode('utf-8')
        
        checks = [
            'db_pool_active_connections{database_type="mysql",pool_name="mysql_pool"} 5.0',
            'db_pool_idle_connections{database_type="mysql",pool_name="mysql_pool"} 3.0',
            'db_pool_wait_time_seconds_bucket'
        ]
        
        for check in checks:
            if check not in output:
                print(f"缺少预期输出: {check}")
                return False
        
        print("✓ 连接池指标正确记录")
        return True
    
    def test_query_execution_metrics(self):
        """测试查询执行指标。"""
        registry = MetricsRegistry()
        
        # 记录查询执行
        registry.record_query_execution(
            database_type="mysql",
            query_type="SELECT",
            status="success",
            duration=1.5,
            result_rows=100
        )
        
        registry.record_query_execution(
            database_type="clickhouse",
            query_type="INSERT",
            status="error",
            duration=0.5
        )
        
        # 检查输出
        output = registry.generate_metrics_output().decode('utf-8')
        
        checks = [
            'query_execution_total{database_type="mysql",query_type="SELECT",status="success"} 1.0',
            'query_execution_total{database_type="clickhouse",query_type="INSERT",status="error"} 1.0',
            'query_execution_duration_seconds_bucket',
            'query_result_rows_bucket'
        ]
        
        for check in checks:
            if check not in output:
                print(f"缺少预期输出: {check}")
                return False
        
        print("✓ 查询执行指标正确记录")
        return True
    
    def test_error_metrics(self):
        """测试错误指标。"""
        registry = MetricsRegistry()
        
        # 记录各种错误
        registry.record_error("validation_error", "api_endpoint")
        registry.record_error("connection_timeout", "connection_pool")
        registry.record_error("query_syntax_error", "query_executor")
        
        # 检查输出
        output = registry.generate_metrics_output().decode('utf-8')
        
        checks = [
            'errors_total{component="api_endpoint",error_type="validation_error"} 1.0',
            'errors_total{component="connection_pool",error_type="connection_timeout"} 1.0',
            'errors_total{component="query_executor",error_type="query_syntax_error"} 1.0'
        ]
        
        for check in checks:
            if check not in output:
                print(f"缺少预期输出: {check}")
                return False
        
        print("✓ 错误指标正确记录")
        return True
    
    def test_connection_pool_collector(self):
        """测试连接池收集器。"""
        collector = ConnectionPoolCollector()
        
        # 更新连接池状态
        collector.update_pool_status(
            pool_name="test_pool",
            database_type="mysql",
            active_connections=8,
            idle_connections=2,
            max_connections=10
        )
        
        # 记录连接获取
        collector.record_connection_acquisition(
            pool_name="test_pool",
            database_type="mysql",
            wait_time=0.05,
            success=True
        )
        
        collector.record_connection_acquisition(
            pool_name="test_pool",
            database_type="mysql",
            wait_time=1.0,
            success=False
        )
        
        # 检查统计信息
        stats = collector.get_pool_statistics()
        if "mysql:test_pool" not in stats:
            print("连接池统计信息缺失")
            return False
        
        pool_stats = stats["mysql:test_pool"]
        expected_fields = [
            "active_connections", "idle_connections", 
            "total_connections", "max_connections", "updated_at"
        ]
        
        for field in expected_fields:
            if field not in pool_stats:
                print(f"连接池统计缺少字段: {field}")
                return False
        
        if pool_stats["active_connections"] != 8:
            print(f"活跃连接数不正确: {pool_stats['active_connections']}")
            return False
        
        if pool_stats["total_connections"] != 10:
            print(f"总连接数不正确: {pool_stats['total_connections']}")
            return False
        
        print("✓ 连接池收集器工作正常")
        return True
    
    async def test_query_performance_collector(self):
        """测试查询性能收集器。"""
        collector = QueryPerformanceCollector()
        
        # 测试成功查询跟踪
        with collector.track_query_execution(
            database_type="mysql",
            query_type="SELECT"
        ) as context:
            await asyncio.sleep(0.1)  # 模拟查询执行时间
            context.result_rows = 50
        
        # 测试失败查询跟踪
        try:
            with collector.track_query_execution(
                database_type="mysql",
                query_type="INSERT"
            ) as context:
                await asyncio.sleep(0.05)
                raise ValueError("模拟查询错误")
        except ValueError:
            pass  # 预期的错误
        
        # 验证指标被记录到全局注册中心
        registry = get_metrics_registry()
        output = registry.generate_metrics_output().decode('utf-8')
        
        success_check = 'query_execution_total{database_type="mysql",query_type="SELECT",status="success"}'
        error_check = 'query_execution_total{database_type="mysql",query_type="INSERT",status="error"}'
        
        if success_check not in output:
            print(f"成功查询指标缺失: {success_check}")
            return False
        
        if error_check not in output:
            print(f"失败查询指标缺失: {error_check}")
            return False
        
        # 检查活跃查询计数
        active_count = collector.get_active_queries_count()
        if active_count != 0:
            print(f"活跃查询数应该为0，实际为: {active_count}")
            return False
        
        print("✓ 查询性能收集器工作正常")
        return True
    
    def test_api_metrics_collector(self):
        """测试API指标收集器。"""
        collector = APIMetricsCollector()
        
        # 记录各种API请求
        collector.record_api_request("query", "POST", 200, 0.25)
        collector.record_api_request("health", "GET", 200, 0.01)
        collector.record_api_request("query", "POST", 400, 0.05, "validation_error")
        collector.record_api_request("auth", "POST", 401, 0.02, "auth_error")
        collector.record_api_request("query", "POST", 422, 0.03, "validation_error")
        
        # 检查统计信息
        stats = collector.get_api_statistics()
        
        expected_stats = {
            "total_requests": 5,
            "successful_requests": 2,
            "failed_requests": 3,
            "validation_errors": 1,  # 只有status_code=422才算validation_errors
            "authentication_errors": 1
        }
        
        for key, expected_value in expected_stats.items():
            if stats.get(key) != expected_value:
                print(f"API统计 {key} 不正确: 期望 {expected_value}, 实际 {stats.get(key)}")
                return False
        
        print("✓ API指标收集器工作正常")
        return True
    
    async def test_connection_pool_monitor(self):
        """测试连接池监控器。"""
        monitor = ConnectionPoolMonitor("test_monitor_pool", "mysql")
        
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
        
        if "mysql:test_monitor_pool" not in stats:
            print("监控器连接池统计缺失")
            return False
        
        pool_stats = stats["mysql:test_monitor_pool"]
        if pool_stats["active_connections"] != 3:
            print(f"监控器活跃连接数不正确: {pool_stats['active_connections']}")
            return False
        
        print("✓ 连接池监控器工作正常")
        return True
    
    def test_global_collectors_singleton(self):
        """测试全局收集器单例。"""
        # 多次获取应该返回同一实例
        collector1 = get_connection_pool_collector()
        collector2 = get_connection_pool_collector()
        
        if collector1 is not collector2:
            print("连接池收集器不是单例")
            return False
        
        query_collector1 = get_query_performance_collector()
        query_collector2 = get_query_performance_collector()
        
        if query_collector1 is not query_collector2:
            print("查询性能收集器不是单例")
            return False
        
        api_collector1 = get_api_metrics_collector()
        api_collector2 = get_api_metrics_collector()
        
        if api_collector1 is not api_collector2:
            print("API指标收集器不是单例")
            return False
        
        print("✓ 全局收集器单例工作正常")
        return True
    
    def test_metrics_performance(self):
        """测试指标记录性能。"""
        registry = MetricsRegistry()
        start_time = time.time()
        
        # 高频记录指标
        for i in range(1000):
            registry.record_http_request("GET", "api_test", 200, 0.01)
            
            if i % 100 == 0:
                registry.record_error("test_error", "test_component")
        
        end_time = time.time()
        duration = end_time - start_time
        
        if duration > 1.0:  # 应该在1秒内完成1000次记录
            print(f"指标记录性能过低: {duration:.3f}秒")
            return False
        
        # 验证指标正确性
        output = registry.generate_metrics_output().decode('utf-8')
        
        if 'http_requests_total{endpoint="api_test",method="GET",status_code="200"} 1000.0' not in output:
            print("高频HTTP请求指标记录不正确")
            return False
        
        if 'errors_total{component="test_component",error_type="test_error"} 10.0' not in output:
            print("高频错误指标记录不正确")  
            return False
        
        print(f"✓ 指标记录性能良好: 1000次记录用时 {duration:.3f}秒")
        return True
    
    async def test_concurrent_metrics_collection(self):
        """测试并发指标收集。"""
        registry = get_metrics_registry()
        
        async def simulate_concurrent_requests():
            """模拟并发请求。"""
            for i in range(100):
                registry.record_http_request("POST", "api_concurrent", 200, 0.01)
                await asyncio.sleep(0.001)  # 模拟异步处理
        
        # 启动多个并发任务
        tasks = [simulate_concurrent_requests() for _ in range(5)]
        await asyncio.gather(*tasks)
        
        # 验证指标正确性
        output = registry.generate_metrics_output().decode('utf-8')
        
        if 'http_requests_total{endpoint="api_concurrent",method="POST",status_code="200"} 500.0' not in output:
            print("并发指标记录不正确")
            return False
        
        print("✓ 并发指标收集工作正常")
        return True
    
    async def run_all_tests(self):
        """运行所有测试。"""
        print("🚀 开始运行监控功能测试...")
        
        tests = [
            ("指标注册中心基本功能", self.test_metrics_registry_basic),
            ("HTTP请求指标", self.test_http_request_metrics), 
            ("数据库连接池指标", self.test_database_connection_pool_metrics),
            ("查询执行指标", self.test_query_execution_metrics),
            ("错误指标", self.test_error_metrics),
            ("连接池收集器", self.test_connection_pool_collector),
            ("查询性能收集器", self.test_query_performance_collector),
            ("API指标收集器", self.test_api_metrics_collector),
            ("连接池监控器", self.test_connection_pool_monitor),
            ("全局收集器单例", self.test_global_collectors_singleton),
            ("指标记录性能", self.test_metrics_performance),
            ("并发指标收集", self.test_concurrent_metrics_collection)
        ]
        
        for test_name, test_func in tests:
            await self.run_test(test_name, test_func)
        
        # 生成测试报告
        self.generate_report()
    
    def generate_report(self):
        """生成测试报告。"""
        total_tests = self.passed_tests + self.failed_tests
        success_rate = (self.passed_tests / total_tests * 100) if total_tests > 0 else 0
        
        print(f"\n📊 测试报告")
        print(f"=" * 50)
        print(f"总测试数: {total_tests}")
        print(f"通过: {self.passed_tests}")
        print(f"失败: {self.failed_tests}")
        print(f"成功率: {success_rate:.1f}%")
        
        if self.failed_tests > 0:
            print(f"\n❌ 失败的测试:")
            for result in self.test_results:
                if result["status"] in ["FAILED", "ERROR"]:
                    print(f"  - {result['name']}: {result.get('error', 'Unknown error')}")
        
        print(f"\n{'🎉 所有测试通过!' if self.failed_tests == 0 else '❌ 有测试失败'}")
        
        return self.failed_tests == 0


async def main():
    """主函数。"""
    print("Universal Query API 监控系统测试")
    print("=" * 50)
    
    tester = MonitoringTester()
    await tester.run_all_tests()
    
    return tester.failed_tests == 0


if __name__ == "__main__":
    try:
        success = asyncio.run(main())
        exit_code = 0 if success else 1
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\n⏹️ 测试被用户中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n💥 测试过程中发生未预期错误: {e}")
        traceback.print_exc()
        sys.exit(1)