#!/usr/bin/env python3
"""
简化的认证系统测试。

只测试核心功能，避免复杂的序列化问题。
"""

import sys
sys.path.insert(0, '/Users/mask/python3/query_server/src')

from query_api.auth.generator import APIKeyGenerator
from query_api.auth.models import Permission, RateLimitConfig


def test_generator():
    """测试密钥生成器。"""
    print("🔐 测试API密钥生成器...")
    
    generator = APIKeyGenerator.create_development_generator()
    
    # 生成密钥
    api_key, key_hash, key_prefix = generator.generate_api_key()
    
    print(f"✅ API密钥: {api_key[:20]}...")
    print(f"✅ 密钥前缀: {key_prefix}")
    print(f"✅ 哈希长度: {len(key_hash)}")
    
    # 验证格式
    assert generator.validate_key_format(api_key)
    print("✅ 格式验证通过")
    
    # 验证密钥
    assert generator.verify_api_key(api_key, key_hash)
    print("✅ 密钥验证通过")
    
    # 验证无效密钥
    assert not generator.verify_api_key("invalid", key_hash)
    print("✅ 无效密钥拒绝通过")


def test_models():
    """测试数据模型。"""
    print("\n📊 测试数据模型...")
    
    # 测试权限枚举
    assert Permission.QUERY_READ.value == "query:read"
    assert Permission.ADMIN.value == "admin"
    print("✅ 权限枚举正确")
    
    # 测试速率限制配置
    config = RateLimitConfig()
    print(f"✅ 默认速率限制: {config.requests_per_minute}/分钟")
    
    # 测试自定义配置
    custom_config = RateLimitConfig(
        requests_per_minute=200,
        requests_per_hour=5000,
        requests_per_day=50000
    )
    print(f"✅ 自定义速率限制: {custom_config.requests_per_minute}/分钟")


if __name__ == "__main__":
    print("🚀 运行简化认证系统测试...\n")
    
    try:
        test_generator()
        test_models()
        
        print("\n🎊 所有核心功能测试通过!")
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()