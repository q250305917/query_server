#!/usr/bin/env python3
"""
优化JOIN结构的SQL测试
使用更简洁的 joins: [] 格式，而不是 joins: {joins: []}
"""

import httpx
import asyncio


async def test_optimized_single_join():
    """测试优化后的单表连接"""
    print("🔗 测试优化的单表连接")
    
    # 优化后的JOIN结构：直接使用 joins: []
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
            "joins": [  # 优化：直接使用数组，而不是 {joins: []}
                {
                    "joinType": "left",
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
                }
            ],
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
    
    await execute_test("优化的单表连接", join_query)


async def test_optimized_multi_join():
    """测试优化后的多表连接"""
    print("\n🔄 测试优化的多表连接")
    
    # 优化后的多表JOIN：users -> orders -> order_items -> products
    multi_join_query = {
        "data_source": "mysql",
        "dry_run": True,
        "query": {
            "select": {
                "fields": [
                    {"field": "u.name", "alias": "user_name"},
                    {"field": "p.name", "alias": "product_name"},
                    {"field": "SUM(oi.quantity * p.price)", "alias": "total_spent"},
                    {"field": "COUNT(DISTINCT o.id)", "alias": "order_count"}
                ]
            },
            "from": {
                "source": {
                    "table": "users",
                    "alias": "u"
                }
            },
            "joins": [  # 优化：直接数组结构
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
            ],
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
                    {"field": "total_spent", "direction": "desc"},
                    {"field": "user_name", "direction": "asc"}
                ]
            },
            "pagination": {
                "limit": 25
            }
        }
    }
    
    await execute_test("优化的多表连接", multi_join_query)


async def test_mixed_join_types():
    """测试混合连接类型"""
    print("\n🔀 测试混合连接类型")
    
    # 混合JOIN：INNER JOIN + LEFT JOIN
    mixed_join_query = {
        "data_source": "clickhouse",
        "dry_run": True,
        "query": {
            "select": {
                "fields": [
                    {"field": "c.name", "alias": "customer_name"},
                    {"field": "c.email"},
                    {"field": "o.total_amount"},
                    {"field": "p.payment_method"},
                    {"field": "p.payment_status"}
                ]
            },
            "from": {
                "source": {
                    "table": "customers",
                    "alias": "c"
                }
            },
            "joins": [  # 优化：清晰的数组结构
                {
                    "joinType": "inner",  # 内连接：只要有订单的客户
                    "source": {
                        "table": "orders",
                        "alias": "o"
                    },
                    "conditions": [
                        {
                            "leftField": "c.id",
                            "rightField": "o.customer_id",
                            "operator": "eq"
                        }
                    ]
                },
                {
                    "joinType": "left",   # 左连接：可能没有支付信息
                    "source": {
                        "table": "payments",
                        "alias": "p"
                    },
                    "conditions": [
                        {
                            "leftField": "o.id",
                            "rightField": "p.order_id",
                            "operator": "eq"
                        }
                    ]
                }
            ],
            "where": {
                "condition": {
                    "field": "o.status",
                    "operator": "in",
                    "value": ["completed", "pending"]
                }
            },
            "order_by": {
                "fields": [
                    {"field": "o.total_amount", "direction": "desc"},
                    {"field": "c.name", "direction": "asc"}
                ]
            },
            "pagination": {
                "limit": 50
            }
        }
    }
    
    await execute_test("混合连接类型", mixed_join_query)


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
                if sql != '未找到SQL字段':
                    # 格式化SQL输出，让JOIN更清晰
                    formatted_sql = sql.replace('JOIN', '\n    JOIN').replace('FROM', '\n  FROM').replace('WHERE', '\n  WHERE').replace('GROUP BY', '\n  GROUP BY').replace('ORDER BY', '\n  ORDER BY')
                    print(f"  {formatted_sql}")
                else:
                    print(f"  {sql}")
                
                print(f"  方言: {result.get('dialect', 'unknown')}")
                if 'tables_referenced' in result:
                    print(f"  引用的表: {result['tables_referenced']}")
                if 'complexity' in result:
                    print(f"  查询复杂度: {result['complexity']}")
                print()
            else:
                print(f"  ❌ {test_name}失败")
                print(f"  状态码: {response.status_code}")
                if response.status_code == 422:
                    try:
                        error_data = response.json()
                        if 'detail' in error_data:
                            print(f"  验证错误（前3个）:")
                            for i, error in enumerate(error_data['detail'][:3]):
                                loc = " -> ".join(str(x) for x in error.get('loc', []))
                                msg = error.get('msg', '')
                                print(f"    {i+1}. {loc}: {msg}")
                    except:
                        print(f"  响应内容: {response.text}")
                else:
                    print(f"  响应内容: {response.text}")
                print()
                
        except Exception as e:
            print(f"  ❌ {test_name}请求异常: {e}")
            print()


async def main():
    """主测试函数"""
    print("🚀 开始优化JOIN结构测试\n")
    print("=" * 80)
    print("测试目标: 验证优化后的JOIN结构 joins: [] 而不是 joins: {joins: []}")
    print("优势:")
    print("  1. 更简洁的JSON结构")
    print("  2. 减少嵌套层级")
    print("  3. 更直观的数组表示")
    print("=" * 80)
    print()
    
    await test_optimized_single_join()
    await test_optimized_multi_join()
    await test_mixed_join_types()
    
    print("=" * 80)
    print("🎉 JOIN结构优化测试完成!")
    print("如果测试成功，说明优化后的 joins: [] 结构可以正常工作")
    print("这证明了API设计可以进一步简化和优化")


if __name__ == "__main__":
    asyncio.run(main())