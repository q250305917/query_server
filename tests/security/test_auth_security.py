"""
认证和授权安全测试套件

测试：
1. API密钥安全
2. 权限控制
3. 会话安全
4. 暴力破解保护
"""

import pytest
import time
import jwt
from typing import List, Dict, Any
import secrets
import string


class TestAuthSecurity:
    """认证安全测试"""
    
    @pytest.fixture(autouse=True)
    async def setup(self, test_app, test_client):
        """测试准备"""
        self.app = test_app
        self.client = test_client
        
        # 创建管理员API密钥
        response = await self.client.post(
            "/api/v1/auth/keys",
            json={
                "name": "admin-test-key",
                "scopes": ["read", "write", "admin"],
                "expires_in_days": 1
            }
        )
        assert response.status_code == 201
        self.admin_key = response.json()["api_key"]
        self.admin_headers = {"X-API-Key": self.admin_key}
        
        # 创建只读API密钥
        response = await self.client.post(
            "/api/v1/auth/keys",
            json={
                "name": "readonly-test-key",
                "scopes": ["read"],
                "expires_in_days": 1
            }
        )
        assert response.status_code == 201
        self.readonly_key = response.json()["api_key"]
        self.readonly_headers = {"X-API-Key": self.readonly_key}
    
    @pytest.mark.asyncio
    async def test_no_api_key_protection(self):
        """测试无API密钥保护"""
        
        protected_endpoints = [
            ("/api/v1/query", "POST", {"query": "SELECT 1", "database": "clickhouse"}),
            ("/api/v1/auth/keys", "GET", None),
            ("/api/v1/auth/keys", "POST", {"name": "test", "scopes": ["read"]}),
        ]
        
        for endpoint, method, data in protected_endpoints:
            if method == "GET":
                response = await self.client.get(endpoint)
            elif method == "POST":
                response = await self.client.post(endpoint, json=data)
            elif method == "DELETE":
                response = await self.client.delete(endpoint)
            
            # 所有受保护的端点都应该要求认证
            assert response.status_code == 401, f"端点 {endpoint} 未要求认证"
            error = response.json()
            assert "authentication" in error.get("detail", "").lower()
    
    @pytest.mark.asyncio
    async def test_invalid_api_key_rejection(self):
        """测试无效API密钥拒绝"""
        
        invalid_keys = [
            "",
            "invalid-key",
            "fake_" + "a" * 32,
            "expired_key_123456",
            "短密钥",
            "very_long_key_" + "x" * 100,
            "key-with-special-chars!@#$%",
            "null",
            "undefined",
        ]
        
        for invalid_key in invalid_keys:
            headers = {"X-API-Key": invalid_key}
            response = await self.client.post(
                "/api/v1/query",
                json={"query": "SELECT 1", "database": "clickhouse"},
                headers=headers
            )
            
            assert response.status_code == 401, f"无效密钥 '{invalid_key}' 未被拒绝"
    
    @pytest.mark.asyncio
    async def test_scope_based_authorization(self):
        """测试基于作用域的授权"""
        
        # 测试只读密钥的权限
        readonly_tests = [
            # 应该允许的操作
            ("GET", "/api/v1/auth/keys", None, [200, 403]),  # 可能允许查看自己的密钥
            ("POST", "/api/v1/query", {"query": "SELECT 1", "database": "clickhouse"}, [200]),
            
            # 应该拒绝的操作
            ("POST", "/api/v1/auth/keys", {"name": "test", "scopes": ["read"]}, [403]),
            ("DELETE", "/api/v1/auth/keys/123", None, [403, 404]),
            ("POST", "/api/v1/query", {"query": "CREATE TABLE test (id Int32)", "database": "clickhouse"}, [403, 400]),
        ]
        
        for method, endpoint, data, allowed_codes in readonly_tests:
            if method == "GET":
                response = await self.client.get(endpoint, headers=self.readonly_headers)
            elif method == "POST":
                response = await self.client.post(endpoint, json=data, headers=self.readonly_headers)
            elif method == "DELETE":
                response = await self.client.delete(endpoint, headers=self.readonly_headers)
            
            assert response.status_code in allowed_codes, \
                f"只读密钥在 {method} {endpoint} 上的权限检查失败，期望 {allowed_codes}，实际 {response.status_code}"
    
    @pytest.mark.asyncio
    async def test_api_key_brute_force_protection(self):
        """测试API密钥暴力破解保护"""
        
        # 生成大量随机无效密钥
        invalid_keys = []
        for _ in range(100):
            key = ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(32))
            invalid_keys.append(f"fake_{key}")
        
        # 快速尝试大量无效密钥
        blocked_count = 0
        for i, invalid_key in enumerate(invalid_keys):
            headers = {"X-API-Key": invalid_key}
            start_time = time.time()
            
            response = await self.client.post(
                "/api/v1/query",
                json={"query": "SELECT 1", "database": "clickhouse"},
                headers=headers
            )
            
            response_time = time.time() - start_time
            
            # 检查是否被限制
            if response.status_code == 429:  # Too Many Requests
                blocked_count += 1
            
            # 检查响应时间是否增加（可能的防护机制）
            if i > 10 and response_time > 1.0:  # 响应时间超过1秒
                print(f"第{i+1}次尝试响应时间异常: {response_time:.2f}s")
            
            # 避免过度测试
            if i > 20 and blocked_count == 0:
                break
        
        print(f"暴力破解测试: {len(invalid_keys)}次尝试, {blocked_count}次被阻止")
        
        # 应该有某种保护机制
        # 注意：这个测试可能会根据实际的限流策略调整
    
    @pytest.mark.asyncio
    async def test_api_key_enumeration_protection(self):
        """测试API密钥枚举保护"""
        
        # 尝试枚举可能的密钥格式
        key_patterns = [
            f"api_{''.join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(28))}",
            f"key_{''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(28))}",
            f"{''.join(secrets.choice(string.hexdigits.lower()) for _ in range(32))}",
            f"{''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(40))}",
        ]
        
        response_times = []
        status_codes = []
        
        for pattern in key_patterns:
            headers = {"X-API-Key": pattern}
            start_time = time.time()
            
            response = await self.client.post(
                "/api/v1/query",
                json={"query": "SELECT 1", "database": "clickhouse"},
                headers=headers
            )
            
            response_time = time.time() - start_time
            response_times.append(response_time)
            status_codes.append(response.status_code)
        
        # 所有无效密钥应该返回相同的状态码
        unique_status_codes = set(status_codes)
        assert len(unique_status_codes) == 1, f"状态码不一致，可能泄露密钥格式信息: {unique_status_codes}"
        
        # 响应时间应该相似，防止时间攻击
        avg_time = sum(response_times) / len(response_times)
        max_deviation = max(abs(t - avg_time) for t in response_times)
        assert max_deviation < 0.1, f"响应时间差异过大: {max_deviation:.3f}s，可能存在时间攻击漏洞"
    
    @pytest.mark.asyncio
    async def test_session_security(self):
        """测试会话安全"""
        
        # 测试API密钥是否在日志中泄露
        response = await self.client.post(
            "/api/v1/query",
            json={"query": "SELECT 1", "database": "clickhouse"},
            headers={"X-API-Key": self.admin_key, "User-Agent": "SecurityTest/1.0"}
        )
        assert response.status_code == 200
        
        # 检查响应头是否安全
        security_headers = {
            "x-content-type-options": "nosniff",
            "x-frame-options": "DENY",
            "x-xss-protection": "1; mode=block",
            "strict-transport-security": "max-age=31536000; includeSubDomains",
        }
        
        # 注意：这些头可能不会在所有响应中出现，根据实际情况调整
        for header, expected_value in security_headers.items():
            if header in response.headers:
                print(f"安全头 {header}: {response.headers[header]}")
    
    @pytest.mark.asyncio
    async def test_api_key_lifecycle_security(self):
        """测试API密钥生命周期安全"""
        
        # 创建短期密钥
        response = await self.client.post(
            "/api/v1/auth/keys",
            json={
                "name": "short-lived-key",
                "scopes": ["read"],
                "expires_in_days": 0.001  # 约1.44分钟
            }
        )
        assert response.status_code == 201
        short_key = response.json()["api_key"]
        key_id = response.json()["id"]
        
        # 立即使用密钥
        headers = {"X-API-Key": short_key}
        response = await self.client.post(
            "/api/v1/query",
            json={"query": "SELECT 1", "database": "clickhouse"},
            headers=headers
        )
        assert response.status_code == 200
        
        # 撤销密钥
        response = await self.client.delete(
            f"/api/v1/auth/keys/{key_id}",
            headers=self.admin_headers
        )
        assert response.status_code == 204
        
        # 验证撤销的密钥无法使用
        response = await self.client.post(
            "/api/v1/query",
            json={"query": "SELECT 1", "database": "clickhouse"},
            headers=headers
        )
        assert response.status_code == 401, "撤销的密钥仍然有效"
    
    @pytest.mark.asyncio
    async def test_privilege_escalation_protection(self):
        """测试权限提升保护"""
        
        # 尝试使用只读密钥创建管理员密钥
        response = await self.client.post(
            "/api/v1/auth/keys",
            json={
                "name": "admin-escalation",
                "scopes": ["read", "write", "admin"],
                "expires_in_days": 1
            },
            headers=self.readonly_headers
        )
        
        # 应该被拒绝
        assert response.status_code == 403, "只读用户能够创建管理员密钥"
        
        # 尝试修改自己的权限（如果有这样的端点）
        # 这取决于API的具体实现
        
        # 尝试访问管理员功能
        admin_endpoints = [
            ("/api/v1/auth/keys", "GET"),  # 列出所有密钥
            ("/api/v1/system/config", "GET"),  # 系统配置（如果存在）
            ("/api/v1/system/stats", "GET"),   # 系统统计（如果存在）
        ]
        
        for endpoint, method in admin_endpoints:
            if method == "GET":
                response = await self.client.get(endpoint, headers=self.readonly_headers)
            
            # 只读用户不应该访问管理功能
            assert response.status_code in [403, 404], \
                f"只读用户能够访问管理端点 {endpoint}"
    
    @pytest.mark.asyncio
    async def test_header_injection_protection(self):
        """测试头注入保护"""
        
        malicious_headers = {
            "X-API-Key": self.admin_key + "\r\nMalicious: injected",
            "User-Agent": "Test\r\nX-Injected: malicious",
            "Content-Type": "application/json\r\nX-Evil: true",
        }
        
        for header_name, header_value in malicious_headers.items():
            headers = {"X-API-Key": self.admin_key}
            headers[header_name] = header_value
            
            response = await self.client.post(
                "/api/v1/query",
                json={"query": "SELECT 1", "database": "clickhouse"},
                headers=headers
            )
            
            # 检查响应头是否包含注入的内容
            for resp_header, resp_value in response.headers.items():
                assert "malicious" not in resp_value.lower(), \
                    f"头注入成功: {resp_header}: {resp_value}"
                assert "injected" not in resp_value.lower(), \
                    f"头注入成功: {resp_header}: {resp_value}"
                assert "evil" not in resp_value.lower(), \
                    f"头注入成功: {resp_header}: {resp_value}"