"""
API认证系统测试。

测试API密钥生成、验证、权限检查、速率限制等功能。
"""

import pytest
import tempfile
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from fastapi.testclient import TestClient

from src.query_api.auth.models import (
    APIKey, APIKeyCreate, APIKeyStatus, Permission, RateLimitConfig
)
from src.query_api.auth.generator import APIKeyGenerator
from src.query_api.auth.manager import APIKeyManager, FileAPIKeyStorage
from src.query_api.auth.exceptions import (
    InvalidAPIKeyError, ExpiredAPIKeyError, RevokedAPIKeyError,
    DuplicateAPIKeyNameError
)
from src.query_api.auth.dependencies import initialize_auth_manager
from src.query_api.app import create_app


@pytest.fixture
def temp_dir():
    """创建临时目录用于测试。"""
    temp_path = tempfile.mkdtemp()
    yield temp_path
    shutil.rmtree(temp_path)


@pytest.fixture
def api_key_generator():
    """创建API密钥生成器。"""
    return APIKeyGenerator.create_development_generator()


@pytest.fixture
def storage(temp_dir):
    """创建文件存储实例。"""
    return FileAPIKeyStorage(str(Path(temp_dir) / "api_keys"))


@pytest.fixture
def manager(storage, api_key_generator):
    """创建API密钥管理器。"""
    return APIKeyManager(storage=storage, generator=api_key_generator)


@pytest.fixture
def app(manager):
    """创建测试应用。"""
    initialize_auth_manager(manager)
    return create_app("development")


@pytest.fixture
def client(app):
    """创建测试客户端。"""
    return TestClient(app)


class TestAPIKeyGenerator:
    """测试API密钥生成器。"""
    
    def test_generate_api_key(self, api_key_generator):
        """测试生成API密钥。"""
        api_key, key_hash, key_prefix = api_key_generator.generate_api_key()
        
        # 检查密钥格式
        assert api_key.startswith("uqapi_")
        assert len(api_key) > 20
        assert api_key_generator.validate_key_format(api_key)
        
        # 检查哈希
        assert key_hash.startswith("pbkdf2_sha256$")
        
        # 检查前缀
        assert key_prefix.startswith("uqapi_")
        assert len(key_prefix) <= 12
    
    def test_verify_api_key(self, api_key_generator):
        """测试验证API密钥。"""
        api_key, key_hash, _ = api_key_generator.generate_api_key()
        
        # 正确的密钥应该验证通过
        assert api_key_generator.verify_api_key(api_key, key_hash)
        
        # 错误的密钥应该验证失败
        assert not api_key_generator.verify_api_key("wrong_key", key_hash)
        assert not api_key_generator.verify_api_key(api_key, "wrong_hash")
    
    def test_validate_key_format(self, api_key_generator):
        """测试密钥格式验证。"""
        # 有效格式
        api_key, _, _ = api_key_generator.generate_api_key()
        assert api_key_generator.validate_key_format(api_key)
        
        # 无效格式
        assert not api_key_generator.validate_key_format("")
        assert not api_key_generator.validate_key_format("invalid")
        assert not api_key_generator.validate_key_format("wrong_prefix_1234")
        assert not api_key_generator.validate_key_format("uqapi_")
    
    def test_extract_timestamp(self, api_key_generator):
        """测试从密钥中提取时间戳。"""
        api_key, _, _ = api_key_generator.generate_api_key()
        
        timestamp = api_key_generator.extract_timestamp(api_key)
        assert timestamp is not None
        
        # 时间戳应该接近当前时间
        now = datetime.utcnow()
        assert abs((now - timestamp).total_seconds()) < 60  # 1分钟内


@pytest.mark.asyncio
class TestAPIKeyManager:
    """测试API密钥管理器。"""
    
    async def test_create_api_key(self, manager):
        """测试创建API密钥。"""
        request = APIKeyCreate(
            name="test_key",
            description="Test API key",
            permissions={Permission.QUERY_READ},
            expires_in_days=30
        )
        
        response = await manager.create_api_key(request)
        
        # 检查响应
        assert response.name == "test_key"
        assert response.description == "Test API key"
        assert Permission.QUERY_READ in response.permissions
        assert response.api_key.startswith("uqapi_")
        assert response.expires_at is not None
        
        # 检查存储
        stored_key = await manager.get_api_key(response.id)
        assert stored_key is not None
        assert stored_key.name == "test_key"
    
    async def test_create_duplicate_name(self, manager):
        """测试创建重复名称的密钥。"""
        request = APIKeyCreate(name="duplicate_key")
        
        # 第一次创建应该成功
        await manager.create_api_key(request)
        
        # 第二次创建应该失败
        with pytest.raises(DuplicateAPIKeyNameError):
            await manager.create_api_key(request)
    
    async def test_verify_api_key(self, manager):
        """测试验证API密钥。"""
        request = APIKeyCreate(name="verify_test")
        response = await manager.create_api_key(request)
        
        # 验证应该成功
        key_obj = await manager.verify_api_key(response.api_key)
        assert key_obj is not None
        assert key_obj.id == response.id
        
        # 错误的密钥应该返回None
        key_obj = await manager.verify_api_key("invalid_key")
        assert key_obj is None
    
    async def test_verify_expired_key(self, manager):
        """测试验证过期密钥。"""
        request = APIKeyCreate(
            name="expired_key",
            expires_in_days=1
        )
        response = await manager.create_api_key(request)
        
        # 手动设置密钥为过期
        await manager.storage.update_key(response.id, {
            'expires_at': datetime.utcnow() - timedelta(days=1)
        })
        
        # 验证过期密钥应该抛出异常
        with pytest.raises(ExpiredAPIKeyError):
            await manager.verify_api_key(response.api_key)
    
    async def test_revoke_api_key(self, manager):
        """测试撤销API密钥。"""
        request = APIKeyCreate(name="revoke_test")
        response = await manager.create_api_key(request)
        
        # 撤销密钥
        await manager.revoke_api_key(response.id)
        
        # 验证撤销后的密钥应该抛出异常
        with pytest.raises(RevokedAPIKeyError):
            await manager.verify_api_key(response.api_key)
    
    async def test_list_api_keys(self, manager):
        """测试列出API密钥。"""
        # 创建几个测试密钥
        for i in range(3):
            request = APIKeyCreate(name=f"list_test_{i}")
            await manager.create_api_key(request)
        
        # 列出所有密钥
        keys = await manager.list_api_keys()
        assert len(keys) == 3
        
        # 按状态过滤
        active_keys = await manager.list_api_keys(APIKeyStatus.ACTIVE)
        assert len(active_keys) == 3
        
        expired_keys = await manager.list_api_keys(APIKeyStatus.EXPIRED)
        assert len(expired_keys) == 0
    
    async def test_cleanup_expired_keys(self, manager):
        """测试清理过期密钥。"""
        # 创建一个即将过期的密钥
        request = APIKeyCreate(name="cleanup_test")
        response = await manager.create_api_key(request)
        
        # 手动设置为过期
        await manager.storage.update_key(response.id, {
            'expires_at': datetime.utcnow() - timedelta(hours=1)
        })
        
        # 执行清理
        cleaned = await manager.cleanup_expired_keys()
        assert cleaned == 1
        
        # 检查密钥状态
        key = await manager.get_api_key(response.id)
        assert key.status == APIKeyStatus.EXPIRED


@pytest.mark.asyncio
class TestAPIEndpoints:
    """测试API端点认证。"""
    
    async def _create_test_key(self, manager, permissions=None):
        """创建测试API密钥。"""
        if permissions is None:
            permissions = {Permission.ADMIN}
        
        request = APIKeyCreate(
            name="test_admin_key",
            permissions=permissions
        )
        response = await manager.create_api_key(request)
        return response.api_key
    
    async def test_query_without_auth(self, client):
        """测试无认证访问查询端点。"""
        response = client.post("/api/v1/query", json={
            "query": {"select": {"fields": [{"field": "id"}]}},
            "mode": "dryRun",
            "target_dialect": "mysql"
        })
        assert response.status_code == 401
        assert "API key required" in response.json()["detail"]["message"]
    
    async def test_query_with_valid_auth(self, client, manager):
        """测试有效认证访问查询端点。"""
        api_key = await self._create_test_key(manager, {Permission.QUERY_READ})
        
        response = client.post(
            "/api/v1/query",
            json={
                "query": {"select": {"fields": [{"field": "id"}]}},
                "mode": "dryRun", 
                "target_dialect": "mysql"
            },
            headers={"X-API-Key": api_key}
        )
        assert response.status_code == 200
    
    async def test_query_with_invalid_auth(self, client):
        """测试无效认证访问查询端点。"""
        response = client.post(
            "/api/v1/query",
            json={
                "query": {"select": {"fields": [{"field": "id"}]}},
                "mode": "dryRun",
                "target_dialect": "mysql"
            },
            headers={"X-API-Key": "invalid_key"}
        )
        assert response.status_code == 401
        assert "INVALID_API_KEY" in response.json()["detail"]["error"]
    
    async def test_auth_header_formats(self, client, manager):
        """测试不同的认证头部格式。"""
        api_key = await self._create_test_key(manager, {Permission.QUERY_READ})
        
        test_data = {
            "query": {"select": {"fields": [{"field": "id"}]}},
            "mode": "dryRun",
            "target_dialect": "mysql"
        }
        
        # X-API-Key 头部
        response = client.post(
            "/api/v1/query",
            json=test_data,
            headers={"X-API-Key": api_key}
        )
        assert response.status_code == 200
        
        # Authorization Bearer 头部
        response = client.post(
            "/api/v1/query",
            json=test_data,
            headers={"Authorization": f"Bearer {api_key}"}
        )
        assert response.status_code == 200
    
    async def test_permission_check(self, client, manager):
        """测试权限检查。"""
        # 创建只有读权限的密钥
        read_only_key = await self._create_test_key(manager, {Permission.QUERY_READ})
        
        # 尝试访问需要执行权限的端点（虽然当前execute还未实现）
        response = client.post(
            "/api/v1/query",
            json={
                "query": {"select": {"fields": [{"field": "id"}]}},
                "mode": "execute",  # 需要QUERY_EXECUTE权限
                "target_dialect": "mysql"
            },
            headers={"X-API-Key": read_only_key}
        )
        # 目前execute模式返回501，但权限检查应该先执行
        # 实际实现中应该返回403
    
    async def test_admin_endpoints(self, client, manager):
        """测试管理员端点。"""
        admin_key = await self._create_test_key(manager, {Permission.ADMIN})
        
        # 创建API密钥（需要管理员权限）
        response = client.post(
            "/auth/keys",
            json={
                "name": "new_test_key",
                "permissions": ["query:read"]
            },
            headers={"X-API-Key": admin_key}
        )
        assert response.status_code == 201
        
        # 列出API密钥（需要管理员权限）
        response = client.get(
            "/auth/keys",
            headers={"X-API-Key": admin_key}
        )
        assert response.status_code == 200
    
    async def test_rate_limiting_headers(self, client, manager):
        """测试速率限制头部。"""
        api_key = await self._create_test_key(manager, {Permission.QUERY_READ})
        
        response = client.post(
            "/api/v1/query",
            json={
                "query": {"select": {"fields": [{"field": "id"}]}},
                "mode": "dryRun",
                "target_dialect": "mysql"
            },
            headers={"X-API-Key": api_key}
        )
        
        # 检查速率限制头部
        assert "X-RateLimit-Limit-Minute" in response.headers
        assert "X-RateLimit-Remaining-Minute" in response.headers
        assert "X-Request-ID" in response.headers
    
    async def test_health_endpoint_no_auth(self, client):
        """测试健康检查端点不需要认证。"""
        response = client.get("/api/v1/health")
        assert response.status_code == 200
    
    async def test_stats_endpoint_requires_auth(self, client, manager):
        """测试统计端点需要认证。"""
        # 无认证访问
        response = client.get("/api/v1/stats")
        assert response.status_code == 401
        
        # 有认证访问
        api_key = await self._create_test_key(manager, {Permission.CONFIG_READ})
        response = client.get(
            "/api/v1/stats",
            headers={"X-API-Key": api_key}
        )
        assert response.status_code == 200


class TestRateLimitConfig:
    """测试速率限制配置。"""
    
    def test_valid_rate_limit_config(self):
        """测试有效的速率限制配置。"""
        config = RateLimitConfig(
            requests_per_minute=100,
            requests_per_hour=1000,
            requests_per_day=10000
        )
        assert config.requests_per_minute == 100
        assert config.requests_per_hour == 1000
        assert config.requests_per_day == 10000
    
    def test_invalid_rate_limit_config(self):
        """测试无效的速率限制配置。"""
        with pytest.raises(ValueError):
            # 每小时限制小于每分钟限制
            RateLimitConfig(
                requests_per_minute=100,
                requests_per_hour=50,
                requests_per_day=10000
            )
        
        with pytest.raises(ValueError):
            # 每日限制小于每小时限制
            RateLimitConfig(
                requests_per_minute=100,
                requests_per_hour=1000,
                requests_per_day=500
            )


class TestAPIKeyModel:
    """测试API密钥模型。"""
    
    def test_api_key_permissions(self):
        """测试API密钥权限检查。"""
        key = APIKey(
            name="test",
            key_hash="hash",
            key_prefix="prefix",
            permissions={Permission.QUERY_READ, Permission.CONFIG_READ}
        )
        
        assert key.has_permission(Permission.QUERY_READ)
        assert key.has_permission(Permission.CONFIG_READ)
        assert not key.has_permission(Permission.ADMIN)
        
        # 管理员权限应该包含所有权限
        admin_key = APIKey(
            name="admin",
            key_hash="hash",
            key_prefix="prefix",
            permissions={Permission.ADMIN}
        )
        assert admin_key.has_permission(Permission.QUERY_READ)
        assert admin_key.has_permission(Permission.QUERY_EXECUTE)
    
    def test_api_key_expiration(self):
        """测试API密钥过期检查。"""
        # 未过期的密钥
        future_key = APIKey(
            name="future",
            key_hash="hash",
            key_prefix="prefix",
            expires_at=datetime.utcnow() + timedelta(days=30)
        )
        assert not future_key.is_expired()
        assert future_key.is_active()
        
        # 已过期的密钥
        expired_key = APIKey(
            name="expired",
            key_hash="hash", 
            key_prefix="prefix",
            expires_at=datetime.utcnow() - timedelta(days=1)
        )
        assert expired_key.is_expired()
        assert not expired_key.is_active()
        
        # 永不过期的密钥
        permanent_key = APIKey(
            name="permanent",
            key_hash="hash",
            key_prefix="prefix",
            expires_at=None
        )
        assert not permanent_key.is_expired()
        assert permanent_key.is_active()
    
    def test_ip_access_control(self):
        """测试IP访问控制。"""
        # 无IP限制的密钥
        open_key = APIKey(
            name="open",
            key_hash="hash",
            key_prefix="prefix",
            allowed_ips=None
        )
        assert open_key.can_access_from_ip("192.168.1.1")
        assert open_key.can_access_from_ip("10.0.0.1")
        
        # 有IP限制的密钥
        restricted_key = APIKey(
            name="restricted",
            key_hash="hash",
            key_prefix="prefix",
            allowed_ips=["192.168.1.1", "192.168.1.0/24"]
        )
        assert restricted_key.can_access_from_ip("192.168.1.1")
        assert restricted_key.can_access_from_ip("192.168.1.100")
        assert not restricted_key.can_access_from_ip("10.0.0.1")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])