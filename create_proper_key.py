#!/usr/bin/env python3
"""
使用系统API密钥生成器创建正确格式的测试密钥
"""

import asyncio
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root / "src"))

from query_api.auth.generator import APIKeyGenerator
from query_api.auth.manager import APIKeyManager, FileAPIKeyStorage
from query_api.auth.models import APIKeyCreate, Permission


async def create_proper_test_key():
    """使用系统生成器创建正确的测试密钥"""
    
    # 创建存储和生成器
    storage = FileAPIKeyStorage("data/api_keys")
    generator = APIKeyGenerator.create_development_generator()
    manager = APIKeyManager(storage=storage, generator=generator)
    
    # 创建API密钥请求
    request = APIKeyCreate(
        name="test_key",
        permissions=[Permission.QUERY_READ, Permission.QUERY_EXECUTE],
        description="测试用API密钥"
    )
    
    try:
        # 创建密钥
        response = await manager.create_api_key(request)
        
        print(f"✅ 测试API密钥创建成功!")
        print(f"密钥ID: {response.id}")
        print(f"测试密钥: {response.api_key}")
        print(f"密钥前缀: {response.key_prefix}")
        print(f"权限: {[p.value for p in response.permissions]}")
        print(f"过期时间: {response.expires_at}")
        
        return response.api_key
        
    except Exception as e:
        print(f"❌ 创建测试密钥失败: {e}")
        import traceback
        traceback.print_exc()
        return None


if __name__ == "__main__":
    asyncio.run(create_proper_test_key())