"""
ClickHouse连接池测试套件

测试ClickHouse连接池的所有功能，包括连接管理、健康检查、错误处理等。
Epic 2 Story 2.2 测试实现。
"""

import asyncio
import pytest
from datetime import datetime
from unittest.mock import Mock, patch, AsyncMock
from typing import Dict, Any

# 创建mock模块以避免导入错误
import sys
sys_modules_mock = {
    'clickhouse_driver': Mock(),
    'clickhouse_driver.client': Mock(),
}

with patch.dict('sys.modules', sys_modules_mock):
    from src.query_api.database.clickhouse import ClickHouseConnection, ClickHousePool, MockClickHouseClient
    from src.query_api.database.base import ConnectionStatus
    from src.query_api.database.exceptions import (
        ClickHouseConnectionError, ClickHouseQueryError, 
        ConnectionTimeoutError, QueryTimeoutError, PoolExhaustedError
    )
    from src.query_api.database.factory import ConnectionFactory, PoolManager
    from src.query_api.config.models import (
        DataSourceConfig, DataSourceType, ConnectionConfig, PoolConfig
    )


class TestClickHouseConnection:
    """测试ClickHouse连接"""
    
    def setup_method(self):
        """设置测试环境"""
        self.connection_config = {
            'host': 'localhost',
            'port': 9000,
            'database': 'default',
            'username': 'default',
            'password': '',
            'secure': False,
            'compression': True,
            'connect_timeout': 10,
            'send_receive_timeout': 300
        }
        
        self.connection = ClickHouseConnection(self.connection_config)
    
    @pytest.mark.asyncio
    async def test_connection_creation(self):
        """测试连接创建"""
        assert self.connection.status == ConnectionStatus.CLOSED
        assert self.connection.host == 'localhost'
        assert self.connection.port == 9000
        assert self.connection.database == 'default'
        assert self.connection.username == 'default'
        assert self.connection.query_count == 0
    
    @pytest.mark.asyncio
    async def test_connection_connect_disconnect(self):
        """测试连接和断开"""
        # 测试连接
        await self.connection.connect()
        assert self.connection.status == ConnectionStatus.IDLE
        assert self.connection._native_connection is not None
        
        # 测试断开
        await self.connection.disconnect()
        assert self.connection.status == ConnectionStatus.CLOSED
        assert self.connection._native_connection is None
    
    @pytest.mark.asyncio
    async def test_health_check(self):
        """测试健康检查"""
        # 未连接时应该返回False
        assert await self.connection.is_healthy() == False
        
        # 连接后应该返回True
        await self.connection.connect()
        assert await self.connection.is_healthy() == True
        
        # 断开后应该返回False
        await self.connection.disconnect()
        assert await self.connection.is_healthy() == False
    
    @pytest.mark.asyncio
    async def test_query_execution(self):
        """测试查询执行"""
        await self.connection.connect()
        
        # 测试简单查询
        result = await self.connection.execute_query("SELECT 1")
        assert result is not None
        assert self.connection.query_count == 1
        
        # 测试带参数查询
        result = await self.connection.execute_query(
            "SELECT * FROM test WHERE id = %(id)s", 
            {'id': 1}
        )
        assert result is not None
        assert self.connection.query_count == 2
        
        await self.connection.disconnect()
    
    @pytest.mark.asyncio
    async def test_batch_execution(self):
        """测试批量执行"""
        await self.connection.connect()
        
        parameters = [{'id': i} for i in range(5)]
        result = await self.connection.execute_many(
            "INSERT INTO test (id) VALUES (%(id)s)",
            parameters
        )
        
        assert result is not None
        assert self.connection.query_count == 5
        
        await self.connection.disconnect()
    
    @pytest.mark.asyncio
    async def test_connection_error_handling(self):
        """测试连接错误处理"""
        # 测试在未连接状态下执行查询
        with pytest.raises(ClickHouseConnectionError):
            await self.connection.execute_query("SELECT 1")
    
    @pytest.mark.asyncio
    async def test_connection_timeout(self):
        """测试连接超时"""
        # 创建一个会超时的连接
        timeout_config = self.connection_config.copy()
        timeout_config['connect_timeout'] = 0.001  # 很短的超时时间
        
        # 模拟超时场景
        with patch.object(MockClickHouseClient, 'connect', 
                         side_effect=asyncio.TimeoutError()):
            connection = ClickHouseConnection(timeout_config)
            with pytest.raises(ClickHouseConnectionError):
                await connection.connect()
    
    @pytest.mark.asyncio
    async def test_connection_stats(self):
        """测试连接统计"""
        await self.connection.connect()
        
        # 执行一些查询
        await self.connection.execute_query("SELECT 1")
        await self.connection.execute_query("SELECT 2")
        
        stats = self.connection.get_stats()
        assert stats['status'] == 'idle'
        assert stats['query_count'] == 2
        assert stats['error_count'] == 0
        assert 'created_at' in stats
        assert 'uptime' in stats
        
        await self.connection.disconnect()


class TestClickHousePool:
    """测试ClickHouse连接池"""
    
    def setup_method(self):
        """设置测试环境"""
        self.connection_config = {
            'host': 'localhost',
            'port': 9000,
            'database': 'test_db',
            'username': 'default',
            'password': '',
            'secure': False,
            'compression': True,
            'connect_timeout': 10,
            'send_receive_timeout': 300
        }
        
        self.pool = ClickHousePool(
            connection_config=self.connection_config,
            min_size=2,
            max_size=5,
            max_idle_time=300,
            health_check_interval=30
        )
    
    @pytest.mark.asyncio
    async def test_pool_initialization(self):
        """测试连接池初始化"""
        await self.pool.initialize()
        
        stats = self.pool.get_stats()
        assert stats['total_connections'] >= 2  # 至少有最小连接数
        assert stats['min_size'] == 2
        assert stats['max_size'] == 5
        assert stats['is_closed'] == False
        
        await self.pool.close()
    
    @pytest.mark.asyncio
    async def test_connection_acquisition(self):
        """测试连接获取"""
        await self.pool.initialize()
        
        # 获取连接
        conn = await self.pool.get_connection(timeout=5.0)
        assert isinstance(conn, ClickHouseConnection)
        assert conn.status == ConnectionStatus.BUSY
        
        # 归还连接
        await self.pool.return_connection(conn)
        assert conn.status == ConnectionStatus.IDLE
        
        await self.pool.close()
    
    @pytest.mark.asyncio
    async def test_connection_context_manager(self):
        """测试连接上下文管理器"""
        await self.pool.initialize()
        
        async with self.pool.connection() as conn:
            assert isinstance(conn, ClickHouseConnection)
            assert conn.status == ConnectionStatus.BUSY
            
            # 执行查询
            result = await conn.execute_query("SELECT 1")
            assert result is not None
        
        # 连接应该已经归还
        assert conn.status == ConnectionStatus.IDLE
        
        await self.pool.close()
    
    @pytest.mark.asyncio
    async def test_pool_query_execution(self):
        """测试通过连接池执行查询"""
        await self.pool.initialize()
        
        # 测试单个查询
        result = await self.pool.execute_query("SELECT 1")
        assert result is not None
        
        # 测试批量查询
        parameters = [{'id': i} for i in range(3)]
        result = await self.pool.execute_many(
            "INSERT INTO test (id) VALUES (%(id)s)",
            parameters
        )
        assert result is not None
        
        stats = self.pool.get_stats()
        assert stats['total_queries'] >= 4  # 1个单查询 + 3个批量查询
        
        await self.pool.close()
    
    @pytest.mark.asyncio
    async def test_pool_exhaustion(self):
        """测试连接池耗尽"""
        # 创建小连接池
        small_pool = ClickHousePool(
            connection_config=self.connection_config,
            min_size=1,
            max_size=2,
            max_idle_time=300,
            health_check_interval=30
        )
        
        await small_pool.initialize()
        
        # 获取所有连接
        conn1 = await small_pool.get_connection()
        conn2 = await small_pool.get_connection()
        
        # 第三个连接应该超时
        with pytest.raises(PoolExhaustedError):
            await small_pool.get_connection(timeout=0.1)
        
        # 归还连接
        await small_pool.return_connection(conn1)
        await small_pool.return_connection(conn2)
        
        await small_pool.close()
    
    @pytest.mark.asyncio
    async def test_health_check_mechanism(self):
        """测试健康检查机制"""
        # 创建快速健康检查的连接池
        fast_pool = ClickHousePool(
            connection_config=self.connection_config,
            min_size=2,
            max_size=3,
            max_idle_time=1,  # 1秒空闲超时
            health_check_interval=1  # 1秒检查间隔
        )
        
        await fast_pool.initialize()
        
        # 等待一个健康检查周期
        await asyncio.sleep(1.5)
        
        stats = fast_pool.get_stats()
        assert stats['total_connections'] >= 1
        
        await fast_pool.close()
    
    @pytest.mark.asyncio
    async def test_connection_recovery(self):
        """测试连接恢复"""
        await self.pool.initialize()
        
        # 模拟连接失败
        with patch.object(ClickHouseConnection, 'is_healthy', return_value=False):
            # 获取连接
            conn = await self.pool.get_connection()
            
            # 标记连接为错误状态
            conn.status = ConnectionStatus.ERROR
            
            # 归还连接，应该被移除
            await self.pool.return_connection(conn)
        
        # 连接池应该能够创建新连接
        healthy_conn = await self.pool.get_connection()
        assert healthy_conn.status == ConnectionStatus.BUSY
        
        await self.pool.return_connection(healthy_conn)
        await self.pool.close()
    
    @pytest.mark.asyncio
    async def test_pool_statistics(self):
        """测试连接池统计"""
        await self.pool.initialize()
        
        # 执行一些操作
        await self.pool.execute_query("SELECT 1")
        
        # 获取标准统计
        stats = self.pool.get_stats()
        assert 'total_connections' in stats
        assert 'idle_connections' in stats
        assert 'busy_connections' in stats
        assert 'total_queries' in stats
        
        # 获取ClickHouse特定统计
        ch_stats = self.pool.get_clickhouse_stats()
        assert 'reconnection_count' in ch_stats
        assert 'health_check_failures' in ch_stats
        assert 'retry_attempts' in ch_stats
        
        await self.pool.close()
    
    @pytest.mark.asyncio
    async def test_pool_closure(self):
        """测试连接池关闭"""
        await self.pool.initialize()
        
        # 获取一个连接
        conn = await self.pool.get_connection()
        
        # 关闭连接池
        await self.pool.close()
        
        stats = self.pool.get_stats()
        assert stats['is_closed'] == True
        assert stats['total_connections'] == 0


class TestConnectionFactory:
    """测试连接工厂"""
    
    def setup_method(self):
        """设置测试环境"""
        connection_config = ConnectionConfig(
            host='localhost',
            port=9000,
            database='test',
            username='default',
            password=''
        )
        
        pool_config = PoolConfig(
            min_size=1,
            max_size=3,
            connect_timeout=10,
            query_timeout=60
        )
        
        self.datasource_config = DataSourceConfig(
            name='test_clickhouse',
            type=DataSourceType.CLICKHOUSE,
            connection=connection_config,
            pool=pool_config
        )
    
    def test_supported_types(self):
        """测试支持的数据库类型"""
        supported_types = ConnectionFactory.get_supported_types()
        assert DataSourceType.CLICKHOUSE in supported_types
        
        assert ConnectionFactory.is_supported(DataSourceType.CLICKHOUSE)
        # assert not ConnectionFactory.is_supported(DataSourceType.MYSQL)  # 暂未实现
    
    def test_pool_creation(self):
        """测试连接池创建"""
        pool = ConnectionFactory.create_pool(self.datasource_config)
        
        assert isinstance(pool, ClickHousePool)
        
        stats = pool.get_stats()
        assert stats['min_size'] == 1
        assert stats['max_size'] == 3
    
    def test_connection_config_building(self):
        """测试连接配置构建"""
        config = ConnectionFactory._build_connection_config(self.datasource_config)
        
        assert config['host'] == 'localhost'
        assert config['port'] == 9000
        assert config['database'] == 'test'
        assert config['username'] == 'default'
        assert 'password' in config


class TestPoolManager:
    """测试连接池管理器"""
    
    def setup_method(self):
        """设置测试环境"""
        connection_config = ConnectionConfig(
            host='localhost',
            port=9000,
            database='test',
            username='default',
            password=''
        )
        
        pool_config = PoolConfig(
            min_size=1,
            max_size=2
        )
        
        self.datasource_config = DataSourceConfig(
            name='test_pool',
            type=DataSourceType.CLICKHOUSE,
            connection=connection_config,
            pool=pool_config
        )
        
        self.pool_manager = PoolManager()
    
    @pytest.mark.asyncio
    async def test_pool_management(self):
        """测试连接池管理"""
        # 创建连接池
        pool = await self.pool_manager.create_pool('test', self.datasource_config)
        assert isinstance(pool, ClickHousePool)
        
        # 获取连接池
        retrieved_pool = self.pool_manager.get_pool('test')
        assert retrieved_pool is pool
        
        # 列出连接池
        pools = self.pool_manager.list_pools()
        assert 'test' in pools
        assert pools['test']['type'] == 'clickhouse'
        
        # 获取统计信息
        stats = self.pool_manager.get_stats()
        assert stats['total_pools'] == 1
        assert 'test' in stats['pool_names']
        
        # 关闭连接池
        assert await self.pool_manager.close_pool('test') == True
        assert self.pool_manager.get_pool('test') is None
    
    @pytest.mark.asyncio
    async def test_close_all_pools(self):
        """测试关闭所有连接池"""
        # 创建多个连接池
        await self.pool_manager.create_pool('pool1', self.datasource_config)
        await self.pool_manager.create_pool('pool2', self.datasource_config)
        
        stats = self.pool_manager.get_stats()
        assert stats['total_pools'] == 2
        
        # 关闭所有连接池
        await self.pool_manager.close_all()
        
        stats = self.pool_manager.get_stats()
        assert stats['total_pools'] == 0


class TestIntegration:
    """集成测试"""
    
    @pytest.mark.asyncio
    async def test_full_workflow(self):
        """测试完整工作流程"""
        # 1. 创建数据源配置
        connection_config = ConnectionConfig(
            host='localhost',
            port=9000,
            database='integration_test',
            username='default',
            password=''
        )
        
        pool_config = PoolConfig(
            min_size=1,
            max_size=3,
            health_check_interval=5
        )
        
        datasource_config = DataSourceConfig(
            name='integration_test',
            type=DataSourceType.CLICKHOUSE,
            connection=connection_config,
            pool=pool_config
        )
        
        # 2. 创建连接池
        pool = ConnectionFactory.create_pool(datasource_config)
        await pool.initialize()
        
        # 3. 执行查询
        result = await pool.execute_query("SELECT 1 as test")
        assert result is not None
        
        # 4. 批量执行
        parameters = [{'value': i} for i in range(3)]
        batch_result = await pool.execute_many(
            "SELECT %(value)s as value",
            parameters
        )
        assert batch_result is not None
        
        # 5. 检查统计信息
        stats = pool.get_clickhouse_stats()
        assert stats['total_queries'] >= 4
        assert stats['total_connections'] >= 1
        
        # 6. 清理
        await pool.close()


if __name__ == "__main__":
    # 运行测试
    pytest.main([__file__, "-v"])