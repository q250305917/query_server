#!/usr/bin/env python3
"""
最终正确格式的SQL测试 - 基于完整的API模型分析

这个测试使用了完全正确的API格式，应该能够成功构建复杂的SQL查询
"""

import httpx
import asyncio


async def test_simple_select():
    """测试简单SELECT查询 - 已验证成功"""
    print("🔍 测试简单SELECT查询")
    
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
                    "operator": "eq",
                    "value": True
                }
            },
            "pagination": {
                "limit": 5
            }
        }
    }
    
    await execute_test("简单SELECT查询", simple_query)


async def test_join_with_correct_format():
    """测试正确格式的连接查询"""
    print("\n🔗 测试连接查询（修正格式）")
    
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
                        "joinType": "left",
                        "source": {
                            "table": "orders",
                            "alias": "o"
                        },
                        "conditions": [
                            {
                                "leftField": "u.id",      # 修正：使用leftField
                                "rightField": "o.user_id", # 修正：使用rightField
                                "operator": "eq"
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
    
    await execute_test("连接查询（修正格式）", join_query)


async def test_multi_table_join():
    """测试多表连接"""
    print("\n🔄 测试多表连接")
    
    multi_join_query = {
        "data_source": "mysql",
        "dry_run": True,
        "query": {
            "select": {
                "fields": [
                    {"field": "u.name", "alias": "user_name"},
                    {"field": "p.name", "alias": "product_name"},
                    {"field": "SUM(oi.quantity * p.price)", "alias": "total_spent"}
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
                        "joinType": "inner",
                        "source": {
                            "table": "orders",
                            "alias": "o"
                        },
                        "conditions": [
                            {
                                "leftField": "u.id",
                                "rightField": "o.user_id",
                                "operator": "eq"
                            }
                        ]
                    },
                    {
                        "joinType": "inner",
                        "source": {
                            "table": "order_items",
                            "alias": "oi"
                        },
                        "conditions": [
                            {
                                "leftField": "o.id",
                                "rightField": "oi.order_id",
                                "operator": "eq"
                            }
                        ]
                    },
                    {
                        "joinType": "inner",
                        "source": {
                            "table": "products",
                            "alias": "p"
                        },
                        "conditions": [
                            {
                                "leftField": "oi.product_id",
                                "rightField": "p.id",
                                "operator": "eq"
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
                    {"field": "p.id"},
                    {"field": "p.name"}
                ]
            },
            "order_by": {
                "fields": [
                    {"field": "total_spent", "direction": "desc"}
                ]
            },
            "pagination": {
                "limit": 25
            }
        }
    }
    
    await execute_test("多表连接", multi_join_query)


async def test_aggregate_with_having():
    """测试带HAVING的聚合查询"""
    print("\n📊 测试带HAVING的聚合查询")
    
    having_query = {
        "data_source": "clickhouse",
        "dry_run": True,
        "query": {
            "select": {
                "fields": [
                    {"field": "customer_id"},
                    {"field": "COUNT(*)", "alias": "order_count"},
                    {"field": "SUM(amount)", "alias": "total_amount"},
                    {"field": "AVG(amount)", "alias": "avg_amount"}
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
            "having": {
                "conditions": [  # 直接的HavingCondition对象，不需要嵌套condition
                    {
                        "field": "COUNT(*)",
                        "operator": "gt",
                        "value": 3
                    },
                    {
                        "field": "SUM(amount)",
                        "operator": "gte",
                        "value": 1000.0
                    }
                ],
                "operator": "and"  # 逻辑操作符
            },
            "order_by": {
                "fields": [
                    {"field": "total_amount", "direction": "desc"},
                    {"field": "order_count", "direction": "desc"}
                ]
            },
            "pagination": {
                "limit": 20
            }
        }
    }
    
    await execute_test("带HAVING的聚合查询", having_query)


async def test_in_operator():
    """测试IN操作符"""
    print("\n📋 测试IN操作符")
    
    in_query = {
        "data_source": "postgresql",
        "dry_run": True,
        "query": {
            "select": {
                "fields": [
                    {"field": "id"},
                    {"field": "name"},
                    {"field": "status"}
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
                    "field": "u.status",
                    "operator": "in",
                    "value": ["active", "pending", "verified"]
                }
            },
            "order_by": {
                "fields": [
                    {"field": "u.name", "direction": "asc"}
                ]
            },
            "pagination": {
                "limit": 50
            }
        }
    }
    
    await execute_test("IN操作符查询", in_query)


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
                sql = result.get('sql', '未找到SQL字段')
                # 格式化SQL输出
                formatted_sql = sql.replace('\n', '\n    ')
                print(f"    {formatted_sql}")
                
                print(f"  方言: {result.get('dialect', 'unknown')}")
                if 'tables_referenced' in result:
                    print(f"  引用的表: {result['tables_referenced']}")
                if 'complexity' in result:
                    print(f"  查询复杂度: {result['complexity']}")
                print()
            else:
                print(f"  ❌ {test_name}失败")
                print(f"  响应内容: {response.text}")
                print()
                
        except Exception as e:
            print(f"  ❌ {test_name}请求异常: {e}")
            print()


async def main():
    """主测试函数"""
    print("🚀 开始最终SQL构建测试\n")
    print("=" * 80)
    print("这个测试验证Universal Query API的SQL构建引擎是否能够:")
    print("1. 处理简单和复杂的SELECT查询")
    print("2. 支持多表JOIN操作")
    print("3. 处理聚合函数和GROUP BY")
    print("4. 支持HAVING子句")
    print("5. 处理不同的WHERE条件操作符")
    print("=" * 80)
    print()
    
    await test_simple_select()
    await test_join_with_correct_format()
    await test_multi_table_join()
    await test_aggregate_with_having()
    await test_in_operator()
    
    print("=" * 80)
    print("🎉 最终SQL构建测试完成!")
    print("SQL构建引擎功能验证结果已显示在上方")
    print("成功的测试说明该引擎可以正确处理对应的SQL结构")


if __name__ == "__main__":
    asyncio.run(main())