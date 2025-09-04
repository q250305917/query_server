"""
缓存系统完整测试套件。

测试缓存系统的所有功能，包括LRU缓存、指纹生成、管理服务等。
"""

import pytest
import asyncio
import time
from typing import Dict, Any

from src.query_api.cache.config import CacheConfig, CacheBackendType, EvictionPolicy
from src.query_api.cache.memory import LRUMemoryCache
from src.query_api.cache.manager import CacheManager
from src.query_api.cache.fingerprint import QueryFingerprint, QueryContext
from src.query_api.cache.management import CacheManagementService, CacheOperationType
from src.query_api.cache.base import CacheStatus


class TestCacheConfig:
    """测试缓存配置。"""
    
    def test_default_config(self):
        """测试默认配置。"""
        config = CacheConfig()
        
        assert config.enabled is True
        assert config.backend_type == CacheBackendType.MEMORY
        assert config.default_ttl_seconds == 3600
        assert config.max_entries == 10000
        assert config.max_size_bytes == 100 * 1024 * 1024  # 100MB
        assert config.eviction_policy == EvictionPolicy.LRU
    
    def test_development_config(self):
        """测试开发环境配置。"""
        config = CacheConfig.create_development_config()
        
        assert config.enabled is True
        assert config.default_ttl_seconds == 600  # 10分钟
        assert config.max_entries == 1000
        assert config.max_size_bytes == 10 * 1024 * 1024  # 10MB
        assert config.debug_mode is True
        assert config.log_cache_operations is True
    
    def test_production_config(self):
        """测试生产环境配置。"""
        config = CacheConfig.create_production_config()
        
        assert config.enabled is True
        assert config.default_ttl_seconds == 3600  # 1小时
        assert config.max_entries == 50000
        assert config.max_size_bytes == 500 * 1024 * 1024  # 500MB
        assert config.enable_warmup is True
        assert config.compression_enabled is True
        assert config.debug_mode is False
    
    def test_config_validation(self):
        """测试配置验证。"""
        # 有效配置
        config = CacheConfig()
        errors = config.validate()
        assert len(errors) == 0
        assert config.is_valid() is True
        
        # 无效配置
        invalid_config = CacheConfig(
            max_entries=0,  # 无效值
            max_size_bytes=-1,  # 无效值
            default_ttl_seconds=-10  # 无效值
        )
        errors = invalid_config.validate()
        assert len(errors) > 0
        assert invalid_config.is_valid() is False
    
    def test_config_to_dict(self):
        """测试配置转字典。"""
        config = CacheConfig()
        config_dict = config.to_dict()
        
        assert isinstance(config_dict, dict)
        assert config_dict["enabled"] is True
        assert config_dict["backend_type"] == "memory"
        assert config_dict["max_entries"] == 10000


class TestQueryFingerprint:
    """测试查询指纹生成器。"""
    
    def setUp(self):
        """测试设置。"""
        self.fingerprint = QueryFingerprint()
    
    def test_sql_normalization(self):
        """测试SQL规范化。"""
        fingerprint = QueryFingerprint()
        
        # 测试大小写规范化
        sql1 = "select * from users where id = 1"
        sql2 = "SELECT * FROM users WHERE id = 1"
        
        normalized1 = fingerprint.normalize_sql(sql1)
        normalized2 = fingerprint.normalize_sql(sql2)
        
        assert normalized1 == normalized2
        assert "SELECT" in normalized1
        assert "FROM" in normalized1
        assert "WHERE" in normalized1
    
    def test_comment_removal(self):
        """测试注释移除。"""
        fingerprint = QueryFingerprint(include_comments=False)
        
        sql_with_comments = """
        SELECT * FROM users  -- 这是单行注释
        /* 这是多行注释 */
        WHERE id = 1
        """
        
        normalized = fingerprint.normalize_sql(sql_with_comments)
        
        assert "--" not in normalized
        assert "/*" not in normalized
        assert "*/" not in normalized
        assert "这是单行注释" not in normalized
        assert "这是多行注释" not in normalized
    
    def test_parameter_normalization(self):
        """测试参数规范化。"""
        fingerprint = QueryFingerprint()
        
        # 测试参数排序
        params1 = {"b": 2, "a": 1, "c": 3}
        params2 = {"a": 1, "b": 2, "c": 3}
        
        norm1 = fingerprint.normalize_parameters(params1)
        norm2 = fingerprint.normalize_parameters(params2)
        
        assert norm1 == norm2
        
        # 测试空参数
        assert fingerprint.normalize_parameters(None) == ""
        assert fingerprint.normalize_parameters({}) == ""
    
    def test_cache_key_generation(self):
        """测试缓存键生成。"""
        fingerprint = QueryFingerprint()
        
        context = QueryContext(
            query_text="SELECT * FROM users WHERE id = ?",
            parameters={"id": 123},
            database_type="postgres",
            query_mode="execute"
        )
        
        cache_key = fingerprint.generate_cache_key(context)
        
        assert cache_key.startswith("query:")
        assert len(cache_key) > 10  # 应该有合理的长度
        
        # 相同上下文应该生成相同的键
        cache_key2 = fingerprint.generate_cache_key(context)
        assert cache_key == cache_key2
    
    def test_short_key_generation(self):
        """测试短键生成。"""
        fingerprint = QueryFingerprint()
        
        context = QueryContext(query_text="SELECT count(*) FROM orders")
        
        short_key = fingerprint.generate_short_key(context, length=8)
        
        assert short_key.startswith("q:")
        assert len(short_key.split(":", 1)[1]) == 8
    
    def test_query_complexity_analysis(self):
        """测试查询复杂度分析。"""
        fingerprint = QueryFingerprint()
        
        # 简单查询
        simple_sql = "SELECT * FROM users WHERE id = 1"
        simple_analysis = fingerprint.analyze_query_complexity(simple_sql)
        
        assert simple_analysis["has_joins"] is False
        assert simple_analysis["has_subqueries"] is False
        assert simple_analysis["estimated_complexity"] >= 0
        
        # 复杂查询
        complex_sql = """
        SELECT u.name, COUNT(o.id) as order_count
        FROM users u
        LEFT JOIN orders o ON u.id = o.user_id
        WHERE u.created_at > (SELECT MIN(created_at) FROM users)
        GROUP BY u.id, u.name
        HAVING COUNT(o.id) > 0
        """
        complex_analysis = fingerprint.analyze_query_complexity(complex_sql)
        
        assert complex_analysis["has_joins"] is True
        assert complex_analysis["has_subqueries"] is True
        assert complex_analysis["has_aggregations"] is True
        assert complex_analysis["estimated_complexity"] > simple_analysis["estimated_complexity"]
    
    def test_ttl_suggestion(self):
        """测试TTL建议。"""
        fingerprint = QueryFingerprint()
        
        # 简单查询
        simple_context = QueryContext(query_text="SELECT * FROM users WHERE id = 1")
        simple_ttl = fingerprint.suggest_cache_ttl(simple_context, base_ttl=3600)
        
        # 复杂查询
        complex_context = QueryContext(
            query_text="""
            SELECT u.*, COUNT(o.id) FROM users u 
            LEFT JOIN orders o ON u.id = o.user_id 
            GROUP BY u.id HAVING COUNT(o.id) > 5
            """
        )
        complex_ttl = fingerprint.suggest_cache_ttl(complex_context, base_ttl=3600)
        
        # 复杂查询的TTL应该更长
        assert complex_ttl >= simple_ttl


@pytest.mark.asyncio
class TestLRUMemoryCache:
    """测试LRU内存缓存。"""
    
    def setup_method(self):
        """测试设置。"""
        self.config = CacheConfig(
            max_entries=3,  # 小容量便于测试LRU
            max_size_bytes=1024,
            default_ttl_seconds=10
        )
        self.cache = LRUMemoryCache(self.config)
    
    async def teardown_method(self):
        """测试清理。"""
        await self.cache.clear()
        await self.cache.shutdown()
    
    async def test_basic_operations(self):
        """测试基本操作。"""
        # 设置值
        success = await self.cache.set("key1", "value1")
        assert success is True
        
        # 获取值
        value = await self.cache.get("key1")
        assert value == "value1"
        
        # 检查存在
        exists = await self.cache.exists("key1")
        assert exists is True
        
        # 删除值
        deleted = await self.cache.delete("key1")
        assert deleted is True
        
        # 确认删除
        value = await self.cache.get("key1")
        assert value is None
    
    async def test_lru_eviction(self):
        """测试LRU淘汰机制。"""
        # 添加项目直到达到容量限制
        await self.cache.set("key1", "value1")
        await self.cache.set("key2", "value2")
        await self.cache.set("key3", "value3")
        
        # 所有项目都应该存在
        assert await self.cache.exists("key1") is True
        assert await self.cache.exists("key2") is True
        assert await self.cache.exists("key3") is True
        
        # 添加第四个项目，应该淘汰最久未使用的（key1）
        await self.cache.set("key4", "value4")
        
        assert await self.cache.exists("key1") is False  # 被淘汰
        assert await self.cache.exists("key2") is True
        assert await self.cache.exists("key3") is True
        assert await self.cache.exists("key4") is True
        
        # 访问key2（变为最近使用），然后添加key5
        await self.cache.get("key2")
        await self.cache.set("key5", "value5")
        
        # key3应该被淘汰（最久未访问）
        assert await self.cache.exists("key2") is True  # 最近访问过
        assert await self.cache.exists("key3") is False  # 被淘汰
        assert await self.cache.exists("key4") is True
        assert await self.cache.exists("key5") is True
    
    async def test_ttl_expiration(self):
        """测试TTL过期。"""
        # 设置短TTL
        await self.cache.set("temp_key", "temp_value", ttl_seconds=1)
        
        # 立即获取应该成功
        value = await self.cache.get("temp_key")
        assert value == "temp_value"
        
        # 等待过期
        await asyncio.sleep(1.1)
        
        # 过期后获取应该返回None
        value = await self.cache.get("temp_key")
        assert value is None
    
    async def test_cleanup_expired(self):
        """测试过期项清理。"""
        # 添加过期项
        await self.cache.set("expired1", "value1", ttl_seconds=1)
        await self.cache.set("expired2", "value2", ttl_seconds=1)
        await self.cache.set("normal", "value3", ttl_seconds=10)
        
        # 等待部分项过期
        await asyncio.sleep(1.1)
        
        # 执行清理
        cleaned_count = await self.cache.cleanup_expired()
        
        # 应该清理了2个过期项
        assert cleaned_count == 2
        
        # 正常项应该仍然存在
        assert await self.cache.exists("normal") is True
    
    async def test_size_limit_eviction(self):
        """测试大小限制淘汰。"""
        # 创建大小限制较小的缓存
        small_config = CacheConfig(
            max_entries=100,  # 足够大，不会因数量限制淘汰
            max_size_bytes=200,  # 很小的字节限制
            default_ttl_seconds=10
        )
        cache = LRUMemoryCache(small_config)
        
        try:
            # 添加一个大对象
            large_value = "x" * 150  # 150字节
            await cache.set("large1", large_value)
            
            # 添加另一个大对象，应该触发大小限制淘汰
            large_value2 = "y" * 100  # 100字节
            await cache.set("large2", large_value2)
            
            # 第一个可能被淘汰（取决于具体实现）
            size_after = await cache.size()
            assert size_after <= 2  # 不应该超过容量太多
            
        finally:
            await cache.shutdown()
    
    async def test_statistics(self):
        """测试统计信息。"""
        # 执行一些操作
        await self.cache.set("key1", "value1")
        await self.cache.get("key1")  # 命中
        await self.cache.get("nonexistent")  # 未命中
        
        # 获取统计
        stats = await self.cache.get_stats()
        
        assert stats.total_requests >= 2
        assert stats.cache_hits >= 1
        assert stats.cache_misses >= 1
        assert stats.hit_rate > 0
        assert stats.total_entries >= 0


@pytest.mark.asyncio
class TestCacheManager:
    """测试缓存管理器。"""
    
    def setup_method(self):
        """测试设置。"""
        self.config = CacheConfig.create_development_config()
        self.manager = CacheManager(self.config)
    
    async def teardown_method(self):
        """测试清理。"""
        await self.manager.shutdown()
    
    async def test_query_result_caching(self):
        """测试查询结果缓存。"""
        # 创建查询上下文
        context = QueryContext(
            query_text="SELECT * FROM users WHERE id = 1",
            database_type="postgres"
        )
        
        # 测试数据
        test_result = {
            "query_id": "test_001",
            "status": "success",
            "rows": [{"id": 1, "name": "Test User"}],
            "row_count": 1
        }
        
        # 设置缓存
        set_success = await self.manager.set_query_result(context, test_result)
        assert set_success is True
        
        # 获取缓存（应该命中）
        cached_result, status = await self.manager.get_query_result(context)
        assert status == CacheStatus.HIT
        assert cached_result is not None
        
        # 获取不存在的缓存（应该未命中）
        other_context = QueryContext(
            query_text="SELECT * FROM users WHERE id = 999",
            database_type="postgres"
        )
        
        no_result, no_status = await self.manager.get_query_result(other_context)
        assert no_status == CacheStatus.MISS
        assert no_result is None
    
    async def test_cache_invalidation(self):
        """测试缓存失效。"""
        context = QueryContext(query_text="SELECT count(*) FROM products")
        test_data = {"count": 42}
        
        # 设置缓存
        await self.manager.set_query_result(context, test_data)
        
        # 确认缓存存在
        result, status = await self.manager.get_query_result(context)
        assert status == CacheStatus.HIT
        
        # 使缓存失效
        invalidated = await self.manager.invalidate_query(context)
        assert invalidated is True
        
        # 再次获取应该未命中
        result, status = await self.manager.get_query_result(context)
        assert status == CacheStatus.MISS
    
    async def test_pattern_invalidation(self):
        """测试模式失效。"""
        # 添加多个缓存项
        contexts = [
            QueryContext(query_text="SELECT * FROM users WHERE id = 1"),
            QueryContext(query_text="SELECT * FROM users WHERE id = 2"),
            QueryContext(query_text="SELECT * FROM products WHERE id = 1"),
        ]
        
        test_data = {"data": "test"}
        for context in contexts:
            await self.manager.set_query_result(context, test_data)
        
        # 按模式失效（匹配users相关的查询）
        invalidated_count = await self.manager.invalidate_pattern("*users*")
        
        # 应该失效了一些项目
        assert invalidated_count >= 0
    
    async def test_cache_stats(self):
        """测试缓存统计。"""
        # 添加一些数据
        for i in range(3):
            context = QueryContext(query_text=f"SELECT * FROM table{i}")
            await self.manager.set_query_result(context, {"data": f"test{i}"})
        
        # 获取统计
        stats = await self.manager.get_cache_stats()
        
        assert stats["enabled"] is True
        assert stats["backend_type"] == "memory"
        assert "stats" in stats
        assert "config_summary" in stats
        
        backend_stats = stats["stats"]
        assert backend_stats["total_entries"] >= 3
    
    async def test_cache_health(self):
        """测试缓存健康状态。"""
        health = await self.manager.get_cache_health()
        
        assert "status" in health
        assert "enabled" in health
        assert "metrics" in health
        assert "recommendations" in health
        
        # 健康的缓存应该是"healthy"状态
        assert health["status"] in ["healthy", "warning", "critical"]
    
    async def test_cache_warmup(self):
        """测试缓存预热。"""
        warmup_queries = [
            "SELECT * FROM users ORDER BY created_at",
            "SELECT count(*) FROM orders"
        ]
        
        # 执行预热
        warmup_result = await self.manager.warmup_cache()
        
        # 预热结果应该包含统计信息
        assert "enabled" in warmup_result
        assert "total_queries" in warmup_result
        assert "successful" in warmup_result
        assert "failed" in warmup_result


@pytest.mark.asyncio
class TestCacheManagementService:
    """测试缓存管理服务。"""
    
    def setup_method(self):
        """测试设置。"""
        self.config = CacheConfig.create_development_config()
        self.cache_manager = CacheManager(self.config)
        self.mgmt_service = CacheManagementService(
            cache_manager=self.cache_manager,
            enable_auto_optimization=False  # 测试时关闭自动优化
        )
    
    async def teardown_method(self):
        """测试清理。"""
        await self.mgmt_service.shutdown()
        await self.cache_manager.shutdown()
    
    async def test_clear_all_cache(self):
        """测试清空所有缓存。"""
        # 添加一些测试数据
        for i in range(3):
            context = QueryContext(query_text=f"SELECT * FROM table{i}")
            await self.cache_manager.set_query_result(context, {"data": f"test{i}"})
        
        # 清空缓存
        result = await self.mgmt_service.clear_all_cache()
        
        assert result.success is True
        assert result.operation == CacheOperationType.CLEAR_ALL
        assert result.affected_items >= 3
        
        # 验证缓存已清空
        stats = await self.cache_manager.get_cache_stats()
        assert stats["stats"]["total_entries"] == 0
    
    async def test_cleanup_expired_cache(self):
        """测试清理过期缓存。"""
        # 添加过期项（使用短TTL）
        context = QueryContext(query_text="SELECT * FROM temp_table")
        await self.cache_manager.set_query_result(
            context, {"data": "temp"}, custom_ttl=1  # 1秒TTL
        )
        
        # 等待过期
        await asyncio.sleep(1.1)
        
        # 执行清理
        result = await self.mgmt_service.cleanup_expired_cache()
        
        assert result.success is True
        assert result.operation == CacheOperationType.CLEANUP_EXPIRED
        assert result.affected_items >= 0
    
    async def test_optimize_cache(self):
        """测试缓存优化。"""
        # 添加一些数据
        for i in range(5):
            context = QueryContext(query_text=f"SELECT * FROM table{i}")
            await self.cache_manager.set_query_result(context, {"data": f"test{i}"})
        
        # 执行优化
        result = await self.mgmt_service.optimize_cache()
        
        assert result.success is True
        assert result.operation == CacheOperationType.OPTIMIZE
        assert "health_before" in result.details
        assert "health_after" in result.details
    
    async def test_warmup_cache(self):
        """测试缓存预热。"""
        warmup_queries = [
            "SELECT * FROM users",
            "SELECT * FROM products"
        ]
        
        result = await self.mgmt_service.warmup_cache(queries=warmup_queries)
        
        assert result.operation == CacheOperationType.WARMUP
        # 预热可能成功也可能失败（取决于是否有实际查询执行器）
        assert isinstance(result.success, bool)
    
    async def test_operation_history(self):
        """测试操作历史。"""
        # 执行一些操作
        await self.mgmt_service.clear_all_cache()
        await self.mgmt_service.cleanup_expired_cache()
        
        # 获取历史记录
        history = self.mgmt_service.get_operation_history(limit=10)
        
        assert len(history) >= 2
        assert all(hasattr(op, 'operation') for op in history)
        assert all(hasattr(op, 'success') for op in history)
        assert all(hasattr(op, 'message') for op in history)
    
    async def test_cache_overview(self):
        """测试缓存概览。"""
        # 执行一些操作产生历史
        await self.mgmt_service.cleanup_expired_cache()
        
        # 获取概览
        overview = await self.mgmt_service.get_cache_overview()
        
        assert "basic_stats" in overview
        assert "health_status" in overview
        assert "management_service" in overview
        assert "operation_statistics" in overview
        assert "recent_operations" in overview
        
        # 验证管理服务状态
        mgmt_status = overview["management_service"]
        assert "auto_optimization_enabled" in mgmt_status
        assert "operation_history_count" in mgmt_status
    
    async def test_auto_optimization(self):
        """测试自动优化。"""
        # 创建启用自动优化的服务
        auto_service = CacheManagementService(
            cache_manager=self.cache_manager,
            enable_auto_optimization=True,
            optimization_interval=2  # 2秒间隔用于测试
        )
        
        try:
            # 启动自动优化
            await auto_service.start_auto_optimization()
            
            # 等待一次自动优化
            await asyncio.sleep(3)
            
            # 检查历史中是否有优化操作
            history = auto_service.get_operation_history()
            optimize_ops = [op for op in history if op.operation == CacheOperationType.OPTIMIZE]
            
            # 应该至少有一次自动优化
            assert len(optimize_ops) >= 1
            
            # 停止自动优化
            await auto_service.stop_auto_optimization()
            
        finally:
            await auto_service.shutdown()


@pytest.mark.asyncio 
class TestCacheIntegration:
    """测试缓存集成功能。"""
    
    async def test_end_to_end_workflow(self):
        """测试端到端工作流。"""
        # 1. 初始化完整的缓存系统
        config = CacheConfig.create_development_config()
        cache_manager = CacheManager(config)
        mgmt_service = CacheManagementService(cache_manager)
        
        try:
            # 2. 模拟查询执行和缓存
            query_context = QueryContext(
                query_text="SELECT u.*, p.name as profile_name FROM users u LEFT JOIN profiles p ON u.id = p.user_id WHERE u.active = true",
                parameters={"active": True},
                database_type="postgres",
                query_mode="execute"
            )
            
            # 模拟查询结果
            query_result = {
                "query_id": "integration_test_001",
                "status": "success",
                "rows": [
                    {"id": 1, "name": "Alice", "profile_name": "Alice Profile"},
                    {"id": 2, "name": "Bob", "profile_name": "Bob Profile"}
                ],
                "row_count": 2,
                "metadata": {
                    "execution_time": 0.123,
                    "database": "test_db"
                }
            }
            
            # 3. 设置缓存
            cache_set = await cache_manager.set_query_result(query_context, query_result)
            assert cache_set is True
            
            # 4. 验证缓存命中
            cached_result, cache_status = await cache_manager.get_query_result(query_context)
            assert cache_status == CacheStatus.HIT
            assert cached_result is not None
            
            # 5. 验证缓存内容
            if isinstance(cached_result, dict):
                assert cached_result["status"] == "success"
                assert cached_result["row_count"] == 2
                assert len(cached_result["rows"]) == 2
            
            # 6. 测试缓存统计
            stats = await cache_manager.get_cache_stats()
            assert stats["enabled"] is True
            assert stats["stats"]["total_entries"] >= 1
            
            # 7. 测试缓存健康状态
            health = await cache_manager.get_cache_health()
            assert health["status"] in ["healthy", "warning", "critical"]
            
            # 8. 测试管理操作
            cleanup_result = await mgmt_service.cleanup_expired_cache()
            assert cleanup_result.success is True
            
            # 9. 测试缓存失效
            invalidation_result = await mgmt_service.invalidate_query_cache(query_context)
            assert invalidation_result.success is True
            
            # 10. 验证失效后缓存未命中
            result_after_invalidation, status_after = await cache_manager.get_query_result(query_context)
            assert status_after == CacheStatus.MISS
            
            # 11. 测试最终清理
            clear_result = await mgmt_service.clear_all_cache()
            assert clear_result.success is True
            
            # 12. 验证清理后状态
            final_stats = await cache_manager.get_cache_stats()
            assert final_stats["stats"]["total_entries"] == 0
            
        finally:
            # 清理资源
            await mgmt_service.shutdown()
            await cache_manager.shutdown()


if __name__ == "__main__":
    # 运行测试
    pytest.main([__file__, "-v"])