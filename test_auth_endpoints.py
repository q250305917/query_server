#!/usr/bin/env python3
"""
直接测试认证端点，避免网络代理问题。
"""

import asyncio
import requests
import json
import time
import sys
from pathlib import Path

# 测试API密钥
API_KEY = "uqapi_RgnKca5u0ChusVZujfw0hovXmO2bO3GU96Fxc_s8esRoqrKvKgHZ8itbYwE"
BASE_URL = "http://127.0.0.1:8001"


def test_endpoint(method, endpoint, headers=None, data=None, description=""):
    """测试单个端点。"""
    url = f"{BASE_URL}{endpoint}"
    headers = headers or {}
    
    print(f"🔍 测试: {description}")
    print(f"   方法: {method}")
    print(f"   端点: {endpoint}")
    print(f"   头部: {headers}")
    
    try:
        if method.upper() == "GET":
            response = requests.get(url, headers=headers, timeout=10)
        elif method.upper() == "POST":
            response = requests.post(url, headers=headers, json=data, timeout=10)
        else:
            print(f"   ❌ 不支持的方法: {method}")
            return False
        
        print(f"   状态码: {response.status_code}")
        print(f"   响应头: {dict(response.headers)}")
        
        try:
            response_data = response.json()
            print(f"   响应体: {json.dumps(response_data, indent=2, ensure_ascii=False)}")
        except:
            print(f"   响应体: {response.text[:200]}...")
        
        print(f"   结果: {'✅ 成功' if response.status_code < 400 else '❌ 失败'}")
        print("-" * 80)
        return response.status_code < 400
        
    except Exception as e:
        print(f"   ❌ 请求失败: {e}")
        print("-" * 80)
        return False


def main():
    """主测试函数。"""
    print("🚀 开始测试认证端点")
    print("=" * 80)
    
    # 等待服务器启动
    print("⏳ 等待服务器启动...")
    time.sleep(2)
    
    success_count = 0
    total_tests = 0
    
    # 1. 测试无认证访问查询端点（应该成功）
    total_tests += 1
    if test_endpoint(
        "POST",
        "/api/v1/query",
        data={
            "data_source": "mysql",
            "dry_run": True,
            "query": {
                "select": {"fields": [{"field": "id"}]},
                "from": {"source": {"table": "users"}}
            }
        },
        description="无认证访问查询端点 (应该成功)"
    ):
        success_count += 1
    
    # 2. 测试无认证访问统计端点（应该失败）
    total_tests += 1
    response_ok = test_endpoint(
        "GET",
        "/api/v1/stats",
        description="无认证访问统计端点 (应该返回401)"
    )
    # 这里期望失败，所以如果返回401就算成功
    if not response_ok:
        success_count += 1
    
    # 3. 测试有效API密钥访问统计端点（应该成功）
    total_tests += 1
    if test_endpoint(
        "GET",
        "/api/v1/stats",
        headers={"X-API-Key": API_KEY},
        description="使用有效API密钥访问统计端点 (应该成功)"
    ):
        success_count += 1
    
    # 4. 测试无效API密钥访问统计端点（应该失败）
    total_tests += 1
    response_ok = test_endpoint(
        "GET",
        "/api/v1/stats",
        headers={"X-API-Key": "invalid_api_key"},
        description="使用无效API密钥访问统计端点 (应该返回401)"
    )
    # 这里期望失败，所以如果返回401就算成功
    if not response_ok:
        success_count += 1
    
    # 5. 测试健康检查端点（应该始终成功）
    total_tests += 1
    if test_endpoint(
        "GET",
        "/api/v1/health",
        description="健康检查端点 (应该始终成功)"
    ):
        success_count += 1
    
    # 6. 测试Authorization头部方式
    total_tests += 1
    if test_endpoint(
        "GET",
        "/api/v1/stats",
        headers={"Authorization": f"Bearer {API_KEY}"},
        description="使用Authorization头部访问统计端点 (应该成功)"
    ):
        success_count += 1
    
    print("📊 测试总结")
    print("=" * 80)
    print(f"总测试数: {total_tests}")
    print(f"成功数: {success_count}")
    print(f"失败数: {total_tests - success_count}")
    print(f"成功率: {success_count / total_tests * 100:.1f}%")
    
    if success_count == total_tests:
        print("🎉 所有测试通过！")
        return True
    else:
        print(f"⚠️  有 {total_tests - success_count} 个测试失败")
        return False


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n测试被用户中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 测试出错: {e}")
        sys.exit(1)