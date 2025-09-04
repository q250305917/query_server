#!/usr/bin/env python3
"""
简化的查询测试 - 无需认证的基础测试
"""

import json
import httpx
import asyncio


async def test_simple_query():
    """测试简单查询构建"""
    print("🔍 测试简单查询构建")
    
    # 简单的查询，不使用CTE
    simple_query = {
        "dataSource": "clickhouse",
        "dryRun": True,  # 只生成SQL，不执行
        "query": {
            "from": {
                "table": {"name": "users"},
                "alias": "u"
            },
            "select": [
                {"expr": "u.id"},
                {"expr": "u.name"},
                {"expr": "COUNT(*)", "alias": "total"}
            ],
            "wheres": {
                "conjunction": "and",
                "conditions": [
                    {"field": "u.active", "operator": "eq", "value": True},
                    {"field": "u.created_at", "operator": "gte", "value": "2024-01-01"}
                ]
            },
            "group_by": ["u.id", "u.name"],
            "order_by": [
                {"expr": "total", "desc": True}
            ],
            "limit": 10
        }
    }
    
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.post(
                "http://localhost:8001/api/v1/query", 
                json=simple_query,
                headers={"Content-Type": "application/json"}
            )
            
            print(f"状态码: {response.status_code}")
            print(f"响应内容: {response.text}")
            
            if response.status_code == 200:
                result = response.json()
                print("✅ 查询构建成功!")
                if 'sql' in result:
                    print("生成的SQL:")
                    print(result['sql'])
            elif response.status_code == 401:
                print("⚠️  需要API密钥认证")
            else:
                print("❌ 查询失败")
                
        except Exception as e:
            print(f"❌ 请求异常: {e}")


async def test_with_mock_auth():
    """测试带模拟认证头的请求"""
    print("\n🔒 测试带认证头的请求")
    
    simple_query = {
        "dataSource": "mysql", 
        "dryRun": True,
        "query": {
            "from": {
                "table": {"name": "orders"},
                "alias": "o"
            },
            "select": [
                {"expr": "DATE(o.created_at)", "alias": "order_date"},
                {"expr": "COUNT(*)", "alias": "order_count"},
                {"expr": "SUM(o.amount)", "alias": "total_amount"}
            ],
            "wheres": {
                "conjunction": "and",
                "conditions": [
                    {"field": "o.status", "operator": "eq", "value": "'completed'"}
                ]
            },
            "group_by": ["DATE(o.created_at)"],
            "order_by": [
                {"expr": "order_date", "desc": True}
            ],
            "limit": 30
        }
    }
    
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.post(
                "http://localhost:8001/api/v1/query",
                json=simple_query,
                headers={
                    "Content-Type": "application/json",
                    "X-API-Key": "uqapi_qR3QihLh60Rb2HcdEHW5ULnbQI4ryESDNKVgVQqlVaRoqmMxWJZ1zdqc-Rg"  # 使用系统生成的测试API密钥
                }
            )
            
            print(f"状态码: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print("✅ 查询构建成功!")
                if 'sql' in result:
                    print("生成的SQL:")
                    print(result['sql'])
                if 'execution_time' in result:
                    print(f"构建耗时: {result['execution_time']:.3f}秒")
            else:
                print(f"响应内容: {response.text}")
                
        except Exception as e:
            print(f"❌ 请求异常: {e}")


async def main():
    print("🚀 开始简化查询测试\n")
    await test_simple_query()
    await test_with_mock_auth()
    print("\n🎉 测试完成!")


if __name__ == "__main__":
    asyncio.run(main())