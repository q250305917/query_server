#!/usr/bin/env python3
"""
快速测试复杂查询的简单脚本
"""

import json
import requests

def test_simple_complex_query():
    """测试一个相对简单但包含多个复杂特性的查询"""
    
    # 构建一个包含多种复杂特性的查询
    complex_query = {
        "query": {
            # SELECT - 包含聚合函数、CASE表达式、窗口函数
            "select": {
                "fields": [
                    {"field": "u.id", "alias": "user_id"},
                    {"field": "u.name", "alias": "user_name"},
                    {"field": "r.name", "alias": "region_name"},
                    
                    # 聚合函数
                    {"function": "count", "field": "o.id", "alias": "order_count"},
                    {"function": "sum", "field": "o.total_amount", "alias": "total_spent"},
                    {"function": "avg", "field": "o.total_amount", "alias": "avg_order_value"},
                    
                    # CASE表达式
                    {
                        "expression": "CASE WHEN COUNT(o.id) >= 10 THEN 'high_value' WHEN COUNT(o.id) >= 5 THEN 'medium_value' ELSE 'low_value' END",
                        "alias": "customer_tier"
                    },
                    
                    # 窗口函数
                    {
                        "window_function": {
                            "function": "rank",
                            "over": {
                                "partition_by": ["r.id"],
                                "order_by": [{"field": "SUM(o.total_amount)", "direction": "desc"}]
                            }
                        },
                        "alias": "rank_in_region"
                    }
                ]
            },
            
            # FROM主表
            "from": {
                "source": {"table": "users", "alias": "u"}
            },
            
            # JOIN - 多表关联
            "joins": [
                {
                    "join_type": "left",
                    "source": {"table": "regions", "alias": "r"},
                    "conditions": [
                        {"left_field": "u.region_id", "right_field": "r.id"}
                    ]
                },
                {
                    "join_type": "left", 
                    "source": {"table": "orders", "alias": "o"},
                    "conditions": [
                        {"left_field": "u.id", "right_field": "o.user_id"}
                    ],
                    "additional_conditions": [
                        {"field": "o.status", "operator": "eq", "value": "completed"}
                    ]
                }
            ],
            
            # WHERE - 复杂嵌套条件
            "where": {
                "condition": {
                    "operator": "and",
                    "conditions": [
                        # 用户状态筛选
                        {"field": "u.status", "operator": "eq", "value": "active"},
                        
                        # 复杂的OR条件组合
                        {
                            "operator": "or",
                            "conditions": [
                                # 最近有订单的用户
                                {
                                    "operator": "and",
                                    "conditions": [
                                        {"field": "o.created_at", "operator": "gte", "value": "2024-01-01"},
                                        {"field": "o.total_amount", "operator": "gt", "value": 50.0}
                                    ]
                                },
                                # VIP用户（即使没有最近订单）
                                {"field": "u.user_type", "operator": "eq", "value": "vip"}
                            ]
                        },
                        
                        # NOT条件 - 排除测试用户
                        {
                            "operator": "not",
                            "conditions": [
                                {
                                    "operator": "or",
                                    "conditions": [
                                        {"field": "u.email", "operator": "like", "value": "%test%"},
                                        {"field": "u.is_test_user", "operator": "eq", "value": true}
                                    ]
                                }
                            ]
                        }
                    ]
                }
            },
            
            # GROUP BY
            "group_by": {
                "fields": [
                    {"field": "u.id"},
                    {"field": "u.name"},
                    {"field": "r.id"},
                    {"field": "r.name"}
                ]
            },
            
            # HAVING - 聚合结果筛选
            "having": {
                "condition": {
                    "operator": "or",
                    "conditions": [
                        # 高价值客户：总消费超过1000
                        {"field": "SUM(o.total_amount)", "operator": "gte", "value": 1000.0},
                        
                        # 或者活跃客户：订单数超过5
                        {
                            "operator": "and",
                            "conditions": [
                                {"field": "COUNT(o.id)", "operator": "gte", "value": 5},
                                {"field": "AVG(o.total_amount)", "operator": "gte", "value": 100.0}
                            ]
                        }
                    ]
                }
            },
            
            # ORDER BY - 多重排序
            "order_by": {
                "fields": [
                    {"field": "SUM(o.total_amount)", "direction": "desc", "nulls": "last"},
                    {"field": "COUNT(o.id)", "direction": "desc"},
                    {"field": "u.name", "direction": "asc"}
                ]
            },
            
            # 分页
            "pagination": {
                "limit": 20,
                "offset": 0
            }
        },
        
        # 请求配置
        "data_source": "mysql_main",
        "dry_run": True,  # 先用dry_run模式测试
        "timeout_seconds": 60,
        "parameters": {
            "min_order_amount": 50.0,
            "start_date": "2024-01-01"
        }
    }
    
    return complex_query


def send_test_request(query_data, description="测试查询"):
    """发送测试请求"""
    api_url = "http://localhost:8001/api/v1/query"
    
    try:
        print(f"\n🚀 {description}")
        print("-" * 50)
        
        # 显示查询特征
        query = query_data.get('query', {})
        features = []
        
        if query.get('joins'):
            features.append(f"JOIN({len(query['joins'])}张表)")
        if query.get('where'):
            features.append("复杂WHERE条件")
        if query.get('group_by'):
            features.append("GROUP BY")
        if query.get('having'):
            features.append("HAVING")
        
        # 检查窗口函数
        select_fields = query.get('select', {}).get('fields', [])
        has_window = any('window_function' in field for field in select_fields if isinstance(field, dict))
        if has_window:
            features.append("窗口函数")
        
        # 检查聚合函数
        has_agg = any('function' in field for field in select_fields if isinstance(field, dict))
        if has_agg:
            features.append("聚合函数")
        
        print(f"📊 查询特征: {', '.join(features)}")
        print(f"🎯 数据源: {query_data.get('data_source')}")
        print(f"🔧 Dry Run: {query_data.get('dry_run', False)}")
        
        # 发送请求
        headers = {'Content-Type': 'application/json'}
        response = requests.post(api_url, json=query_data, headers=headers, timeout=30)
        
        print(f"📈 响应状态: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ 请求成功")
            
            if result.get('success') and result.get('data'):
                data = result['data']
                
                if 'sql' in data:  # dry_run模式
                    print(f"🔧 生成的SQL:")
                    print(f"   {data['sql'][:200]}{'...' if len(data['sql']) > 200 else ''}")
                    if data.get('parameters'):
                        print(f"🔧 参数: {data['parameters']}")
                
                if 'rows' in data:  # 实际执行模式
                    print(f"📊 返回行数: {len(data['rows'])}")
                    print(f"📊 列数: {len(data.get('columns', []))}")
            
            return True
            
        else:
            print(f"❌ 请求失败")
            try:
                error_data = response.json()
                if error_data.get('error'):
                    print(f"错误信息: {error_data['error'].get('message', '未知错误')}")
            except:
                print(f"响应内容: {response.text[:200]}")
            
            return False
            
    except requests.exceptions.ConnectionError:
        print("🔌 连接失败 - 请确保API服务在http://localhost:8001上运行")
        return False
    except Exception as e:
        print(f"💥 异常: {str(e)}")
        return False


def main():
    """主测试函数"""
    print("🎯 快速复杂查询测试")
    print("=" * 60)
    
    # 测试1: 复杂多表关联查询
    query1 = test_simple_complex_query()
    success1 = send_test_request(query1, "多表关联 + 复杂WHERE + 聚合 + 窗口函数")
    
    # 测试2: 修改为实际执行模式
    if success1:
        query2 = query1.copy()
        query2['dry_run'] = False
        success2 = send_test_request(query2, "相同查询 - 实际执行模式")
    
    # 测试3: 简化版本 - 如果复杂版本失败
    if not success1:
        print(f"\n🔄 尝试简化版本查询...")
        simple_query = {
            "query": {
                "select": {
                    "fields": [
                        {"field": "u.id"},
                        {"field": "u.name"},
                        {"function": "count", "field": "o.id", "alias": "order_count"}
                    ]
                },
                "from": {"source": {"table": "users", "alias": "u"}},
                "joins": [
                    {
                        "join_type": "left",
                        "source": {"table": "orders", "alias": "o"},
                        "conditions": [{"left_field": "u.id", "right_field": "o.user_id"}]
                    }
                ],
                "where": {
                    "condition": {"field": "u.status", "operator": "eq", "value": "active"}
                },
                "group_by": {
                    "fields": [{"field": "u.id"}, {"field": "u.name"}]
                },
                "pagination": {"limit": 10}
            },
            "data_source": "mysql_main", 
            "dry_run": True
        }
        
        send_test_request(simple_query, "简化版本查询")
    
    print(f"\n✨ 测试完成")
    print("如果需要测试更多复杂查询，请查看 complex_json_examples.json 文件")


if __name__ == "__main__":
    main()