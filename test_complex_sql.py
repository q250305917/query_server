#!/usr/bin/env python3
"""
复杂SQL构建测试 - 使用正确的API模型格式

这个测试基于正确的QueryObject结构，构建复杂的SQL查询，包括：
1. 基本SELECT查询
2. 带JOIN的查询  
3. 带聚合函数的GROUP BY查询
4. 带HAVING子句的查询
5. 带CTE的复杂查询
"""

import json
import httpx
import asyncio


async def test_basic_select():
    """测试基本SELECT查询"""
    print("🔍 测试基本SELECT查询")
    
    # 基本查询：SELECT id, name, email FROM users u WHERE u.active = true LIMIT 5
    basic_query = {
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
                    "operator": "EQ",
                    "value": True
                }
            },
            "pagination": {
                "limit": 5
            }
        }
    }
    
    await execute_test("基本SELECT查询", basic_query)


async def test_aggregate_query():
    """测试聚合查询"""
    print("\n📊 测试聚合查询")
    
    # 聚合查询：SELECT customer_id, COUNT(*) as order_count, SUM(amount) as total_amount
    # FROM orders o WHERE o.status = 'completed' GROUP BY customer_id HAVING COUNT(*) > 3
    aggregate_query = {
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
                    "operator": "EQ",
                    "value": "completed"
                }
            },
            "group_by": {
                "fields": [
                    {"field": "customer_id"}
                ]
            },
            "having": {
                "condition": {
                    "field": "COUNT(*)",
                    "operator": "GT",
                    "value": 3
                }
            },
            "order_by": {
                "fields": [
                    {"field": "total_amount", "direction": "DESC"},
                    {"field": "order_count", "direction": "DESC"}
                ]
            },
            "pagination": {
                "limit": 20
            }
        }
    }
    
    await execute_test("聚合查询", aggregate_query)


async def test_join_query():
    """测试连接查询"""
    print("\n🔗 测试连接查询")
    
    # 连接查询：SELECT u.name, u.email, COUNT(o.id) as order_count
    # FROM users u LEFT JOIN orders o ON u.id = o.user_id
    # WHERE u.active = true GROUP BY u.id, u.name, u.email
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
                        "type": "LEFT",
                        "source": {
                            "table": "orders",
                            "alias": "o"
                        },
                        "on": {
                            "condition": {
                                "field": "u.id",
                                "operator": "EQ",
                                "value": "o.user_id"
                            }
                        }
                    }
                ]
            },
            "where": {
                "condition": {
                    "field": "u.active",
                    "operator": "EQ", 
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
                    {"field": "order_count", "direction": "DESC"}
                ]
            },
            "pagination": {
                "limit": 15
            }
        }
    }
    
    await execute_test("连接查询", join_query)


async def test_multi_join_query():
    """测试多表连接查询"""
    print("\n🔄 测试多表连接查询")
    
    # 复杂连接：SELECT u.name, p.name as product_name, SUM(oi.quantity * p.price) as total_spent
    # FROM users u 
    # INNER JOIN orders o ON u.id = o.user_id
    # INNER JOIN order_items oi ON o.id = oi.order_id
    # INNER JOIN products p ON oi.product_id = p.id
    # WHERE u.active = true AND o.status = 'completed'
    # GROUP BY u.id, u.name, p.id, p.name
    multi_join_query = {
        "data_source": "mysql",
        "dry_run": True,
        "query": {
            "select": {
                "fields": [
                    {"field": "u.name", "alias": "user_name"},
                    {"field": "p.name", "alias": "product_name"},
                    {"field": "SUM(oi.quantity * p.price)", "alias": "total_spent"},
                    {"field": "COUNT(oi.id)", "alias": "order_items_count"}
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
                        "type": "INNER",
                        "source": {
                            "table": "orders",
                            "alias": "o"
                        },
                        "on": {
                            "condition": {
                                "field": "u.id",
                                "operator": "EQ",
                                "value": "o.user_id"
                            }
                        }
                    },
                    {
                        "type": "INNER",
                        "source": {
                            "table": "order_items",
                            "alias": "oi"
                        },
                        "on": {
                            "condition": {
                                "field": "o.id",
                                "operator": "EQ",
                                "value": "oi.order_id"
                            }
                        }
                    },
                    {
                        "type": "INNER",
                        "source": {
                            "table": "products",
                            "alias": "p"
                        },
                        "on": {
                            "condition": {
                                "field": "oi.product_id",
                                "operator": "EQ",
                                "value": "p.id"
                            }
                        }
                    }
                ]
            },
            "where": {
                "group": {
                    "operator": "AND",
                    "conditions": [
                        {
                            "condition": {
                                "field": "u.active",
                                "operator": "EQ",
                                "value": True
                            }
                        },
                        {
                            "condition": {
                                "field": "o.status",
                                "operator": "EQ",
                                "value": "completed"
                            }
                        }
                    ]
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
            "having": {
                "condition": {
                    "field": "SUM(oi.quantity * p.price)",
                    "operator": "GT",
                    "value": 100.0
                }
            },
            "order_by": {
                "fields": [
                    {"field": "total_spent", "direction": "DESC"},
                    {"field": "user_name", "direction": "ASC"}
                ]
            },
            "pagination": {
                "limit": 25
            }
        }
    }
    
    await execute_test("多表连接查询", multi_join_query)


async def test_cte_query():
    """测试CTE查询"""
    print("\n🏗️ 测试CTE查询")
    
    # CTE查询：WITH monthly_sales AS (
    #   SELECT DATE_FORMAT(order_date, '%Y-%m') as month, SUM(amount) as monthly_revenue
    #   FROM orders WHERE status = 'completed' GROUP BY DATE_FORMAT(order_date, '%Y-%m')
    # )
    # SELECT month, monthly_revenue, 
    #        LAG(monthly_revenue) OVER (ORDER BY month) as prev_month_revenue
    # FROM monthly_sales ORDER BY month DESC
    cte_query = {
        "data_source": "clickhouse",
        "dry_run": True,
        "query": {
            "with_clause": {
                "ctes": [
                    {
                        "name": "monthly_sales",
                        "query": {
                            "select": {
                                "fields": [
                                    {"field": "toStartOfMonth(order_date)", "alias": "month"},
                                    {"field": "SUM(amount)", "alias": "monthly_revenue"}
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
                                    "operator": "EQ",
                                    "value": "completed"
                                }
                            },
                            "group_by": {
                                "fields": [
                                    {"field": "toStartOfMonth(order_date)"}
                                ]
                            }
                        }
                    }
                ]
            },
            "select": {
                "fields": [
                    {"field": "month"},
                    {"field": "monthly_revenue"},
                    {"field": "LAG(monthly_revenue) OVER (ORDER BY month)", "alias": "prev_month_revenue"},
                    {"field": "(monthly_revenue - LAG(monthly_revenue) OVER (ORDER BY month))", "alias": "month_over_month_change"}
                ]
            },
            "from": {
                "source": {
                    "cte": "monthly_sales",
                    "alias": "ms"
                }
            },
            "order_by": {
                "fields": [
                    {"field": "month", "direction": "DESC"}
                ]
            },
            "pagination": {
                "limit": 12
            }
        }
    }
    
    await execute_test("CTE查询", cte_query)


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
            else:
                print(f"  ❌ {test_name}失败")
                print(f"  响应内容: {response.text}")
                
        except Exception as e:
            print(f"  ❌ {test_name}请求异常: {e}")


async def main():
    """主测试函数"""
    print("🚀 开始复杂SQL构建测试\n")
    print("=" * 60)
    
    # 按复杂度递增的顺序执行测试
    await test_basic_select()
    await test_aggregate_query() 
    await test_join_query()
    await test_multi_join_query()
    await test_cte_query()
    
    print("\n" + "=" * 60)
    print("🎉 所有复杂SQL测试完成!")
    print("如果所有测试通过，说明SQL构建引擎可以处理复杂的查询结构")


if __name__ == "__main__":
    asyncio.run(main())