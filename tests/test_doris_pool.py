#!/usr/bin/env python3
"""
Doris连接池测试套件

测试MySQL/Doris连接池的所有核心功能，包括连接管理、健康检查、错误处理等。
Epic 2 Story 2.3 实现。
"""

import asyncio
import time
import unittest
from unittest.mock import Mock, patch, AsyncMock
from typing import Dict, Any, List

from src.query_api.database.mysql import (
    MySQLConnection, MySQLPool, DorisConnection, DorisPool, MockMySQLClient
)
from src.query_api.database.base import ConnectionStatus
from src.query_api.database.exceptions import (
    ConnectionError, QueryError, PoolExhaustedError, MySQLError, DorisError
)
from src.query_api.database.factory import ConnectionFactory, PoolManager
from src.query_api.config.models import DataSourceType


class TestMockMySQLClient(unittest.TestCase):
    """MockMySQLClient测试"""
    
    def setUp(self):
        """设置测试环境"""
        self.client = MockMySQLClient(
            host='localhost',
            port=3306,
            database='test',
            username='test',
            password='test'
        )
    
    async def test_connect_disconnect(self):
        """测试连接和断开"""
        self.assertFalse(self.client.connected)
        
        # 测试连接
        await self.client.connect()
        self.assertTrue(self.client.connected)
        
        # 测试断开
        await self.client.disconnect()
        self.assertFalse(self.client.connected)
    
    async def test_execute_queries(self):
        """测试查询执行"""
        await self.client.connect()
        
        # 测试SELECT查询
        result = await self.client.execute("SELECT * FROM test")
        self.assertIsInstance(result, list)
        self.assertGreater(len(result), 0)
        
        # 测试COUNT查询
        result = await self.client.execute("SELECT COUNT(*) FROM test")
        self.assertEqual(result[0]['count(*)'], 100)
        
        # 测试健康检查查询
        result = await self.client.execute("SELECT 1")
        self.assertEqual(result[0]['1'], 1)
        
        # 测试INSERT/UPDATE查询
        result = await self.client.execute("INSERT INTO test VALUES (1, 'test')")
        self.assertEqual(result['affected_rows'], 1)
        
        # 验证查询计数
        self.assertEqual(self.client.query_count, 4)
    
    async def test_connection_required(self):
        """测试未连接时执行查询"""
        with self.assertRaises(ConnectionError):
            await self.client.execute("SELECT 1")
    
    def test_ping(self):
        """测试连接健康检查"""
        self.assertFalse(self.client.ping())
        
        # 连接后测试
        asyncio.run(self.client.connect())
        self.assertTrue(self.client.ping())


class TestMySQLConnection(unittest.TestCase):
    """MySQL连接测试"""
    
    def setUp(self):
        """设置测试环境"""
        self.config = {
            'host': 'localhost',
            'port': 3306,
            'database': 'test_db',
            'username': 'test_user',
            'password': 'test_password',
            'extra_params': {
                'charset': 'utf8mb4',
                'autocommit': True,
                'connect_timeout': 10
            }
        }
        self.connection = MySQLConnection('test-conn-1', self.config)
    
    async def test_connection_lifecycle(self):
        """测试连接生命周期"""
        # 初始状态
        self.assertEqual(self.connection.status, ConnectionStatus.CLOSED)
        self.assertFalse(self.connection.is_connected())
        
        # 连接
        await self.connection.connect()
        self.assertEqual(self.connection.status, ConnectionStatus.IDLE)
        self.assertTrue(self.connection.is_connected())
        
        # 断开连接
        await self.connection.disconnect()
        self.assertEqual(self.connection.status, ConnectionStatus.CLOSED)
        self.assertFalse(self.connection.is_connected())
    
    async def test_query_execution(self):
        """测试查询执行"""
        await self.connection.connect()
        
        # 简单查询
        result = await self.connection.execute_query("SELECT 1")
        self.assertIsNotNone(result)
        
        # 带参数查询
        result = await self.connection.execute_query(
            "SELECT * FROM users WHERE id = %(user_id)s",
            parameters={'user_id': 1}
        )
        self.assertIsNotNone(result)
        
        # 验证统计信息
        stats = self.connection.get_stats()
        self.assertEqual(stats['query_count'], 2)
        self.assertGreater(stats['total_execution_time'], 0)
        self.assertGreater(stats['last_used'], 0)
    
    async def test_batch_execution(self):
        """测试批量查询执行"""
        await self.connection.connect()
        
        queries = [
            "SELECT 1",
            "SELECT 2",
            "SELECT COUNT(*) FROM test"
        ]
        
        results = await self.connection.execute_batch(queries)
        self.assertEqual(len(results), 3)
        
        # 验证统计信息
        stats = self.connection.get_stats()
        self.assertEqual(stats['query_count'], 3)
    
    async def test_connection_error_handling(self):
        """测试连接错误处理"""
        # 未连接时执行查询
        with self.assertRaises(ConnectionError):
            await self.connection.execute_query("SELECT 1")
    
    async def test_health_check(self):
        """测试健康检查"""
        # 未连接时
        self.assertFalse(await self.connection.ping())
        
        # 连接后
        await self.connection.connect()
        self.assertTrue(await self.connection.ping())
    
    async def test_connection_configuration(self):
        """测试连接配置"""
        self.assertEqual(self.connection.host, 'localhost')
        self.assertEqual(self.connection.port, 3306)
        self.assertEqual(self.connection.database, 'test_db')
        self.assertEqual(self.connection.username, 'test_user')
        self.assertEqual(self.connection.password, 'test_password')
        self.assertEqual(self.connection.charset, 'utf8mb4')
        self.assertTrue(self.connection.autocommit)
        self.assertEqual(self.connection.connect_timeout, 10)


class TestMySQLPool(unittest.TestCase):
    """MySQL连接池测试"""
    
    def setUp(self):
        """设置测试环境"""
        self.pool_config = {
            'connection': {
                'host': 'localhost',
                'port': 3306,
                'database': 'test_db',
                'username': 'test_user',
                'password': 'test_password',
                'extra_params': {
                    'charset': 'utf8mb4',
                    'autocommit': True,
                    'connect_timeout': 10
                }
            },
            'pool': {
                'min_size': 2,
                'max_size': 5,
                'max_idle_time': 300,
                'connect_timeout': 10.0,
                'query_timeout': 30.0,
                'health_check_enabled': True,
                'health_check_interval': 30,
                'health_check_query': 'SELECT 1'
            }
        }
        self.pool = MySQLPool('test-mysql-pool', self.pool_config)
    
    async def test_pool_initialization(self):
        """测试连接池初始化"""
        await self.pool.initialize()
        
        # 验证最小连接数
        stats = self.pool.get_stats()
        self.assertEqual(stats['total_connections'], 2)
        self.assertEqual(stats['idle_connections'], 2)
        self.assertEqual(stats['busy_connections'], 0)
    
    async def test_connection_acquisition(self):
        """测试连接获取"""
        await self.pool.initialize()
        
        # 获取连接
        async with self.pool.acquire_connection() as conn:
            self.assertIsInstance(conn, MySQLConnection)
            self.assertTrue(conn.is_connected())
            
            # 验证连接状态
            stats = self.pool.get_stats()
            self.assertEqual(stats['busy_connections'], 1)
            self.assertEqual(stats['idle_connections'], 1)
        
        # 连接自动归还
        stats = self.pool.get_stats()
        self.assertEqual(stats['busy_connections'], 0)
        self.assertEqual(stats['idle_connections'], 2)
    
    async def test_pool_expansion(self):
        """测试连接池扩展"""
        await self.pool.initialize()
        
        # 同时获取多个连接，超过最小值
        connections = []
        for i in range(4):
            conn_ctx = self.pool.acquire_connection()
            conn = await conn_ctx.__aenter__()
            connections.append((conn_ctx, conn))
        
        # 验证连接池扩展
        stats = self.pool.get_stats()
        self.assertEqual(stats['total_connections'], 4)
        self.assertEqual(stats['busy_connections'], 4)
        
        # 释放连接
        for conn_ctx, conn in connections:
            await conn_ctx.__aexit__(None, None, None)
    
    async def test_pool_max_size_limit(self):
        """测试连接池最大限制"""
        await self.pool.initialize()
        
        # 获取到最大连接数
        connections = []
        for i in range(5):  # max_size = 5
            conn_ctx = self.pool.acquire_connection()
            conn = await conn_ctx.__aenter__()
            connections.append((conn_ctx, conn))
        
        # 尝试获取超出限制的连接应该超时
        with self.assertRaises(PoolExhaustedError):
            async with asyncio.timeout(2):  # 2秒超时
                async with self.pool.acquire_connection():
                    pass
        
        # 释放所有连接
        for conn_ctx, conn in connections:
            await conn_ctx.__aexit__(None, None, None)
    
    async def test_pool_query_execution(self):
        """测试通过连接池执行查询"""
        await self.pool.initialize()
        
        # 单个查询
        result = await self.pool.execute_query("SELECT 1")
        self.assertIsNotNone(result)
        
        # 批量查询
        queries = ["SELECT 1", "SELECT 2", "SELECT 3"]
        results = await self.pool.execute_batch(queries)
        self.assertEqual(len(results), 3)
    
    async def test_pool_health_check(self):
        """测试连接池健康检查"""
        await self.pool.initialize()
        
        # 启动健康检查
        await self.pool._run_health_check()
        
        # 验证所有连接都健康
        stats = self.pool.get_stats()
        self.assertEqual(stats['error_count'], 0)
    
    async def test_pool_close(self):
        """测试连接池关闭"""
        await self.pool.initialize()
        initial_count = self.pool.get_stats()['total_connections']
        
        # 关闭连接池
        await self.pool.close()
        
        # 验证所有连接都已关闭
        stats = self.pool.get_stats()
        self.assertEqual(stats['total_connections'], 0)


class TestDorisConnection(unittest.TestCase):
    """Doris连接测试"""
    
    def setUp(self):
        """设置测试环境"""
        self.config = {
            'host': 'localhost',
            'port': 9030,
            'database': 'test_doris',
            'username': 'root',
            'password': '',
            'fe_host': 'localhost',
            'be_hosts': ['localhost:8040', 'localhost:8041'],
            'extra_params': {
                'charset': 'utf8mb4',
                'autocommit': True,
                'connect_timeout': 10
            }
        }
        self.connection = DorisConnection('test-doris-conn-1', self.config)
    
    async def test_doris_connection_config(self):
        """测试Doris连接配置"""
        self.assertEqual(self.connection.fe_host, 'localhost')
        self.assertEqual(len(self.connection.be_hosts), 2)
        
        # 测试连接
        await self.connection.connect()
        self.assertTrue(self.connection.is_connected())
        
        await self.connection.disconnect()
    
    async def test_doris_query_execution(self):
        """测试Doris查询执行"""
        await self.connection.connect()
        
        # 标准查询
        result = await self.connection.execute_doris_query("SELECT 1")
        self.assertIsNotNone(result)
        
        # Stream Load查询
        result = await self.connection.execute_doris_query(
            "LOAD LABEL test_label (DATA INFILE('test.csv') INTO TABLE test_table)",
            use_stream_load=True
        )
        self.assertIsNotNone(result)
    
    def test_doris_syntax_processing(self):
        """测试Doris SQL语法处理"""
        # 测试语法预处理
        original_query = "SELECT * FROM table WHERE id = 1"
        processed_query = self.connection._process_doris_syntax(original_query)
        
        # 当前实现应该返回原查询（未来可以扩展）
        self.assertEqual(processed_query, original_query)


class TestDorisPool(unittest.TestCase):
    """Doris连接池测试"""
    
    def setUp(self):
        """设置测试环境"""
        self.pool_config = {
            'connection': {
                'host': 'localhost',
                'port': 9030,
                'database': 'test_doris',
                'username': 'root',
                'password': '',
                'fe_host': 'localhost',
                'be_hosts': ['localhost:8040', 'localhost:8041'],
                'extra_params': {
                    'charset': 'utf8mb4',
                    'autocommit': True,
                    'connect_timeout': 10
                }
            },
            'pool': {
                'min_size': 1,
                'max_size': 3,
                'max_idle_time': 300,
                'connect_timeout': 10.0,
                'query_timeout': 30.0,
                'health_check_enabled': True,
                'health_check_interval': 60,
                'health_check_query': 'SELECT 1'
            },
            'doris_options': {
                'stream_load_enabled': True
            }
        }
        self.pool = DorisPool('test-doris-pool', self.pool_config)
    
    async def test_doris_pool_initialization(self):
        """测试Doris连接池初始化"""
        await self.pool.initialize()
        
        # 验证配置
        self.assertTrue(self.pool._stream_load_enabled)
        
        # 验证连接池状态
        stats = self.pool.get_stats()
        self.assertEqual(stats['total_connections'], 1)  # min_size
        self.assertEqual(stats['idle_connections'], 1)
    
    async def test_doris_connection_creation(self):
        """测试Doris连接创建"""
        await self.pool.initialize()
        
        async with self.pool.acquire_connection() as conn:
            self.assertIsInstance(conn, DorisConnection)
            self.assertTrue(conn.is_connected())
    
    async def test_doris_query_execution(self):
        """测试通过Doris连接池执行查询"""
        await self.pool.initialize()
        
        # 标准查询
        result = await self.pool.execute_doris_query("SELECT COUNT(*) FROM test_table")
        self.assertIsNotNone(result)
        
        # Stream Load查询
        result = await self.pool.execute_doris_query(
            "LOAD LABEL test_stream_load",
            use_stream_load=True
        )
        self.assertIsNotNone(result)


class TestConnectionFactory(unittest.TestCase):
    """连接工厂测试"""
    
    def setUp(self):
        """设置测试环境"""
        # 创建模拟的数据源配置
        from src.query_api.config.models import (
            DataSourceConfig, ConnectionConfig, PoolConfig, SSLConfig
        )
        from pydantic import SecretStr
        
        self.mysql_config = DataSourceConfig(
            name='test-mysql',
            type=DataSourceType.MYSQL,
            enabled=True,
            description='测试MySQL数据源',
            connection=ConnectionConfig(
                host='localhost',
                port=3306,
                database='test_db',
                username='test',
                password=SecretStr('test'),
                charset='utf8mb4',
                timezone='UTC'
            ),
            pool=PoolConfig(
                min_size=2,
                max_size=10,
                max_idle_time=300,
                connect_timeout=10,
                query_timeout=30,
                retry_attempts=3,
                retry_delay=1.0,
                health_check_enabled=True,
                health_check_interval=30,
                health_check_query='SELECT 1'
            )
        )
        
        self.doris_config = DataSourceConfig(
            name='test-doris',
            type=DataSourceType.DORIS,
            enabled=True,
            description='测试Doris数据源',
            connection=ConnectionConfig(
                host='localhost',
                port=9030,
                database='test_doris',
                username='root',
                password=SecretStr(''),
                charset='utf8mb4',
                timezone='UTC'
            ),
            pool=PoolConfig(
                min_size=1,
                max_size=5,
                max_idle_time=600,
                connect_timeout=10,
                query_timeout=120,
                retry_attempts=2,
                retry_delay=2.0,
                health_check_enabled=True,
                health_check_interval=60,
                health_check_query='SELECT 1'
            )
        )
    
    def test_supported_types(self):
        """测试支持的数据库类型"""
        supported_types = ConnectionFactory.get_supported_types()
        
        self.assertIn(DataSourceType.CLICKHOUSE, supported_types)
        self.assertIn(DataSourceType.MYSQL, supported_types)
        self.assertIn(DataSourceType.DORIS, supported_types)
        
        # 测试支持检查
        self.assertTrue(ConnectionFactory.is_supported(DataSourceType.MYSQL))
        self.assertTrue(ConnectionFactory.is_supported(DataSourceType.DORIS))
    
    def test_mysql_pool_creation(self):
        """测试MySQL连接池创建"""
        pool = ConnectionFactory.create_pool(self.mysql_config)
        
        self.assertIsInstance(pool, MySQLPool)
        self.assertEqual(pool.name, 'test-mysql')
    
    def test_doris_pool_creation(self):
        """测试Doris连接池创建"""
        pool = ConnectionFactory.create_pool(self.doris_config)
        
        self.assertIsInstance(pool, DorisPool)
        self.assertEqual(pool.name, 'test-doris')
    
    def test_unsupported_type(self):
        """测试不支持的数据库类型"""
        # 创建一个不支持的类型配置
        unsupported_config = self.mysql_config.copy()
        unsupported_config.type = "unsupported_db"
        
        with self.assertRaises(Exception):
            ConnectionFactory.create_pool(unsupported_config)


class TestPoolManager(unittest.TestCase):
    """连接池管理器测试"""
    
    def setUp(self):
        """设置测试环境"""
        self.manager = PoolManager()
        
        # 创建测试配置
        from src.query_api.config.models import (
            DataSourceConfig, ConnectionConfig, PoolConfig
        )
        from pydantic import SecretStr
        
        self.mysql_config = DataSourceConfig(
            name='mysql-test',
            type=DataSourceType.MYSQL,
            enabled=True,
            description='MySQL测试数据源',
            connection=ConnectionConfig(
                host='localhost',
                port=3306,
                database='test',
                username='test',
                password=SecretStr('test')
            ),
            pool=PoolConfig(
                min_size=1,
                max_size=3,
                health_check_enabled=True
            )
        )
    
    async def test_pool_lifecycle_management(self):
        """测试连接池生命周期管理"""
        # 创建连接池
        pool = await self.manager.create_pool('mysql-test', self.mysql_config)
        self.assertIsInstance(pool, MySQLPool)
        
        # 获取连接池
        retrieved_pool = self.manager.get_pool('mysql-test')
        self.assertIs(retrieved_pool, pool)
        
        # 列出连接池
        pool_list = self.manager.list_pools()
        self.assertIn('mysql-test', pool_list)
        self.assertEqual(pool_list['mysql-test']['type'], 'mysql')
        
        # 关闭连接池
        success = await self.manager.close_pool('mysql-test')
        self.assertTrue(success)
        
        # 验证连接池已移除
        self.assertIsNone(self.manager.get_pool('mysql-test'))
    
    async def test_duplicate_pool_creation(self):
        """测试重复创建连接池"""
        # 创建第一个连接池
        pool1 = await self.manager.create_pool('duplicate-test', self.mysql_config)
        
        # 创建重复名称的连接池，应该替换旧的
        pool2 = await self.manager.create_pool('duplicate-test', self.mysql_config)
        
        self.assertIsNot(pool1, pool2)
        self.assertIs(self.manager.get_pool('duplicate-test'), pool2)
    
    async def test_manager_stats(self):
        """测试管理器统计信息"""
        # 创建多个连接池
        await self.manager.create_pool('mysql-1', self.mysql_config)
        await self.manager.create_pool('mysql-2', self.mysql_config)
        
        stats = self.manager.get_stats()
        self.assertEqual(stats['total_pools'], 2)
        self.assertIn('mysql-1', stats['pool_names'])
        self.assertIn('mysql-2', stats['pool_names'])
        self.assertIn('mysql', [t for t in stats['supported_types'] if 'mysql' in t.lower()])
        
        # 清理
        await self.manager.close_all()
        
        final_stats = self.manager.get_stats()
        self.assertEqual(final_stats['total_pools'], 0)


class TestIntegration(unittest.TestCase):
    """集成测试"""
    
    async def test_end_to_end_workflow(self):
        """测试端到端工作流"""
        # 创建连接池管理器
        manager = PoolManager()
        
        # 配置Doris数据源
        from src.query_api.config.models import (
            DataSourceConfig, ConnectionConfig, PoolConfig
        )
        from pydantic import SecretStr
        
        doris_config = DataSourceConfig(
            name='integration-doris',
            type=DataSourceType.DORIS,
            enabled=True,
            description='集成测试Doris数据源',
            connection=ConnectionConfig(
                host='localhost',
                port=9030,
                database='test_integration',
                username='root',
                password=SecretStr('')
            ),
            pool=PoolConfig(
                min_size=1,
                max_size=2,
                health_check_enabled=True
            )
        )
        
        # 创建连接池
        pool = await manager.create_pool('integration-doris', doris_config)
        
        # 执行查询
        result = await pool.execute_query("SELECT 1 as test_column")
        self.assertIsNotNone(result)
        
        # 执行Doris特定查询
        doris_result = await pool.execute_doris_query(
            "SELECT COUNT(*) FROM information_schema.tables"
        )
        self.assertIsNotNone(doris_result)
        
        # 验证连接池状态
        stats = pool.get_stats()
        self.assertGreaterEqual(stats['query_count'], 2)
        
        # 清理
        await manager.close_all()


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
for test_class in [TestMockMySQLClient, TestMySQLConnection, TestMySQLPool, 
                   TestDorisConnection, TestDorisPool, TestPoolManager, TestIntegration]:
    for attr_name in dir(test_class):
        if attr_name.startswith('test_') and asyncio.iscoroutinefunction(getattr(test_class, attr_name)):
            # 创建同步包装器
            original_method = getattr(test_class, attr_name)
            
            def make_sync_test(async_method):
                def sync_test(self):
                    return run_async_test(async_method(self))
                return sync_test
            
            # 替换为同步版本
            setattr(test_class, attr_name, make_sync_test(original_method))


if __name__ == '__main__':
    # 运行所有测试
    unittest.main(verbosity=2)