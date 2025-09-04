#!/usr/bin/env python3
"""
修正格式的复杂SQL测试 - 使用正确的API格式

基于对API模型的分析，使用正确的枚举值和结构
"""

import json
import httpx
import asyncio


async def test_simple_select():
    """测试简单SELECT查询"""
    print("🔍 测试简单SELECT查询")
    
    # 简单SELECT：SELECT id, name, email FROM users u WHERE u.active = true LIMIT 5
    simple_query = {
        "data_source": "mysql",
        "dry_run": True,
        "query": {
            "select": {
                "fields": [
                    {"field": "id"},
                    {"field": "name"},
                    {"field": "email"}
                ]
            },
            "from": {
                "source": {
                    "table": "users",
                    "alias": "u"
                }
            },
            "where": {
                "condition": {
                    "field": "u.active",
                    "operator": "eq",  # 使用小写
                    "value": True
                }
            },
            "pagination": {
                "limit": 5
            }
        }
    }
    
    await execute_test("简单SELECT查询", simple_query)


async def test_aggregate_with_group_by():
    """测试聚合查询"""
    print("\n📊 测试聚合查询")
    
    # 聚合查询：SELECT customer_id, COUNT(*) as order_count, SUM(amount) as total
    # FROM orders WHERE status = 'completed' GROUP BY customer_id
    aggregate_query = {
        "data_source": "clickhouse", 
        "dry_run": True,
        "query": {
            "select": {
                "fields": [
                    {"field": "customer_id"},
                    {"field": "COUNT(*)", "alias": "order_count"},
                    {"field": "SUM(amount)", "alias": "total_amount"}
                ]
            },
            "from": {
                "source": {
                    "table": "orders",
                    "alias": "o"
                }
            },
            "where": {
                "condition": {
                    "field": "o.status",
                    "operator": "eq",
                    "value": "completed"
                }
            },
            "group_by": {
                "fields": [
                    {"field": "customer_id"}
                ]
            },
            "order_by": {
                "fields": [
                    {"field": "total_amount", "direction": "desc"},  # 使用小写
                    {"field": "order_count", "direction": "desc"}
                ]
            },
            "pagination": {
                "limit": 20
            }
        }
    }
    
    await execute_test("聚合查询", aggregate_query)


async def test_simple_join():
    """测试简单连接查询"""
    print("\n🔗 测试连接查询")
    
    # 连接查询：SELECT u.name, COUNT(o.id) as order_count
    # FROM users u LEFT JOIN orders o ON u.id = o.user_id
    # WHERE u.active = true GROUP BY u.id, u.name
    join_query = {
        "data_source": "postgresql",
        "dry_run": True,
        "query": {
            "select": {
                "fields": [
                    {"field": "u.name", "alias": "user_name"},
                    {"field": "u.email"},
                    {"field": "COUNT(o.id)", "alias": "order_count"}
                ]
            },
            "from": {
                "source": {
                    "table": "users",
                    "alias": "u"
                }
            },
            "joins": {
                "joins": [
                    {
                        "joinType": "left",  # 修正字段名
                        "source": {
                            "table": "orders",
                            "alias": "o"
                        },
                        "conditions": [  # 修正结构
                            {
                                "field": "u.id",
                                "operator": "eq",
                                "value": "o.user_id"
                            }
                        ]
                    }
                ]
            },
            "where": {
                "condition": {
                    "field": "u.active",
                    "operator": "eq",
                    "value": True
                }
            },
            "group_by": {
                "fields": [
                    {"field": "u.id"},
                    {"field": "u.name"},
                    {"field": "u.email"}
                ]
            },
            "order_by": {
                "fields": [
                    {"field": "order_count", "direction": "desc"}
                ]
            },
            "pagination": {
                "limit": 15
            }
        }
    }
    
    await execute_test("连接查询", join_query)


async def test_complex_where():
    """测试复杂WHERE条件"""
    print("\n🔍 测试复杂WHERE条件")
    
    # WHERE条件：WHERE (u.active = true AND u.created_at > '2023-01-01') OR u.admin = true
    complex_where_query = {
        "data_source": "mysql",
        "dry_run": True,
        "query": {
            "select": {
                "fields": [
                    {"field": "u.id"},
                    {"field": "u.name"},
                    {"field": "u.admin"}
                ]
            },
            "from": {
                "source": {
                    "table": "users",
                    "alias": "u"
                }
            },
            "where": {
                "conditions": [  # 使用条件组
                    {
                        "operator": "or",
                        "conditions": [
                            {
                                "condition": {
                                    "field": "u.active",
                                    "operator": "eq",
                                    "value": True
                                }
                            },
                            {
                                "condition": {
                                    "field": "u.admin",
                                    "operator": "eq", 
                                    "value": True
                                }
                            }
                        ]
                    }
                ]
            },
            "order_by": {
                "fields": [
                    {"field": "u.name", "direction": "asc"}
                ]
            },
            "pagination": {
                "limit": 10
            }
        }
    }
    
    await execute_test("复杂WHERE条件", complex_where_query)


async def execute_test(test_name: str, query_data: dict):
    """执行单个测试"""
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            response = await client.post(
                "http://localhost:8001/api/v1/query-no-auth", 
                json=query_data,
                headers={"Content-Type": "application/json"}
            )
            
            print(f"  状态码: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print(f"  ✅ {test_name}成功!")
                print(f"  生成的SQL:")
                print(f"  {result.get('sql', '未找到SQL字段')}")
                print(f"  方言: {result.get('dialect', 'unknown')}")
                if 'tables_referenced' in result:
                    print(f"  引用的表: {result['tables_referenced']}")
                if 'complexity' in result:
                    print(f"  查询复杂度: {result['complexity']}")
                print()
            else:
                print(f"  ❌ {test_name}失败")
                print(f"  响应内容: {response.text}")
                # 如果是验证错误，尝试解析并显示主要错误信息
                try:
                    error_data = response.json()
                    if 'detail' in error_data and isinstance(error_data['detail'], list):
                        print(f"  主要验证错误:")
                        for error in error_data['detail'][:3]:  # 只显示前3个错误
                            loc = " -> ".join(str(x) for x in error.get('loc', []))
                            msg = error.get('msg', '')
                            print(f"    {loc}: {msg}")
                except:
                    pass
                print()
                
        except Exception as e:
            print(f"  ❌ {test_name}请求异常: {e}")
            print()


async def main():
    """主测试函数"""
    print("🚀 开始修正格式的SQL构建测试\n")
    print("=" * 60)
    
    # 按复杂度递增执行测试
    await test_simple_select()
    await test_aggregate_with_group_by()
    await test_simple_join()
    await test_complex_where()
    
    print("=" * 60)
    print("🎉 修正格式的SQL测试完成!")
    print("通过这些测试可以验证SQL构建引擎对正确API格式的支持")


if __name__ == "__main__":
    asyncio.run(main())