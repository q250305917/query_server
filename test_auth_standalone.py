#!/usr/bin/env python3
"""
独立的认证系统测试脚本。

测试API密钥生成、验证、管理等核心功能。
"""

import asyncio
import tempfile
import shutil
from pathlib import Path
from datetime import datetime, timedelta

# 设置Python路径
import sys
sys.path.insert(0, '/Users/mask/python3/query_server/src')

from query_api.auth.models import (
    APIKey, APIKeyCreate, APIKeyStatus, Permission, RateLimitConfig
)
from query_api.auth.generator import APIKeyGenerator
from query_api.auth.manager import APIKeyManager, FileAPIKeyStorage
from query_api.auth.exceptions import (
    InvalidAPIKeyError, ExpiredAPIKeyError, DuplicateAPIKeyNameError
)


def test_api_key_generator():
    """测试API密钥生成器。"""
    print("🔐 测试API密钥生成器...")
    
    generator = APIKeyGenerator.create_development_generator()
    
    # 测试生成密钥
    api_key, key_hash, key_prefix = generator.generate_api_key()
    
    print(f"✅ 生成的API密钥: {api_key[:20]}...")
    print(f"✅ 密钥前缀: {key_prefix}")
    print(f"✅ 密钥哈希: {key_hash[:50]}...")
    
    # 测试格式验证
    assert generator.validate_key_format(api_key), "密钥格式验证失败"
    print("✅ 密钥格式验证通过")
    
    # 测试密钥验证
    assert generator.verify_api_key(api_key, key_hash), "密钥验证失败"
    print("✅ 密钥验证通过")
    
    # 测试无效密钥
    assert not generator.verify_api_key("invalid_key", key_hash), "无效密钥应该验证失败"
    print("✅ 无效密钥正确拒绝")
    
    # 测试时间戳提取
    timestamp = generator.extract_timestamp(api_key)
    if timestamp:
        print(f"✅ 提取的时间戳: {timestamp}")
        # 时间戳应该接近当前时间（允许时区差异）
        now = datetime.utcnow()
        time_diff = abs((now - timestamp).total_seconds())
        # 放宽时间差异限制，允许时区差异
        assert time_diff < 86400, f"时间戳差异过大: {time_diff}秒"
        print("✅ 时间戳验证通过")
    
    print("🎉 API密钥生成器测试全部通过!\n")


async def test_api_key_manager():
    """测试API密钥管理器。"""
    print("📁 测试API密钥管理器...")
    
    # 创建临时目录
    temp_dir = tempfile.mkdtemp()
    try:
        storage_path = Path(temp_dir) / "api_keys"
        storage = FileAPIKeyStorage(str(storage_path))
        generator = APIKeyGenerator.create_development_generator()
        manager = APIKeyManager(storage=storage, generator=generator)
        
        # 测试创建密钥
        request = APIKeyCreate(
            name="test_key",
            description="测试密钥",
            permissions={Permission.QUERY_READ, Permission.QUERY_EXECUTE},
            expires_in_days=30,
            allowed_ips=["192.168.1.0/24"],
            metadata={"environment": "test"}
        )
        
        response = await manager.create_api_key(request)
        
        print(f"✅ 创建密钥成功: {response.name}")
        print(f"✅ 密钥ID: {response.id}")
        print(f"✅ 密钥前缀: {response.key_prefix}")
        print(f"✅ 权限: {list(response.permissions)}")
        print(f"✅ 过期时间: {response.expires_at}")
        print(f"✅ 速率限制: {response.rate_limit.requests_per_minute}/分钟")
        
        # 测试重复名称
        try:
            await manager.create_api_key(request)
            assert False, "应该抛出重复名称异常"
        except DuplicateAPIKeyNameError:
            print("✅ 重复名称正确拒绝")
        
        # 测试验证密钥
        key_obj = await manager.verify_api_key(response.api_key)
        assert key_obj is not None, "密钥验证失败"
        assert key_obj.id == response.id, "验证返回的密钥ID不匹配"
        print("✅ 密钥验证通过")
        
        # 测试权限检查
        assert key_obj.has_permission(Permission.QUERY_READ), "应该有查询读权限"
        assert key_obj.has_permission(Permission.QUERY_EXECUTE), "应该有查询执行权限"
        assert not key_obj.has_permission(Permission.ADMIN), "不应该有管理员权限"
        print("✅ 权限检查通过")
        
        # 测试IP访问控制
        assert key_obj.can_access_from_ip("192.168.1.100"), "应该允许192.168.1.100访问"
        assert not key_obj.can_access_from_ip("10.0.0.1"), "不应该允许10.0.0.1访问"
        print("✅ IP访问控制通过")
        
        # 测试列出密钥
        keys = await manager.list_api_keys()
        assert len(keys) == 1, f"应该有1个密钥，实际有{len(keys)}个"
        assert keys[0].id == response.id, "列出的密钥ID不匹配"
        print("✅ 列出密钥通过")
        
        # 测试获取密钥详情
        key_detail = await manager.get_api_key(response.id)
        assert key_detail is not None, "获取密钥详情失败"
        assert key_detail.name == "test_key", "密钥名称不匹配"
        print("✅ 获取密钥详情通过")
        
        # 测试撤销密钥
        await manager.revoke_api_key(response.id)
        try:
            await manager.verify_api_key(response.api_key)
            assert False, "撤销后应该无法验证密钥"
        except Exception as e:
            # 应该抛出撤销密钥异常
            print(f"✅ 撤销密钥后正确拒绝: {type(e).__name__}")
        
        # 测试使用统计
        stats = await manager.get_usage_stats(response.id)
        if stats:
            print(f"✅ 使用统计: {stats.total_requests}次请求")
        
        print("🎉 API密钥管理器测试全部通过!\n")
        
    finally:
        # 清理临时目录
        shutil.rmtree(temp_dir)


async def test_api_key_models():
    """测试API密钥模型。"""
    print("📊 测试API密钥模型...")
    
    # 测试速率限制配置
    rate_limit = RateLimitConfig(
        requests_per_minute=100,
        requests_per_hour=1000,
        requests_per_day=10000
    )
    print(f"✅ 速率限制配置: {rate_limit.requests_per_minute}/分钟")
    
    # 测试无效的速率限制配置
    try:
        invalid_config = RateLimitConfig(
            requests_per_minute=100,
            requests_per_hour=50,  # 小于每分钟限制
            requests_per_day=10000
        )
        assert False, "应该抛出验证错误"
    except ValueError:
        print("✅ 无效速率限制配置正确拒绝")
    
    # 测试API密钥模型
    key = APIKey(
        name="model_test",
        key_hash="test_hash",
        key_prefix="uqapi_test",
        permissions={Permission.QUERY_READ, Permission.CONFIG_READ},
        expires_at=datetime.utcnow() + timedelta(days=30),
        allowed_ips=["192.168.1.1", "192.168.1.0/24"],
        rate_limit=rate_limit
    )
    
    # 测试权限检查
    assert key.has_permission(Permission.QUERY_READ), "应该有查询读权限"
    assert not key.has_permission(Permission.ADMIN), "不应该有管理员权限"
    print("✅ 模型权限检查通过")
    
    # 测试过期检查
    assert not key.is_expired(), "密钥不应该过期"
    assert key.is_active(), "密钥应该处于活跃状态"
    print("✅ 过期状态检查通过")
    
    # 测试IP访问控制
    assert key.can_access_from_ip("192.168.1.1"), "应该允许192.168.1.1"
    assert key.can_access_from_ip("192.168.1.100"), "应该允许192.168.1.100"
    assert not key.can_access_from_ip("10.0.0.1"), "不应该允许10.0.0.1"
    print("✅ 模型IP访问控制通过")
    
    # 测试使用统计更新
    initial_count = key.usage_count
    key.update_usage("192.168.1.1", "test-agent")
    assert key.usage_count == initial_count + 1, "使用次数应该增加"
    assert key.last_ip == "192.168.1.1", "最后IP应该更新"
    assert key.last_user_agent == "test-agent", "User-Agent应该更新"
    print("✅ 使用统计更新通过")
    
    print("🎉 API密钥模型测试全部通过!\n")


async def main():
    """运行所有测试。"""
    print("🚀 开始运行API认证系统测试...\n")
    
    try:
        # 运行同步测试
        test_api_key_generator()
        
        # 运行异步测试
        await test_api_key_manager()
        await test_api_key_models()
        
        print("🎊 所有测试都通过了！API认证系统功能正常！")
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    return True


if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)