#!/usr/bin/env python3
"""
复杂查询测试用例
用于验证多表关联、条件组合、分组聚合等功能的完整性

包含以下复杂查询场景：
1. 多表LEFT/INNER/RIGHT JOIN查询
2. 深度嵌套WHERE条件(AND/OR/NOT组合)
3. 聚合函数配合GROUP BY和HAVING子句
4. 窗口函数和排序
5. CTE (Common Table Expressions) 
6. 子查询和EXISTS条件
7. 分页和排序组合
8. 参数化查询
"""

import json
from typing import Dict, Any
import requests
from datetime import datetime, date

# API配置
API_BASE_URL = "http://localhost:8001"
API_ENDPOINT = f"{API_BASE_URL}/api/v1/query"

# 测试用例集合
COMPLEX_TEST_CASES = []


def create_complex_ecommerce_analytics_query() -> Dict[str, Any]:
    """
    创建复杂的电商分析查询
    
    业务场景：分析不同地区、不同时期的用户购买行为，包括：
    - 用户信息 (users表)
    - 订单信息 (orders表)  
    - 订单明细 (order_items表)
    - 产品信息 (products表)
    - 分类信息 (categories表)
    - 地区信息 (regions表)
    """
    
    return {
        "query": {
            # CTE定义：计算用户生命周期价值
            "with_clause": {
                "ctes": [
                    {
                        "name": "user_lifetime_value",
                        "query": {
                            "select": {
                                "fields": [
                                    {"field": "user_id"},
                                    {"function": "sum", "field": "total_amount", "alias": "lifetime_value"},
                                    {"function": "count", "field": "*", "alias": "total_orders"},
                                    {"function": "avg", "field": "total_amount", "alias": "avg_order_value"}
                                ]
                            },
                            "from": {
                                "source": {"table": "orders", "alias": "o"}
                            },
                            "where": {
                                "condition": {
                                    "operator": "and",
                                    "conditions": [
                                        {"field": "o.status", "operator": "eq", "value": "completed"},
                                        {"field": "o.created_at", "operator": "gte", "value": "2023-01-01"}
                                    ]
                                }
                            },
                            "group_by": {
                                "fields": [{"field": "user_id"}]
                            }
                        }
                    },
                    {
                        "name": "top_categories",
                        "query": {
                            "select": {
                                "fields": [
                                    {"field": "c.id", "alias": "category_id"},
                                    {"field": "c.name", "alias": "category_name"},
                                    {"function": "sum", "field": "oi.quantity", "alias": "total_sold"}
                                ]
                            },
                            "from": {
                                "source": {"table": "categories", "alias": "c"}
                            },
                            "joins": [
                                {
                                    "join_type": "inner",
                                    "source": {"table": "products", "alias": "p"},
                                    "conditions": [
                                        {"left_field": "c.id", "right_field": "p.category_id"}
                                    ]
                                },
                                {
                                    "join_type": "inner", 
                                    "source": {"table": "order_items", "alias": "oi"},
                                    "conditions": [
                                        {"left_field": "p.id", "right_field": "oi.product_id"}
                                    ]
                                },
                                {
                                    "join_type": "inner",
                                    "source": {"table": "orders", "alias": "ord"},
                                    "conditions": [
                                        {"left_field": "oi.order_id", "right_field": "ord.id"}
                                    ]
                                }
                            ],
                            "where": {
                                "condition": {
                                    "operator": "and",
                                    "conditions": [
                                        {"field": "ord.status", "operator": "eq", "value": "completed"},
                                        {"field": "ord.created_at", "operator": "between", "value": ["2024-01-01", "2024-12-31"]}
                                    ]
                                }
                            },
                            "group_by": {
                                "fields": [{"field": "c.id"}, {"field": "c.name"}]
                            },
                            "order_by": {
                                "fields": [{"field": "total_sold", "direction": "desc"}]
                            },
                            "pagination": {
                                "limit": 10
                            }
                        }
                    }
                ]
            },
            
            # 主查询SELECT子句 - 复杂聚合和窗口函数
            "select": {
                "fields": [
                    # 基本字段
                    {"field": "r.name", "alias": "region_name"},
                    {"field": "r.code", "alias": "region_code"},
                    {"field": "tc.category_name"},
                    
                    # 聚合函数
                    {"function": "count", "field": "DISTINCT u.id", "alias": "unique_customers"},
                    {"function": "sum", "field": "o.total_amount", "alias": "total_revenue"},
                    {"function": "avg", "field": "o.total_amount", "alias": "avg_order_value"},
                    {"function": "count", "field": "o.id", "alias": "total_orders"},
                    {"function": "sum", "field": "oi.quantity", "alias": "total_items_sold"},
                    
                    # 计算字段
                    {"expression": "CASE WHEN COUNT(o.id) > 0 THEN SUM(o.total_amount) / COUNT(o.id) ELSE 0 END", "alias": "calculated_avg"},
                    
                    # 窗口函数
                    {
                        "window_function": {
                            "function": "rank",
                            "over": {
                                "partition_by": ["r.id"],
                                "order_by": [{"field": "SUM(o.total_amount)", "direction": "desc"}]
                            }
                        },
                        "alias": "revenue_rank_in_region"
                    },
                    {
                        "window_function": {
                            "function": "row_number", 
                            "over": {
                                "order_by": [{"field": "SUM(o.total_amount)", "direction": "desc"}]
                            }
                        },
                        "alias": "global_revenue_rank"
                    },
                    
                    # 从CTE获取数据
                    {"function": "avg", "field": "ulv.lifetime_value", "alias": "avg_customer_ltv"},
                    {"function": "avg", "field": "ulv.total_orders", "alias": "avg_customer_orders"}
                ],
                "distinct": False
            },
            
            # 主表FROM子句
            "from": {
                "source": {"table": "regions", "alias": "r"}
            },
            
            # 复杂JOIN子句 - 多表关联
            "joins": [
                # 用户表 - LEFT JOIN（有些地区可能没有用户）
                {
                    "join_type": "left",
                    "source": {"table": "users", "alias": "u"},
                    "conditions": [
                        {"left_field": "r.id", "right_field": "u.region_id"}
                    ],
                    "additional_conditions": [
                        {"field": "u.status", "operator": "eq", "value": "active"},
                        {"field": "u.created_at", "operator": "gte", "value": "2023-01-01"}
                    ]
                },
                
                # 订单表 - INNER JOIN
                {
                    "join_type": "inner",
                    "source": {"table": "orders", "alias": "o"},
                    "conditions": [
                        {"left_field": "u.id", "right_field": "o.user_id"}
                    ]
                },
                
                # 订单明细表 - INNER JOIN
                {
                    "join_type": "inner",
                    "source": {"table": "order_items", "alias": "oi"},
                    "conditions": [
                        {"left_field": "o.id", "right_field": "oi.order_id"}
                    ]
                },
                
                # 产品表 - INNER JOIN
                {
                    "join_type": "inner", 
                    "source": {"table": "products", "alias": "p"},
                    "conditions": [
                        {"left_field": "oi.product_id", "right_field": "p.id"}
                    ]
                },
                
                # CTE关联 - 用户生命周期价值
                {
                    "join_type": "left",
                    "source": {"cte": "user_lifetime_value", "alias": "ulv"},
                    "conditions": [
                        {"left_field": "u.id", "right_field": "ulv.user_id"}
                    ]
                },
                
                # CTE关联 - 热门分类
                {
                    "join_type": "inner",
                    "source": {"cte": "top_categories", "alias": "tc"},
                    "conditions": [
                        {"left_field": "p.category_id", "right_field": "tc.category_id"}
                    ]
                }
            ],
            
            # 复杂WHERE条件 - 深度嵌套逻辑
            "where": {
                "condition": {
                    "operator": "and",
                    "conditions": [
                        # 订单状态筛选
                        {
                            "operator": "or",
                            "conditions": [
                                {"field": "o.status", "operator": "eq", "value": "completed"},
                                {"field": "o.status", "operator": "eq", "value": "shipped"}
                            ],
                            "comment": "已完成或已发货的订单"
                        },
                        
                        # 时间范围筛选
                        {
                            "operator": "and",
                            "conditions": [
                                {"field": "o.created_at", "operator": "gte", "value": "2024-01-01"},
                                {"field": "o.created_at", "operator": "lt", "value": "2024-12-31"}
                            ],
                            "comment": "2024年订单"
                        },
                        
                        # 订单金额筛选 - 嵌套逻辑
                        {
                            "operator": "or",
                            "conditions": [
                                {
                                    "operator": "and",
                                    "conditions": [
                                        {"field": "o.total_amount", "operator": "gte", "value": 100.0},
                                        {"field": "o.total_amount", "operator": "lt", "value": 1000.0},
                                        {"field": "u.user_type", "operator": "eq", "value": "regular"}
                                    ],
                                    "comment": "普通用户中等金额订单"
                                },
                                {
                                    "operator": "and", 
                                    "conditions": [
                                        {"field": "o.total_amount", "operator": "gte", "value": 50.0},
                                        {"field": "u.user_type", "operator": "in", "value": ["vip", "premium"]}
                                    ],
                                    "comment": "VIP/高级用户订单"
                                },
                                {
                                    "field": "o.is_promotion",
                                    "operator": "eq",
                                    "value": True,
                                    "comment": "促销订单"
                                }
                            ],
                            "comment": "订单价值和用户类型组合筛选"
                        },
                        
                        # 产品和地区筛选
                        {
                            "operator": "and",
                            "conditions": [
                                {"field": "p.status", "operator": "eq", "value": "active"},
                                {"field": "p.price", "operator": "gt", "value": 0},
                                {
                                    "operator": "not",
                                    "conditions": [
                                        {
                                            "operator": "or",
                                            "conditions": [
                                                {"field": "p.discontinued", "operator": "eq", "value": True},
                                                {"field": "p.out_of_stock", "operator": "eq", "value": True}
                                            ]
                                        }
                                    ],
                                    "comment": "排除停产或缺货产品"
                                },
                                {
                                    "field": "r.status",
                                    "operator": "eq", 
                                    "value": "active",
                                    "comment": "只包含活跃地区"
                                }
                            ],
                            "comment": "产品和地区有效性筛选"
                        },
                        
                        # EXISTS子查询条件
                        {
                            "field": "EXISTS",
                            "operator": "exists",
                            "value": "SELECT 1 FROM user_preferences up WHERE up.user_id = u.id AND up.newsletter_subscription = true",
                            "comment": "用户订阅了newsletter"
                        }
                    ]
                }
            },
            
            # GROUP BY子句
            "group_by": {
                "fields": [
                    {"field": "r.id"},
                    {"field": "r.name"},
                    {"field": "r.code"},
                    {"field": "tc.category_id"},
                    {"field": "tc.category_name"}
                ]
            },
            
            # HAVING子句 - 聚合结果筛选
            "having": {
                "condition": {
                    "operator": "and",
                    "conditions": [
                        # 最少订单数
                        {"field": "COUNT(o.id)", "operator": "gte", "value": 10},
                        
                        # 收入阈值
                        {
                            "operator": "or",
                            "conditions": [
                                {"field": "SUM(o.total_amount)", "operator": "gte", "value": 5000.0},
                                {
                                    "operator": "and",
                                    "conditions": [
                                        {"field": "COUNT(DISTINCT u.id)", "operator": "gte", "value": 5},
                                        {"field": "AVG(o.total_amount)", "operator": "gte", "value": 200.0}
                                    ]
                                }
                            ]
                        },
                        
                        # 排除异常数据
                        {
                            "operator": "not",
                            "conditions": [
                                {
                                    "operator": "or",
                                    "conditions": [
                                        {"field": "MAX(o.total_amount)", "operator": "gt", "value": 10000.0},
                                        {"field": "MIN(o.total_amount)", "operator": "lt", "value": 0}
                                    ]
                                }
                            ]
                        }
                    ]
                }
            },
            
            # ORDER BY子句 - 多层排序
            "order_by": {
                "fields": [
                    {"field": "SUM(o.total_amount)", "direction": "desc"},  # 按收入降序
                    {"field": "COUNT(DISTINCT u.id)", "direction": "desc"},  # 按客户数降序
                    {"field": "r.name", "direction": "asc"},  # 按地区名称升序
                    {"field": "tc.category_name", "direction": "asc"}  # 按分类名称升序
                ]
            },
            
            # 分页
            "pagination": {
                "limit": 50,
                "offset": 0
            }
        },
        
        # 请求配置
        "data_source": "clickhouse_main",
        "dry_run": False,
        "explain": False,
        "timeout_seconds": 120,
        "cache_ttl_seconds": 600,
        
        # 参数化查询参数
        "parameters": {
            "min_order_amount": 50.0,
            "max_order_amount": 10000.0,
            "start_date": "2024-01-01",
            "end_date": "2024-12-31",
            "active_regions": ["US", "EU", "ASIA"],
            "user_types": ["regular", "vip", "premium"],
            "min_orders_threshold": 10,
            "min_revenue_threshold": 5000.0
        }
    }


def create_complex_user_behavior_analysis() -> Dict[str, Any]:
    """
    创建用户行为分析的复杂查询
    
    分析用户在不同时间段的行为模式，包括：
    - 用户活动记录
    - 页面访问统计
    - 购买转化分析
    - 会话时长分析
    """
    
    return {
        "query": {
            "select": {
                "fields": [
                    # 用户基本信息
                    {"field": "u.id", "alias": "user_id"},
                    {"field": "u.email"},
                    {"field": "u.registration_date"},
                    
                    # 行为统计
                    {"function": "count", "field": "DISTINCT ua.session_id", "alias": "total_sessions"},
                    {"function": "count", "field": "ua.id", "alias": "total_activities"},
                    {"function": "sum", "field": "ua.duration_seconds", "alias": "total_time_spent"},
                    {"function": "avg", "field": "ua.duration_seconds", "alias": "avg_session_duration"},
                    
                    # 页面访问分析
                    {"function": "count", "field": "DISTINCT pv.page_url", "alias": "unique_pages_visited"},
                    {"function": "count", "field": "pv.id", "alias": "total_page_views"},
                    
                    # 购买转化
                    {"function": "count", "field": "o.id", "alias": "total_purchases"},
                    {"function": "sum", "field": "o.total_amount", "alias": "total_spent"},
                    
                    # 转化率计算
                    {"expression": "CASE WHEN COUNT(DISTINCT ua.session_id) > 0 THEN COUNT(o.id) * 100.0 / COUNT(DISTINCT ua.session_id) ELSE 0 END", "alias": "conversion_rate"},
                    
                    # 窗口函数 - 用户排名
                    {
                        "window_function": {
                            "function": "rank",
                            "over": {
                                "order_by": [{"field": "SUM(o.total_amount)", "direction": "desc"}]
                            }
                        },
                        "alias": "spending_rank"
                    },
                    
                    # 最近活动时间
                    {"function": "max", "field": "ua.created_at", "alias": "last_activity"},
                    
                    # 用户活跃度分类
                    {
                        "expression": """
                        CASE 
                            WHEN COUNT(DISTINCT DATE(ua.created_at)) >= 20 THEN 'high_active'
                            WHEN COUNT(DISTINCT DATE(ua.created_at)) >= 10 THEN 'medium_active' 
                            WHEN COUNT(DISTINCT DATE(ua.created_at)) >= 3 THEN 'low_active'
                            ELSE 'inactive'
                        END
                        """,
                        "alias": "activity_level"
                    }
                ]
            },
            
            "from": {
                "source": {"table": "users", "alias": "u"}
            },
            
            "joins": [
                # 用户活动记录
                {
                    "join_type": "left",
                    "source": {"table": "user_activities", "alias": "ua"},
                    "conditions": [
                        {"left_field": "u.id", "right_field": "ua.user_id"}
                    ],
                    "additional_conditions": [
                        {"field": "ua.created_at", "operator": "gte", "value": "2024-01-01"}
                    ]
                },
                
                # 页面访问记录
                {
                    "join_type": "left",
                    "source": {"table": "page_views", "alias": "pv"},
                    "conditions": [
                        {"left_field": "ua.session_id", "right_field": "pv.session_id"}
                    ]
                },
                
                # 订单记录
                {
                    "join_type": "left",
                    "source": {"table": "orders", "alias": "o"},
                    "conditions": [
                        {"left_field": "u.id", "right_field": "o.user_id"}
                    ],
                    "additional_conditions": [
                        {"field": "o.status", "operator": "eq", "value": "completed"},
                        {"field": "o.created_at", "operator": "gte", "value": "2024-01-01"}
                    ]
                }
            ],
            
            "where": {
                "condition": {
                    "operator": "and",
                    "conditions": [
                        # 用户注册时间筛选
                        {"field": "u.registration_date", "operator": "gte", "value": "2023-01-01"},
                        
                        # 用户状态筛选
                        {"field": "u.status", "operator": "eq", "value": "active"},
                        
                        # 复杂行为筛选
                        {
                            "operator": "or",
                            "conditions": [
                                # 活跃用户：最近30天有活动
                                {
                                    "operator": "and",
                                    "conditions": [
                                        {"field": "ua.created_at", "operator": "gte", "value": "2024-11-01"},
                                        {"field": "ua.activity_type", "operator": "in", "value": ["login", "page_view", "click", "purchase"]}
                                    ]
                                },
                                
                                # 高价值用户：有购买记录
                                {
                                    "operator": "and",
                                    "conditions": [
                                        {"field": "o.total_amount", "operator": "gt", "value": 0},
                                        {"field": "o.created_at", "operator": "gte", "value": "2024-01-01"}
                                    ]
                                }
                            ]
                        },
                        
                        # 排除测试用户
                        {
                            "operator": "not",
                            "conditions": [
                                {
                                    "operator": "or",
                                    "conditions": [
                                        {"field": "u.email", "operator": "like", "value": "%test%"},
                                        {"field": "u.email", "operator": "like", "value": "%@example.com"},
                                        {"field": "u.is_test_user", "operator": "eq", "value": True}
                                    ]
                                }
                            ]
                        }
                    ]
                }
            },
            
            "group_by": {
                "fields": [
                    {"field": "u.id"},
                    {"field": "u.email"},
                    {"field": "u.registration_date"}
                ]
            },
            
            "having": {
                "condition": {
                    "operator": "and",
                    "conditions": [
                        # 最少活动次数
                        {"field": "COUNT(ua.id)", "operator": "gte", "value": 5},
                        
                        # 会话时长筛选
                        {
                            "operator": "or",
                            "conditions": [
                                {"field": "SUM(ua.duration_seconds)", "operator": "gte", "value": 3600},  # 总时长超过1小时
                                {"field": "COUNT(DISTINCT ua.session_id)", "operator": "gte", "value": 10}  # 或者会话数超过10
                            ]
                        }
                    ]
                }
            },
            
            "order_by": {
                "fields": [
                    {"field": "SUM(o.total_amount)", "direction": "desc", "nulls": "last"},
                    {"field": "COUNT(ua.id)", "direction": "desc"},
                    {"field": "u.registration_date", "direction": "desc"}
                ]
            },
            
            "pagination": {
                "limit": 100,
                "offset": 0
            }
        },
        
        "data_source": "mysql_analytics",
        "dry_run": False,
        "timeout_seconds": 90,
        "cache_ttl_seconds": 300
    }


def create_financial_reporting_query() -> Dict[str, Any]:
    """
    创建财务报表查询
    
    复杂的财务分析查询，包含：
    - 收入确认
    - 成本核算
    - 利润分析
    - 同比环比分析
    """
    
    return {
        "query": {
            # 使用CTE计算月度汇总
            "with_clause": {
                "ctes": [
                    {
                        "name": "monthly_revenue",
                        "query": {
                            "select": {
                                "fields": [
                                    {"expression": "DATE_TRUNC('month', o.created_at)", "alias": "month"},
                                    {"field": "o.currency"},
                                    {"function": "sum", "field": "o.total_amount", "alias": "revenue"},
                                    {"function": "count", "field": "o.id", "alias": "order_count"},
                                    {"function": "count", "field": "DISTINCT o.user_id", "alias": "customer_count"}
                                ]
                            },
                            "from": {"source": {"table": "orders", "alias": "o"}},
                            "where": {
                                "condition": {
                                    "operator": "and",
                                    "conditions": [
                                        {"field": "o.status", "operator": "eq", "value": "completed"},
                                        {"field": "o.created_at", "operator": "gte", "value": "2023-01-01"}
                                    ]
                                }
                            },
                            "group_by": {
                                "fields": [
                                    {"expression": "DATE_TRUNC('month', o.created_at)"},
                                    {"field": "o.currency"}
                                ]
                            }
                        }
                    }
                ]
            },
            
            "select": {
                "fields": [
                    {"field": "mr.month"},
                    {"field": "mr.currency"},
                    {"field": "mr.revenue", "alias": "monthly_revenue"},
                    {"field": "mr.order_count"},
                    {"field": "mr.customer_count"},
                    
                    # 计算平均订单价值
                    {"expression": "mr.revenue / NULLIF(mr.order_count, 0)", "alias": "avg_order_value"},
                    
                    # 窗口函数计算同比增长
                    {
                        "window_function": {
                            "function": "lag",
                            "arguments": ["mr.revenue", 12],
                            "over": {
                                "partition_by": ["mr.currency"],
                                "order_by": [{"field": "mr.month", "direction": "asc"}]
                            }
                        },
                        "alias": "revenue_12m_ago"
                    },
                    
                    # 环比增长
                    {
                        "window_function": {
                            "function": "lag",
                            "arguments": ["mr.revenue", 1],
                            "over": {
                                "partition_by": ["mr.currency"],
                                "order_by": [{"field": "mr.month", "direction": "asc"}]
                            }
                        },
                        "alias": "revenue_last_month"
                    },
                    
                    # 累计收入
                    {
                        "window_function": {
                            "function": "sum",
                            "field": "mr.revenue",
                            "over": {
                                "partition_by": ["mr.currency"],
                                "order_by": [{"field": "mr.month", "direction": "asc"}],
                                "frame": {
                                    "type": "rows",
                                    "start": "unbounded_preceding",
                                    "end": "current_row"
                                }
                            }
                        },
                        "alias": "cumulative_revenue"
                    },
                    
                    # 移动平均
                    {
                        "window_function": {
                            "function": "avg",
                            "field": "mr.revenue",
                            "over": {
                                "partition_by": ["mr.currency"],
                                "order_by": [{"field": "mr.month", "direction": "asc"}],
                                "frame": {
                                    "type": "rows",
                                    "start": 2,
                                    "end": "current_row"
                                }
                            }
                        },
                        "alias": "three_month_avg"
                    }
                ]
            },
            
            "from": {
                "source": {"cte": "monthly_revenue", "alias": "mr"}
            },
            
            "where": {
                "condition": {
                    "operator": "and",
                    "conditions": [
                        {"field": "mr.month", "operator": "gte", "value": "2024-01-01"},
                        {"field": "mr.revenue", "operator": "gt", "value": 0},
                        {"field": "mr.currency", "operator": "in", "value": ["USD", "EUR", "CNY"]}
                    ]
                }
            },
            
            "order_by": {
                "fields": [
                    {"field": "mr.currency", "direction": "asc"},
                    {"field": "mr.month", "direction": "desc"}
                ]
            }
        },
        
        "data_source": "doris_warehouse",
        "dry_run": False,
        "timeout_seconds": 60
    }


def create_inventory_management_query() -> Dict[str, Any]:
    """
    创建库存管理复杂查询
    
    包含多维度库存分析：
    - 库存状态
    - 周转率分析
    - 安全库存计算
    - 供应商分析
    """
    
    return {
        "query": {
            "select": {
                "fields": [
                    # 产品基本信息
                    {"field": "p.id", "alias": "product_id"},
                    {"field": "p.name", "alias": "product_name"},
                    {"field": "p.sku"},
                    {"field": "c.name", "alias": "category_name"},
                    {"field": "s.name", "alias": "supplier_name"},
                    {"field": "w.name", "alias": "warehouse_name"},
                    
                    # 库存数量信息
                    {"field": "i.current_stock"},
                    {"field": "i.reserved_stock"},
                    {"field": "i.available_stock"},
                    {"field": "i.reorder_point"},
                    {"field": "i.max_stock_level"},
                    
                    # 库存价值
                    {"expression": "i.current_stock * p.cost_price", "alias": "inventory_value"},
                    {"expression": "i.available_stock * p.selling_price", "alias": "potential_revenue"},
                    
                    # 最近库存变动统计
                    {"function": "count", "field": "im.id", "alias": "movement_count_30d"},
                    {"function": "sum", "field": "CASE WHEN im.movement_type = 'in' THEN im.quantity ELSE 0 END", "alias": "stock_in_30d"},
                    {"function": "sum", "field": "CASE WHEN im.movement_type = 'out' THEN im.quantity ELSE 0 END", "alias": "stock_out_30d"},
                    
                    # 周转率计算
                    {"expression": "CASE WHEN i.current_stock > 0 THEN SUM(CASE WHEN im.movement_type = 'out' THEN im.quantity ELSE 0 END) * 12.0 / i.current_stock ELSE 0 END", "alias": "annual_turnover_rate"},
                    
                    # 库存天数
                    {"expression": "CASE WHEN SUM(CASE WHEN im.movement_type = 'out' THEN im.quantity ELSE 0 END) > 0 THEN i.current_stock * 30.0 / SUM(CASE WHEN im.movement_type = 'out' THEN im.quantity ELSE 0 END) ELSE 999 END", "alias": "days_of_inventory"},
                    
                    # 库存状态分类
                    {
                        "expression": """
                        CASE 
                            WHEN i.current_stock <= 0 THEN 'out_of_stock'
                            WHEN i.current_stock <= i.reorder_point THEN 'low_stock'
                            WHEN i.current_stock >= i.max_stock_level * 0.9 THEN 'overstock'
                            ELSE 'normal'
                        END
                        """,
                        "alias": "stock_status"
                    },
                    
                    # 最后入库和出库时间
                    {"function": "max", "field": "CASE WHEN im.movement_type = 'in' THEN im.created_at ELSE NULL END", "alias": "last_stock_in"},
                    {"function": "max", "field": "CASE WHEN im.movement_type = 'out' THEN im.created_at ELSE NULL END", "alias": "last_stock_out"}
                ]
            },
            
            "from": {
                "source": {"table": "inventory", "alias": "i"}
            },
            
            "joins": [
                # 产品表
                {
                    "join_type": "inner",
                    "source": {"table": "products", "alias": "p"},
                    "conditions": [
                        {"left_field": "i.product_id", "right_field": "p.id"}
                    ]
                },
                
                # 分类表
                {
                    "join_type": "left",
                    "source": {"table": "categories", "alias": "c"},
                    "conditions": [
                        {"left_field": "p.category_id", "right_field": "c.id"}
                    ]
                },
                
                # 供应商表
                {
                    "join_type": "left",
                    "source": {"table": "suppliers", "alias": "s"},
                    "conditions": [
                        {"left_field": "p.supplier_id", "right_field": "s.id"}
                    ]
                },
                
                # 仓库表
                {
                    "join_type": "inner",
                    "source": {"table": "warehouses", "alias": "w"},
                    "conditions": [
                        {"left_field": "i.warehouse_id", "right_field": "w.id"}
                    ]
                },
                
                # 库存变动记录（最近30天）
                {
                    "join_type": "left",
                    "source": {"table": "inventory_movements", "alias": "im"},
                    "conditions": [
                        {"left_field": "i.product_id", "right_field": "im.product_id"},
                        {"left_field": "i.warehouse_id", "right_field": "im.warehouse_id"}
                    ],
                    "additional_conditions": [
                        {"field": "im.created_at", "operator": "gte", "value": "2024-11-01"}
                    ]
                }
            ],
            
            "where": {
                "condition": {
                    "operator": "and",
                    "conditions": [
                        # 产品状态筛选
                        {"field": "p.status", "operator": "eq", "value": "active"},
                        
                        # 仓库状态筛选
                        {"field": "w.status", "operator": "eq", "value": "operational"},
                        
                        # 库存筛选条件
                        {
                            "operator": "or",
                            "conditions": [
                                # 有库存的产品
                                {"field": "i.current_stock", "operator": "gt", "value": 0},
                                
                                # 或者最近有库存变动的产品
                                {
                                    "field": "EXISTS",
                                    "operator": "exists", 
                                    "value": "SELECT 1 FROM inventory_movements im2 WHERE im2.product_id = i.product_id AND im2.warehouse_id = i.warehouse_id AND im2.created_at >= '2024-11-01'"
                                }
                            ]
                        },
                        
                        # 排除停产产品
                        {
                            "operator": "not",
                            "conditions": [
                                {
                                    "operator": "or",
                                    "conditions": [
                                        {"field": "p.discontinued", "operator": "eq", "value": True},
                                        {"field": "p.end_of_life_date", "operator": "lt", "value": "2024-12-01"}
                                    ]
                                }
                            ]
                        },
                        
                        # 分类筛选（可选）
                        {
                            "operator": "or",
                            "conditions": [
                                {"field": "c.type", "operator": "in", "value": ["electronics", "clothing", "books"]},
                                {"field": "p.priority", "operator": "gte", "value": 3}
                            ]
                        }
                    ]
                }
            },
            
            "group_by": {
                "fields": [
                    {"field": "p.id"}, {"field": "p.name"}, {"field": "p.sku"},
                    {"field": "c.name"}, {"field": "s.name"}, {"field": "w.name"},
                    {"field": "i.current_stock"}, {"field": "i.reserved_stock"}, {"field": "i.available_stock"},
                    {"field": "i.reorder_point"}, {"field": "i.max_stock_level"},
                    {"field": "p.cost_price"}, {"field": "p.selling_price"}
                ]
            },
            
            "having": {
                "condition": {
                    "operator": "or",
                    "conditions": [
                        # 低库存警告
                        {"field": "i.current_stock", "operator": "lte", "value": 10},
                        
                        # 库存周转率异常
                        {
                            "operator": "and",
                            "conditions": [
                                {"field": "SUM(CASE WHEN im.movement_type = 'out' THEN im.quantity ELSE 0 END)", "operator": "gt", "value": 0},
                                {"expression": "CASE WHEN i.current_stock > 0 THEN SUM(CASE WHEN im.movement_type = 'out' THEN im.quantity ELSE 0 END) * 12.0 / i.current_stock ELSE 0 END", "operator": "lt", "value": 2}
                            ]
                        },
                        
                        # 高价值库存
                        {"expression": "i.current_stock * p.cost_price", "operator": "gte", "value": 10000}
                    ]
                }
            },
            
            "order_by": {
                "fields": [
                    {"expression": "i.current_stock * p.cost_price", "direction": "desc"},  # 按库存价值降序
                    {"field": "w.name", "direction": "asc"},  # 按仓库名称升序
                    {"field": "c.name", "direction": "asc"},  # 按分类升序
                    {"field": "p.name", "direction": "asc"}   # 按产品名称升序
                ]
            },
            
            "pagination": {
                "limit": 200,
                "offset": 0
            }
        },
        
        "data_source": "mysql_warehouse",
        "dry_run": False,
        "timeout_seconds": 90,
        "cache_ttl_seconds": 1200,
        
        "parameters": {
            "analysis_start_date": "2024-11-01",
            "min_inventory_value": 1000.0,
            "low_stock_threshold": 10,
            "target_categories": ["electronics", "clothing", "books"],
            "active_warehouses": ["main", "backup", "regional"]
        }
    }


# 添加测试用例到集合
COMPLEX_TEST_CASES = [
    {
        "name": "复杂电商分析查询",
        "description": "多表关联的电商分析，包含CTE、窗口函数、复杂WHERE条件",
        "test_case": create_complex_ecommerce_analytics_query()
    },
    {
        "name": "用户行为分析查询", 
        "description": "用户活动模式分析，包含聚合函数和复杂分组",
        "test_case": create_complex_user_behavior_analysis()
    },
    {
        "name": "财务报表查询",
        "description": "财务数据分析，包含时间序列和窗口函数",
        "test_case": create_financial_reporting_query()
    },
    {
        "name": "库存管理查询",
        "description": "库存周转率和状态分析，包含复杂计算字段",
        "test_case": create_inventory_management_query()
    }
]


def save_test_cases_to_file():
    """将测试用例保存到JSON文件"""
    with open('/Users/mask/python3/query_server/complex_test_cases.json', 'w', encoding='utf-8') as f:
        json.dump(COMPLEX_TEST_CASES, f, indent=2, ensure_ascii=False, default=str)
    print("✅ 测试用例已保存到 complex_test_cases.json")


def send_test_request(test_case_data: Dict[str, Any], case_name: str = "测试用例") -> Dict[str, Any]:
    """发送测试请求到API"""
    try:
        print(f"\n🚀 正在发送 {case_name} 测试请求...")
        
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }
        
        response = requests.post(
            API_ENDPOINT,
            json=test_case_data,
            headers=headers,
            timeout=test_case_data.get('timeout_seconds', 120)
        )
        
        print(f"📊 响应状态: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ 查询执行成功")
            
            # 打印结果概要
            if result.get('success') and result.get('data'):
                data = result['data']
                if 'rows' in data:
                    print(f"📈 返回行数: {len(data['rows'])}")
                    print(f"📈 列数: {len(data.get('columns', []))}")
                
                if 'meta' in result:
                    meta = result['meta']
                    print(f"⏱️  执行时间: {meta.get('executionTimeMs', 'N/A')} ms")
                    print(f"🔍 检查行数: {meta.get('rowsExamined', 'N/A')}")
                    print(f"💾 缓存命中: {'是' if meta.get('cacheHit') else '否'}")
            
            return result
            
        else:
            error_data = response.json() if response.content else {}
            print(f"❌ 查询失败: {response.status_code}")
            print(f"错误信息: {error_data.get('error', {}).get('message', '未知错误')}")
            return {'success': False, 'error': error_data}
            
    except requests.exceptions.Timeout:
        print(f"⏰ 请求超时")
        return {'success': False, 'error': 'Request timeout'}
    except requests.exceptions.ConnectionError:
        print(f"🔌 连接失败，请确保API服务正在运行")
        return {'success': False, 'error': 'Connection failed'}
    except Exception as e:
        print(f"💥 发送请求时出错: {str(e)}")
        return {'success': False, 'error': str(e)}


def run_all_tests():
    """运行所有测试用例"""
    print("🎯 开始执行复杂查询测试...")
    print(f"📝 共有 {len(COMPLEX_TEST_CASES)} 个测试用例")
    
    results = []
    
    for i, test_case in enumerate(COMPLEX_TEST_CASES, 1):
        print(f"\n{'='*60}")
        print(f"📋 测试用例 {i}/{len(COMPLEX_TEST_CASES)}: {test_case['name']}")
        print(f"📄 描述: {test_case['description']}")
        
        # 先输出JSON结构供查看
        print("\n📦 查询结构预览:")
        query_structure = {
            "data_source": test_case['test_case']['data_source'],
            "has_cte": 'with_clause' in test_case['test_case']['query'],
            "join_count": len(test_case['test_case']['query'].get('joins', [])),
            "has_complex_where": 'where' in test_case['test_case']['query'],
            "has_group_by": 'group_by' in test_case['test_case']['query'],
            "has_having": 'having' in test_case['test_case']['query'],
            "has_window_functions": any('window_function' in field for field in test_case['test_case']['query']['select']['fields'] if isinstance(field, dict)),
            "timeout_seconds": test_case['test_case'].get('timeout_seconds', 30)
        }
        
        for key, value in query_structure.items():
            print(f"  {key}: {value}")
        
        # 发送测试请求
        result = send_test_request(test_case['test_case'], test_case['name'])
        results.append({
            'name': test_case['name'],
            'success': result.get('success', False),
            'result': result
        })
    
    # 汇总测试结果
    print(f"\n{'='*60}")
    print("📊 测试结果汇总:")
    
    successful = sum(1 for r in results if r['success'])
    failed = len(results) - successful
    
    print(f"✅ 成功: {successful}")
    print(f"❌ 失败: {failed}")
    print(f"📈 成功率: {successful/len(results)*100:.1f}%")
    
    if failed > 0:
        print(f"\n❌ 失败的测试用例:")
        for result in results:
            if not result['success']:
                print(f"  - {result['name']}")
    
    return results


if __name__ == "__main__":
    # 保存测试用例到文件
    save_test_cases_to_file()
    
    # 运行测试
    test_results = run_all_tests()
    
    print(f"\n🎉 测试完成！详细的测试用例JSON已保存到 complex_test_cases.json")
    print(f"可以使用这些JSON结构来验证API的各种复杂查询功能。")