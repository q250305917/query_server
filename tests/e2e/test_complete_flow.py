"""
端到端集成测试套件

测试完整的API工作流程，包括：
1. 认证流程
2. 多数据源查询
3. 缓存机制
4. 错误处理
5. 并发处理
"""

import asyncio
import pytest
import httpx
from datetime import datetime, timedelta
from typing import Dict, Any
import json

from tests.conftest import TestConfig


class TestE2ECompleteFlow:
    """端到端完整流程测试"""
    
    @pytest.fixture(autouse=True)
    async def setup(self, test_app, test_client):
        """测试前准备"""
        self.app = test_app
        self.client = test_client
        self.base_url = "http://testserver"
        
        # 生成测试API密钥
        response = await self.client.post(
            "/api/v1/auth/keys",
            json={
                "name": "e2e-test-key",
                "scopes": ["read", "write", "admin"],
                "expires_in_days": 1
            }
        )
        assert response.status_code == 201
        self.api_key = response.json()["api_key"]
        self.headers = {"X-API-Key": self.api_key}
    
    @pytest.mark.asyncio
    async def test_complete_query_workflow(self):
        """测试完整的查询工作流程"""
        
        # 1. 健康检查
        response = await self.client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
        
        # 2. 认证测试 - 无API密钥应该失败
        response = await self.client.post(
            "/api/v1/query",
            json={"query": "SELECT 1"}
        )
        assert response.status_code == 401
        
        # 3. 使用API密钥查询ClickHouse
        clickhouse_query = {
            "database": "clickhouse",
            "query": "SELECT version() as version, now() as current_time",
            "format": "json"
        }
        response = await self.client.post(
            "/api/v1/query",
            json=clickhouse_query,
            headers=self.headers
        )
        assert response.status_code == 200
        result = response.json()
        assert "data" in result
        assert len(result["data"]) > 0
        assert "version" in result["data"][0]
        
        # 4. 查询Doris
        doris_query = {
            "database": "doris",
            "query": "SELECT COUNT(*) as count FROM information_schema.tables",
            "format": "json"
        }
        response = await self.client.post(
            "/api/v1/query",
            json=doris_query,
            headers=self.headers
        )
        assert response.status_code == 200
        result = response.json()
        assert "data" in result
        
        # 5. 测试缓存 - 相同查询应该更快
        import time
        
        # 第一次查询
        start_time = time.time()
        response1 = await self.client.post(
            "/api/v1/query",
            json=clickhouse_query,
            headers=self.headers
        )
        first_query_time = time.time() - start_time
        
        # 第二次查询（应该从缓存返回）
        start_time = time.time()
        response2 = await self.client.post(
            "/api/v1/query",
            json=clickhouse_query,
            headers=self.headers
        )
        second_query_time = time.time() - start_time
        
        assert response1.json() == response2.json()
        # 缓存查询应该更快（至少快50%）
        assert second_query_time < first_query_time * 0.5
    
    @pytest.mark.asyncio
    async def test_concurrent_queries(self):
        """测试并发查询处理"""
        
        async def execute_query(client, query_id: int):
            """执行单个查询"""
            query = {
                "database": "clickhouse",
                "query": f"SELECT {query_id} as id, sleep(0.1)",
                "format": "json"
            }
            response = await client.post(
                "/api/v1/query",
                json=query,
                headers=self.headers
            )
            return response.status_code, response.json()
        
        # 创建10个并发查询
        tasks = []
        async with httpx.AsyncClient(app=self.app, base_url=self.base_url) as client:
            for i in range(10):
                task = execute_query(client, i)
                tasks.append(task)
            
            # 执行所有查询
            results = await asyncio.gather(*tasks)
        
        # 验证所有查询成功
        for status_code, result in results:
            assert status_code == 200
            assert "data" in result
    
    @pytest.mark.asyncio
    async def test_error_handling_flow(self):
        """测试错误处理流程"""
        
        # 1. 无效的SQL语法
        invalid_query = {
            "database": "clickhouse",
            "query": "SELCT * FORM table",  # 故意的语法错误
            "format": "json"
        }
        response = await self.client.post(
            "/api/v1/query",
            json=invalid_query,
            headers=self.headers
        )
        assert response.status_code == 400
        error = response.json()
        assert "error" in error
        assert "detail" in error
        
        # 2. 不存在的表
        nonexistent_table = {
            "database": "clickhouse",
            "query": "SELECT * FROM nonexistent_table_xyz",
            "format": "json"
        }
        response = await self.client.post(
            "/api/v1/query",
            json=nonexistent_table,
            headers=self.headers
        )
        assert response.status_code in [400, 404]
        
        # 3. 超时查询（如果支持）
        timeout_query = {
            "database": "clickhouse",
            "query": "SELECT sleep(30)",
            "format": "json",
            "timeout": 1  # 1秒超时
        }
        response = await self.client.post(
            "/api/v1/query",
            json=timeout_query,
            headers=self.headers
        )
        assert response.status_code in [408, 504]  # Request Timeout or Gateway Timeout
    
    @pytest.mark.asyncio
    async def test_api_key_lifecycle(self):
        """测试API密钥完整生命周期"""
        
        # 1. 创建新密钥
        create_response = await self.client.post(
            "/api/v1/auth/keys",
            json={
                "name": "lifecycle-test",
                "scopes": ["read"],
                "expires_in_days": 1
            }
        )
        assert create_response.status_code == 201
        new_key = create_response.json()["api_key"]
        key_id = create_response.json()["id"]
        
        # 2. 使用新密钥
        test_headers = {"X-API-Key": new_key}
        response = await self.client.post(
            "/api/v1/query",
            json={
                "database": "clickhouse",
                "query": "SELECT 1",
                "format": "json"
            },
            headers=test_headers
        )
        assert response.status_code == 200
        
        # 3. 列出密钥
        list_response = await self.client.get(
            "/api/v1/auth/keys",
            headers=self.headers  # 使用管理员密钥
        )
        assert list_response.status_code == 200
        keys = list_response.json()
        assert any(k["id"] == key_id for k in keys)
        
        # 4. 撤销密钥
        revoke_response = await self.client.delete(
            f"/api/v1/auth/keys/{key_id}",
            headers=self.headers
        )
        assert revoke_response.status_code == 204
        
        # 5. 验证密钥已失效
        response = await self.client.post(
            "/api/v1/query",
            json={
                "database": "clickhouse",
                "query": "SELECT 1",
                "format": "json"
            },
            headers=test_headers
        )
        assert response.status_code == 401
    
    @pytest.mark.asyncio
    async def test_monitoring_integration(self):
        """测试监控集成"""
        
        # 1. Metrics端点
        response = await self.client.get("/metrics")
        assert response.status_code == 200
        metrics = response.text
        assert "http_requests_total" in metrics
        assert "http_request_duration_seconds" in metrics
        
        # 2. 执行一些查询以生成指标
        for _ in range(5):
            await self.client.post(
                "/api/v1/query",
                json={
                    "database": "clickhouse",
                    "query": "SELECT 1",
                    "format": "json"
                },
                headers=self.headers
            )
        
        # 3. 再次检查指标
        response = await self.client.get("/metrics")
        assert response.status_code == 200
        metrics = response.text
        # 验证请求计数增加
        assert 'http_requests_total{' in metrics
        assert 'method="POST"' in metrics
        assert 'path="/api/v1/query"' in metrics
    
    @pytest.mark.asyncio
    async def test_rate_limiting(self):
        """测试速率限制"""
        
        # 快速发送多个请求
        responses = []
        for i in range(150):  # 假设限制是100请求/分钟
            response = await self.client.post(
                "/api/v1/query",
                json={
                    "database": "clickhouse",
                    "query": f"SELECT {i}",
                    "format": "json"
                },
                headers=self.headers
            )
            responses.append(response.status_code)
            
            # 如果遇到速率限制，停止
            if response.status_code == 429:
                break
        
        # 应该有一些请求被速率限制
        assert 429 in responses
    
    @pytest.mark.asyncio  
    async def test_cross_database_transaction(self):
        """测试跨数据库事务场景"""
        
        # 1. 在ClickHouse创建测试表
        ch_create = {
            "database": "clickhouse",
            "query": """
                CREATE TABLE IF NOT EXISTS test_e2e (
                    id UInt32,
                    name String,
                    created DateTime
                ) ENGINE = MergeTree()
                ORDER BY id
            """,
            "format": "json"
        }
        response = await self.client.post(
            "/api/v1/query",
            json=ch_create,
            headers=self.headers
        )
        assert response.status_code == 200
        
        # 2. 插入测试数据
        ch_insert = {
            "database": "clickhouse",
            "query": """
                INSERT INTO test_e2e (id, name, created)
                VALUES (1, 'test1', now()), (2, 'test2', now())
            """,
            "format": "json"
        }
        response = await self.client.post(
            "/api/v1/query",
            json=ch_insert,
            headers=self.headers
        )
        assert response.status_code == 200
        
        # 3. 查询验证
        ch_select = {
            "database": "clickhouse",
            "query": "SELECT * FROM test_e2e ORDER BY id",
            "format": "json"
        }
        response = await self.client.post(
            "/api/v1/query",
            json=ch_select,
            headers=self.headers
        )
        assert response.status_code == 200
        result = response.json()
        assert len(result["data"]) == 2
        assert result["data"][0]["name"] == "test1"
        
        # 4. 清理测试表
        ch_drop = {
            "database": "clickhouse",
            "query": "DROP TABLE IF EXISTS test_e2e",
            "format": "json"
        }
        response = await self.client.post(
            "/api/v1/query",
            json=ch_drop,
            headers=self.headers
        )
        assert response.status_code == 200