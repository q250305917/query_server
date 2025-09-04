#!/usr/bin/env python3
"""
创建测试API密钥的脚本。

用于生成不同权限级别的API密钥来测试认证系统。
"""

import asyncio
import sys
import os
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.query_api.auth.manager import APIKeyManager, FileAPIKeyStorage
from src.query_api.auth.generator import APIKeyGenerator
from src.query_api.auth.models import APIKey, APIKeyCreate, Permission, RateLimitConfig


async def create_test_api_keys():
    """创建多个测试API密钥，用于测试不同的权限级别。"""
    
    print("🔑 正在创建测试API密钥...")
    
    # 初始化认证管理器
    storage = FileAPIKeyStorage()
    generator = APIKeyGenerator.create_development_generator()
    manager = APIKeyManager(storage=storage, generator=generator)
    
    # 定义不同权限级别的API密钥
    api_keys_to_create = [
        {
            "name": "测试管理员密钥",
            "description": "具有完整管理员权限的测试密钥",
            "permissions": [
                Permission.QUERY_READ,
                Permission.QUERY_EXECUTE,
                Permission.CONFIG_READ,
                Permission.CONFIG_WRITE,
                Permission.ADMIN
            ],
            "rate_limit": RateLimitConfig(
                requests_per_minute=1000,
                requests_per_hour=50000,
                requests_per_day=1000000
            )
        },
        {
            "name": "查询权限密钥",
            "description": "只有查询读取和执行权限的密钥",
            "permissions": [
                Permission.QUERY_READ,
                Permission.QUERY_EXECUTE
            ],
            "rate_limit": RateLimitConfig(
                requests_per_minute=100,
                requests_per_hour=5000,
                requests_per_day=100000
            )
        },
        {
            "name": "只读密钥",
            "description": "只有查询读取权限的密钥（不能执行）",
            "permissions": [
                Permission.QUERY_READ
            ],
            "rate_limit": RateLimitConfig(
                requests_per_minute=50,
                requests_per_hour=2000,
                requests_per_day=50000
            )
        },
        {
            "name": "配置管理密钥",
            "description": "具有配置读取权限的密钥",
            "permissions": [
                Permission.CONFIG_READ
            ],
            "rate_limit": RateLimitConfig(
                requests_per_minute=30,
                requests_per_hour=1000,
                requests_per_day=10000
            )
        }
    ]
    
    created_keys = []
    
    for key_info in api_keys_to_create:
        try:
            # 创建API密钥请求
            key_request = APIKeyCreate(
                name=key_info["name"],
                description=key_info["description"],
                permissions=key_info["permissions"],
                rate_limit=key_info["rate_limit"],
                expires_in_days=30  # 30天后过期
            )
            
            # 创建API密钥
            api_key = await manager.create_api_key(key_request)
            created_keys.append(api_key)
            
            print(f"✅ 创建成功: {key_info['name']}")
            print(f"   API密钥: {api_key.api_key}")  # 字段名修改为 api_key
            print(f"   权限: {[p.value for p in key_info['permissions']]}")
            print(f"   ID: {api_key.id}")
            print(f"   过期时间: {api_key.expires_at}")
            print(f"   速率限制: {key_info['rate_limit'].requests_per_minute}/分钟")
            print()
            
        except Exception as e:
            print(f"❌ 创建失败 {key_info['name']}: {e}")
    
    print(f"🎉 总共成功创建了 {len(created_keys)} 个API密钥!")
    
    if created_keys:
        print("\n📋 密钥总结:")
        print("-" * 80)
        for i, key in enumerate(created_keys, 1):
            permissions = [p.value for p in key.permissions]
            print(f"{i}. {key.name}")
            print(f"   密钥: {key.api_key}")  # 字段名修改为 api_key
            print(f"   权限: {', '.join(permissions)}")
            print(f"   速率限制: {key.rate_limit.requests_per_minute}/分钟")
            print()
    
    return created_keys


async def list_existing_keys():
    """列出现有的API密钥。"""
    print("📝 现有API密钥列表:")
    print("-" * 50)
    
    try:
        storage = FileAPIKeyStorage()
        manager = APIKeyManager(storage=storage, generator=APIKeyGenerator())
        
        # 列出所有密钥
        keys = await manager.list_api_keys()
        
        if not keys:
            print("   (没有现有的API密钥)")
        else:
            for i, key in enumerate(keys, 1):
                status = "✅ 活跃" if key.is_active else "❌ 已禁用"
                expired = "🕒 已过期" if key.is_expired else "⏰ 有效"
                permissions = [p.value for p in key.permissions]
                
                print(f"{i}. {key.name} - {status} {expired}")
                print(f"   密钥前缀: {key.key_prefix}")  # 在列表中只显示前缀
                print(f"   权限: {', '.join(permissions)}")
                print(f"   创建时间: {key.created_at}")
                print(f"   过期时间: {key.expires_at}")
                print()
    
    except Exception as e:
        print(f"   ❌ 无法读取现有密钥: {e}")
    
    print()


async def main():
    """主函数。"""
    print("🚀 API密钥管理工具")
    print("=" * 50)
    print()
    
    # 先列出现有密钥
    await list_existing_keys()
    
    # 询问用户是否要创建新密钥
    response = input("是否要创建新的测试API密钥？ (y/n): ").lower().strip()
    
    if response in ('y', 'yes', '是'):
        print()
        await create_test_api_keys()
    else:
        print("操作已取消。")


if __name__ == "__main__":
    # 确保data目录存在
    data_dir = Path("data/api_keys")
    data_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n操作已被用户取消。")
    except Exception as e:
        print(f"\n❌ 发生错误: {e}")
        sys.exit(1)