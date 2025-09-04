#!/usr/bin/env python3
"""
无认证简化测试 - 验证SQL构建功能
"""

import json
import httpx
import asyncio


async def test_basic_query():
    """测试最基础的查询构建"""
    print("🔍 测试基础查询构建（无认证）")
    
    # 最简单的SELECT查询
    basic_query = {
        "dataSource": "mysql",
        "dryRun": True,  # 只生成SQL，不执行
        "query": {
            "from": {
                "table": {"name": "users"},
                "alias": "u"
            },
            "select": [
                {"expr": "u.id"},
                {"expr": "u.name"},
                {"expr": "u.email"}
            ],
            "wheres": {
                "conjunction": "and",
                "conditions": [
                    {"field": "u.active", "operator": "eq", "value": True}
                ]
            },
            "limit": 5
        }
    }
    
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            response = await client.post(
                "http://localhost:8001/api/v1/query-no-auth", 
                json=basic_query,
                headers={"Content-Type": "application/json"}
            )
            
            print(f"状态码: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print("✅ 查询构建成功!")
                print(f"生成的SQL:\n{result.get('sql', '未找到SQL字段')}")
                if 'execution_time' in result:
                    print(f"构建耗时: {result['execution_time']:.3f}秒")
            else:
                print("❌ 查询失败")
                print(f"响应内容: {response.text}")
                
        except Exception as e:
            print(f"❌ 请求异常: {e}")


async def test_complex_query():
    """测试复杂查询构建（带聚合和排序）"""
    print("\n📊 测试复杂查询构建")
    
    complex_query = {
        "dataSource": "clickhouse",
        "dryRun": True,
        "query": {
            "from": {
                "table": {"name": "orders"},
                "alias": "o"
            },
            "select": [
                {"expr": "o.customer_id"},
                {"expr": "COUNT(*)", "alias": "order_count"},
                {"expr": "SUM(o.total_amount)", "alias": "total_spent"},
                {"expr": "AVG(o.total_amount)", "alias": "avg_order_value"},
                {"expr": "MAX(o.created_at)", "alias": "last_order_date"}
            ],
            "wheres": {
                "conjunction": "and",
                "conditions": [
                    {"field": "o.status", "operator": "eq", "value": "'completed'"},
                    {"field": "o.created_at", "operator": "gte", "value": "'2024-01-01'"}
                ]
            },
            "group_by": ["o.customer_id"],
            "having": {
                "conjunction": "and",
                "conditions": [
                    {"field": "COUNT(*)", "operator": "gte", "value": 3},
                    {"field": "SUM(o.total_amount)", "operator": "gt", "value": 1000}
                ]
            },
            "order_by": [
                {"expr": "total_spent", "desc": True},
                {"expr": "order_count", "desc": True}
            ],
            "limit": 20
        }
    }
    
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            response = await client.post(
                "http://localhost:8001/api/v1/query-no-auth", 
                json=complex_query,
                headers={"Content-Type": "application/json"}
            )
            
            print(f"状态码: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print("✅ 复杂查询构建成功!")
                print(f"生成的SQL:\n{result.get('sql', '未找到SQL字段')}")
                if 'execution_time' in result:
                    print(f"构建耗时: {result['execution_time']:.3f}秒")
            else:
                print("❌ 复杂查询失败")
                print(f"响应内容: {response.text}")
                
        except Exception as e:
            print(f"❌ 请求异常: {e}")


async def test_join_query():
    """测试连接查询构建"""
    print("\n🔗 测试连接查询构建")
    
    join_query = {
        "dataSource": "postgresql",
        "dryRun": True,
        "query": {
            "from": {
                "table": {"name": "users"},
                "alias": "u"
            },
            "joins": [
                {
                    "type": "left",
                    "table": {"name": "orders"},
                    "alias": "o",
                    "on": {
                        "conjunction": "and",
                        "conditions": [
                            {"field": "u.id", "operator": "eq", "value": "o.user_id"}
                        ]
                    }
                },
                {
                    "type": "inner",
                    "table": {"name": "products"},
                    "alias": "p",
                    "on": {
                        "conjunction": "and",
                        "conditions": [
                            {"field": "o.product_id", "operator": "eq", "value": "p.id"}
                        ]
                    }
                }
            ],
            "select": [
                {"expr": "u.name", "alias": "user_name"},
                {"expr": "u.email"},
                {"expr": "COUNT(o.id)", "alias": "order_count"},
                {"expr": "COUNT(DISTINCT p.category)", "alias": "categories_purchased"}
            ],
            "wheres": {
                "conjunction": "and",
                "conditions": [
                    {"field": "u.active", "operator": "eq", "value": True},
                    {"field": "p.price", "operator": "gt", "value": 50}
                ]
            },
            "group_by": ["u.id", "u.name", "u.email"],
            "order_by": [
                {"expr": "order_count", "desc": True}
            ],
            "limit": 15
        }
    }
    
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            response = await client.post(
                "http://localhost:8001/api/v1/query-no-auth", 
                json=join_query,
                headers={"Content-Type": "application/json"}
            )
            
            print(f"状态码: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print("✅ 连接查询构建成功!")
                print(f"生成的SQL:\n{result.get('sql', '未找到SQL字段')}")
                if 'execution_time' in result:
                    print(f"构建耗时: {result['execution_time']:.3f}秒")
            else:
                print("❌ 连接查询失败")
                print(f"响应内容: {response.text}")
                
        except Exception as e:
            print(f"❌ 请求异常: {e}")


async def main():
    """主测试函数"""
    print("🚀 开始无认证SQL构建测试\n")
    
    # 依次测试三种查询类型
    await test_basic_query()
    await test_complex_query()
    await test_join_query()
    
    print("\n🎉 测试完成!")
    print("如果所有测试通过，说明SQL构建功能正常工作")


if __name__ == "__main__":
    asyncio.run(main())