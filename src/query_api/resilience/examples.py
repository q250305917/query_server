"""
弹性系统使用示例

展示如何使用错误处理、熔断器、降级策略等弹性功能。
Epic 2 Story 2.5 实现。
"""

import asyncio
import logging
import random
from typing import Any, Dict, List

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from query_api.resilience import (
    get_resilience_manager, 
    ResilienceConfig,
    CircuitBreakerConfig,
    RetryConfig,
    AlertRule,
    AlertType,
    AlertLevel
)
from query_api.resilience.manager import resilient

logger = logging.getLogger(__name__)


class DataService:
    """数据服务示例"""
    
    def __init__(self, service_name: str = "data_service"):
        self.service_name = service_name
        
        # 创建弹性配置
        config = ResilienceConfig(
            service_name=service_name,
            enable_circuit_breaker=True,
            enable_degradation=True,
            enable_recovery=True,
            enable_monitoring=True,
            circuit_breaker_config=CircuitBreakerConfig(
                failure_threshold=3,
                failure_rate_threshold=0.5,
                recovery_timeout=30.0
            ),
            retry_config=RetryConfig(
                max_attempts=3,
                base_delay=1.0,
                max_delay=10.0,
                backoff_multiplier=2.0
            )
        )
        
        # 获取弹性管理器
        self.resilience = get_resilience_manager(service_name, config)
        
        # 模拟数据库故障概率
        self._failure_rate = 0.0
    
    def set_failure_rate(self, rate: float) -> None:
        """设置故障率（用于模拟）"""
        self._failure_rate = max(0.0, min(1.0, rate))
        logger.info(f"设置故障率为: {self._failure_rate}")
    
    async def _simulate_database_call(self, query: str) -> Dict[str, Any]:
        """模拟数据库调用"""
        # 模拟网络延迟
        await asyncio.sleep(random.uniform(0.1, 0.5))
        
        # 模拟故障
        if random.random() < self._failure_rate:
            if random.random() < 0.5:
                raise ConnectionError("数据库连接失败")
            else:
                raise TimeoutError("数据库查询超时", timeout_seconds=5.0)
        
        # 模拟成功响应
        return {
            'query': query,
            'results': [f'result_{i}' for i in range(random.randint(1, 10))],
            'count': random.randint(1, 100),
            'execution_time_ms': random.randint(10, 200)
        }
    
    async def query_data_with_resilience(self, query: str) -> Dict[str, Any]:
        """使用弹性管理器查询数据"""
        fallback_data = {
            'query': query,
            'results': ['cached_result'],
            'count': 0,
            'execution_time_ms': 0,
            'from_cache': True
        }
        
        return await self.resilience.execute_with_resilience(
            self._simulate_database_call,
            "query_data",
            query,
            fallback_data=fallback_data
        )
    
    @resilient(service_name="data_service", fallback_data={'error': 'Service unavailable'})
    async def query_data_with_decorator(self, query: str) -> Dict[str, Any]:
        """使用装饰器的弹性查询"""
        return await self._simulate_database_call(query)
    
    async def batch_query(self, queries: List[str]) -> List[Dict[str, Any]]:
        """批量查询示例"""
        results = []
        
        for query in queries:
            try:
                async with self.resilience.resilient_call(
                    operation_name="batch_query_item",
                    fallback_data={'query': query, 'error': 'Failed'}
                ):
                    result = await self._simulate_database_call(query)
                    results.append(result)
            
            except Exception as e:
                logger.error(f"批量查询项失败: {query}, 错误: {e}")
                results.append({'query': query, 'error': str(e)})
        
        return results
    
    def get_health_status(self) -> Dict[str, Any]:
        """获取服务健康状态"""
        return self.resilience.get_health_status()
    
    def get_stats(self) -> Dict[str, Any]:
        """获取弹性统计"""
        return self.resilience.get_resilience_stats()


class APIGateway:
    """API网关示例"""
    
    def __init__(self):
        self.services = {
            'user_service': DataService('user_service'),
            'order_service': DataService('order_service'),
            'product_service': DataService('product_service')
        }
        
        # 为不同服务设置不同的故障率
        self.services['user_service'].set_failure_rate(0.1)  # 10%故障率
        self.services['order_service'].set_failure_rate(0.2)  # 20%故障率
        self.services['product_service'].set_failure_rate(0.05)  # 5%故障率
    
    async def get_user_profile(self, user_id: str) -> Dict[str, Any]:
        """获取用户资料"""
        return await self.services['user_service'].query_data_with_resilience(
            f"SELECT * FROM users WHERE id = '{user_id}'"
        )
    
    async def get_user_orders(self, user_id: str) -> Dict[str, Any]:
        """获取用户订单"""
        return await self.services['order_service'].query_data_with_resilience(
            f"SELECT * FROM orders WHERE user_id = '{user_id}'"
        )
    
    async def get_product_info(self, product_id: str) -> Dict[str, Any]:
        """获取产品信息"""
        return await self.services['product_service'].query_data_with_resilience(
            f"SELECT * FROM products WHERE id = '{product_id}'"
        )
    
    async def get_dashboard_data(self, user_id: str) -> Dict[str, Any]:
        """获取仪表板数据（聚合多个服务）"""
        tasks = [
            self.get_user_profile(user_id),
            self.get_user_orders(user_id),
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        dashboard_data = {
            'user_id': user_id,
            'user_profile': results[0] if not isinstance(results[0], Exception) else None,
            'user_orders': results[1] if not isinstance(results[1], Exception) else None,
            'errors': [str(r) for r in results if isinstance(r, Exception)]
        }
        
        return dashboard_data
    
    def get_system_health(self) -> Dict[str, Any]:
        """获取系统健康状态"""
        health_status = {}
        
        for service_name, service in self.services.items():
            health_status[service_name] = service.get_health_status()
        
        return {
            'overall_status': 'healthy',  # 可以基于各服务状态计算
            'services': health_status,
            'timestamp': asyncio.get_event_loop().time()
        }


async def demonstrate_circuit_breaker():
    """演示熔断器功能"""
    logger.info("=== 熔断器演示 ===")
    
    service = DataService('demo_circuit_breaker')
    service.set_failure_rate(0.8)  # 80%故障率，触发熔断
    
    # 连续调用，触发熔断器
    for i in range(10):
        try:
            result = await service.query_data_with_resilience(f"query_{i}")
            logger.info(f"调用 {i}: 成功 - {result.get('count', 0)} 条记录")
        except Exception as e:
            logger.warning(f"调用 {i}: 失败 - {e}")
        
        await asyncio.sleep(0.1)
    
    # 查看熔断器状态
    stats = service.get_stats()
    circuit_stats = stats.get('circuit_breaker', {})
    logger.info(f"熔断器状态: {circuit_stats.get('state')}")
    
    # 降低故障率，等待恢复
    logger.info("降低故障率，等待熔断器恢复...")
    service.set_failure_rate(0.1)
    
    # 等待恢复时间
    await asyncio.sleep(5)
    
    # 再次尝试调用
    for i in range(5):
        try:
            result = await service.query_data_with_resilience(f"recovery_query_{i}")
            logger.info(f"恢复调用 {i}: 成功 - {result.get('count', 0)} 条记录")
        except Exception as e:
            logger.warning(f"恢复调用 {i}: 失败 - {e}")


async def demonstrate_degradation():
    """演示降级策略"""
    logger.info("=== 降级策略演示 ===")
    
    service = DataService('demo_degradation')
    service.set_failure_rate(1.0)  # 100%故障率，测试降级
    
    for i in range(5):
        try:
            result = await service.query_data_with_resilience(f"degradation_query_{i}")
            if result.get('from_cache'):
                logger.info(f"降级调用 {i}: 返回缓存数据")
            else:
                logger.info(f"降级调用 {i}: 正常响应")
        except Exception as e:
            logger.error(f"降级调用 {i}: 完全失败 - {e}")


async def demonstrate_monitoring():
    """演示监控和告警"""
    logger.info("=== 监控告警演示 ===")
    
    service = DataService('demo_monitoring')
    
    # 启动监控
    await service.resilience.start_monitoring()
    
    # 正常调用
    service.set_failure_rate(0.1)
    for i in range(20):
        try:
            await service.query_data_with_resilience(f"monitor_query_{i}")
        except Exception:
            pass
    
    # 高故障率调用，触发告警
    service.set_failure_rate(0.7)
    for i in range(30):
        try:
            await service.query_data_with_resilience(f"high_error_query_{i}")
        except Exception:
            pass
    
    # 检查监控统计
    stats = service.get_stats()
    monitoring_stats = stats.get('monitoring', {})
    logger.info(f"错误率: {monitoring_stats.get('error_rate', 0):.2%}")
    logger.info(f"总错误数: {monitoring_stats.get('total_errors', 0)}")
    
    # 停止监控
    await service.resilience.stop_monitoring()


async def demonstrate_api_gateway():
    """演示API网关场景"""
    logger.info("=== API网关演示 ===")
    
    gateway = APIGateway()
    
    # 模拟多个用户请求
    user_ids = ['user_1', 'user_2', 'user_3', 'user_4', 'user_5']
    
    for user_id in user_ids:
        logger.info(f"处理用户 {user_id} 的请求...")
        
        try:
            dashboard = await gateway.get_dashboard_data(user_id)
            
            if dashboard['user_profile']:
                logger.info(f"  用户资料: 成功")
            else:
                logger.warning(f"  用户资料: 失败或降级")
            
            if dashboard['user_orders']:
                logger.info(f"  用户订单: 成功")
            else:
                logger.warning(f"  用户订单: 失败或降级")
            
            if dashboard['errors']:
                logger.warning(f"  错误: {dashboard['errors']}")
        
        except Exception as e:
            logger.error(f"用户 {user_id} 请求失败: {e}")
    
    # 显示系统健康状态
    health = gateway.get_system_health()
    logger.info(f"系统健康状态: {health['overall_status']}")
    
    for service_name, service_health in health['services'].items():
        mode = service_health.get('mode', 'unknown')
        health_score = service_health.get('health_score', 0)
        logger.info(f"  {service_name}: {mode} (健康分数: {health_score:.2f})")


async def main():
    """主演示函数"""
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    try:
        # 演示各种功能
        await demonstrate_circuit_breaker()
        await asyncio.sleep(1)
        
        await demonstrate_degradation()
        await asyncio.sleep(1)
        
        await demonstrate_monitoring()
        await asyncio.sleep(1)
        
        await demonstrate_api_gateway()
        
    except Exception as e:
        logger.error(f"演示过程中发生错误: {e}")


if __name__ == "__main__":
    asyncio.run(main())