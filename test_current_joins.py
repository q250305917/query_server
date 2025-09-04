#!/usr/bin/env python3
"""
验证当前JOIN结构的测试
确认 joins: {joins: [...]} 嵌套结构是否能正常工作
"""

import httpx
import asyncio


async def test_current_join_structure():
    """测试当前的嵌套JOIN结构"""
    print("🔗 测试当前的嵌套JOIN结构")
    
    # 当前的JOIN结构：joins: {joins: [...]}
    join_query = {
        "data_source": "mysql",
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
            "joins": {  # 当前结构：对象包含joins数组
                "joins": [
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
                "limit": 10
            }
        }
    }
    
    await execute_test("当前嵌套JOIN结构", join_query)


async def test_complex_nested_joins():
    """测试复杂的嵌套JOIN结构"""
    print("\n🔄 测试复杂的嵌套JOIN结构")
    
    # 复杂的多表JOIN：users -> orders -> order_items -> products
    complex_query = {
        "data_source": "postgresql",
        "dry_run": True,
        "query": {
            "select": {
                "fields": [
                    {"field": "u.name", "alias": "customer_name"},
                    {"field": "p.name", "alias": "product_name"},
                    {"field": "p.category"},
                    {"field": "oi.quantity"},
                    {"field": "oi.price"},
                    {"field": "oi.quantity * oi.price", "alias": "item_total"}
                ]
            },
            "from": {
                "source": {
                    "table": "users",
                    "alias": "u"
                }
            },
            "joins": {  # 当前嵌套结构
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
                    "field": "o.status",
                    "operator": "eq",
                    "value": "completed"
                }
            },
            "order_by": {
                "fields": [
                    {"field": "customer_name", "direction": "asc"},
                    {"field": "product_name", "direction": "asc"}
                ]
            },
            "pagination": {
                "limit": 20
            }
        }
    }
    
    await execute_test("复杂嵌套JOIN结构", complex_query)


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
                    # 美化SQL输出
                    formatted_sql = sql.replace(' JOIN ', '\n    JOIN ').replace(' WHERE ', '\n  WHERE ').replace(' GROUP BY ', '\n  GROUP BY ').replace(' ORDER BY ', '\n  ORDER BY ')
                    print(f"    {formatted_sql}")
                else:
                    print(f"    {sql}")
                
                print(f"  数据源: {result.get('dialect', 'unknown')}")
                if 'tables_referenced' in result:
                    print(f"  引用的表: {result['tables_referenced']}")
                if 'complexity' in result:
                    print(f"  查询复杂度: {result['complexity']}")
                print()
            else:
                print(f"  ❌ {test_name}失败")
                if response.status_code == 422:
                    try:
                        error_data = response.json()
                        print(f"  验证错误:")
                        for i, error in enumerate(error_data.get('detail', [])[:2]):
                            loc = " -> ".join(str(x) for x in error.get('loc', []))
                            msg = error.get('msg', '')
                            print(f"    {i+1}. {loc}: {msg}")
                    except:
                        print(f"  响应: {response.text}")
                else:
                    print(f"  响应: {response.text}")
                print()
                
        except Exception as e:
            print(f"  ❌ {test_name}请求异常: {e}")
            print()


async def main():
    """主测试函数"""
    print("🚀 验证当前JOIN结构\n")
    print("=" * 70)
    print("目标: 确认当前 joins: {joins: [...]} 结构是否能正常工作")
    print("虽然结构看起来有点冗余，但如果这是API的设计，我们需要遵循")
    print("=" * 70)
    print()
    
    await test_current_join_structure()
    await test_complex_nested_joins()
    
    print("=" * 70)
    print("🎉 当前JOIN结构验证完成!")
    print("如果成功，说明虽然嵌套但这确实是正确的API格式")


if __name__ == "__main__":
    asyncio.run(main())