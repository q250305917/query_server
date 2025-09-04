#!/usr/bin/env python3
"""
快速创建一个简单的API密钥用于测试。
"""

import asyncio
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.query_api.auth.manager import APIKeyManager, FileAPIKeyStorage
from src.query_api.auth.generator import APIKeyGenerator
from src.query_api.auth.models import APIKey, APIKeyCreate, Permission, RateLimitConfig


async def create_simple_key():
    """创建一个简单的测试API密钥。"""
    
    print("🔑 创建简单的测试API密钥...")
    
    # 初始化认证管理器
    storage = FileAPIKeyStorage()
    generator = APIKeyGenerator.create_development_generator()
    manager = APIKeyManager(storage=storage, generator=generator)
    
    # 创建具有所有权限的管理员密钥
    key_request = APIKeyCreate(
        name="完整测试密钥",
        description="具有所有权限的测试密钥",
        permissions=[
            Permission.QUERY_READ,
            Permission.QUERY_EXECUTE,
            Permission.CONFIG_READ,
            Permission.CONFIG_WRITE,
            Permission.ADMIN
        ],
        rate_limit=RateLimitConfig(
            requests_per_minute=1000,
            requests_per_hour=50000,
            requests_per_day=1000000
        ),
        expires_in_days=30
    )
    
    try:
        # 创建API密钥
        api_key = await manager.create_api_key(key_request)
        
        print(f"✅ 创建成功!")
        print(f"   API密钥: {api_key.api_key}")
        print(f"   权限: {[p.value for p in api_key.permissions]}")
        print(f"   ID: {api_key.id}")
        print(f"   过期时间: {api_key.expires_at}")
        print()
        
        return api_key.api_key
        
    except Exception as e:
        print(f"❌ 创建失败: {e}")
        return None


if __name__ == "__main__":
    # 确保data目录存在
    data_dir = Path("data/api_keys")
    data_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        key = asyncio.run(create_simple_key())
        if key:
            print(f"🎉 测试用API密钥: {key}")
    except Exception as e:
        print(f"❌ 发生错误: {e}")
        sys.exit(1)