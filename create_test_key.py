#!/usr/bin/env python3
"""
手动创建测试API密钥
"""

import json
import uuid
import hashlib
import os
from datetime import datetime, timedelta
from pathlib import Path


def create_test_api_key():
    """创建一个测试API密钥文件"""
    
    # 生成测试密钥
    test_key = "test-api-key-123"
    key_id = str(uuid.uuid4())
    key_prefix = test_key[:10]  # 密钥前缀
    
    # 创建密钥哈希（简化版本）
    key_hash = hashlib.sha256(test_key.encode()).hexdigest()
    
    # 创建密钥数据
    now = datetime.utcnow()
    key_data = {
        "id": key_id,
        "name": "test_key",
        "key_hash": key_hash,
        "key_prefix": key_prefix,
        "permissions": ["query:read", "query:execute"],
        "rate_limit": {
            "requests_per_minute": 60,
            "requests_per_hour": 3600
        },
        "ip_whitelist": None,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat(),
        "expires_at": (now + timedelta(days=30)).isoformat(),
        "last_used_at": None,
        "usage_count": 0,
        "status": "active",
        "description": "测试用API密钥",
        "last_user_agent": None,
        "creator": "manual_creation"
    }
    
    # 确保目录存在
    key_dir = Path("data/api_keys")
    key_dir.mkdir(parents=True, exist_ok=True)
    
    # 保存密钥文件
    key_file = key_dir / f"{key_id}.json"
    with open(key_file, 'w', encoding='utf-8') as f:
        json.dump(key_data, f, indent=2, ensure_ascii=False)
    
    # 创建索引文件
    index_data = {
        "by_hash": {
            key_hash: key_id
        },
        "by_name": {
            "test_key": [key_id]
        }
    }
    
    index_file = key_dir / "index.json"
    with open(index_file, 'w', encoding='utf-8') as f:
        json.dump(index_data, f, indent=2, ensure_ascii=False)
    
    print(f"✅ 测试API密钥创建成功!")
    print(f"密钥ID: {key_id}")
    print(f"测试密钥: {test_key}")
    print(f"密钥文件: {key_file}")
    print(f"索引文件: {index_file}")
    
    return test_key, key_id


if __name__ == "__main__":
    create_test_api_key()