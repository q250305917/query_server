#!/usr/bin/env python3
"""
直接测试API密钥读取功能，调试卡住问题。
"""

import asyncio
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.query_api.auth.manager import APIKeyManager, FileAPIKeyStorage
from src.query_api.auth.generator import APIKeyGenerator
from src.query_api.auth.models import APIKeyStatus


async def debug_key_reading():
    """调试API密钥读取过程。"""
    
    print("🔍 开始调试API密钥读取...")
    
    try:
        # 初始化认证管理器
        storage = FileAPIKeyStorage()
        generator = APIKeyGenerator.create_development_generator()
        manager = APIKeyManager(storage=storage, generator=generator)
        
        # 测试API密钥
        test_key = "uqapi_RgnKca5u0ChusVZujfw0hovXmO2bO3GU96Fxc_s8esRoqrKvKgHZ8itbYwE"
        
        print(f"📋 测试API密钥: {test_key}")
        
        # 测试list_keys方法
        print("📂 测试list_keys方法...")
        keys = await storage.list_keys(APIKeyStatus.ACTIVE)
        print(f"✅ 找到 {len(keys)} 个活跃密钥")
        
        for key in keys:
            print(f"   - {key.key_prefix}: {key.name}")
        
        # 测试verify_api_key方法  
        print("🔑 测试verify_api_key方法...")
        verified_key = await manager.verify_api_key(test_key)
        
        if verified_key:
            print(f"✅ API密钥验证成功: {verified_key.name}")
            print(f"   权限: {[p.value for p in verified_key.permissions]}")
        else:
            print("❌ API密钥验证失败")
            
    except Exception as e:
        print(f"❌ 调试过程中出错: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(debug_key_reading())