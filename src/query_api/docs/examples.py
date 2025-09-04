"""
API文档示例数据。

提供OpenAPI文档中使用的请求和响应示例。
"""

from typing import Dict, Any, List
from datetime import datetime


class QueryExamples:
    """查询请求示例数据类。"""
    
    @staticmethod
    def simple_select() -> Dict[str, Any]:
        """简单SELECT查询示例。"""
        return {
            "summary": "简单SELECT查询",
            "description": "基础的SELECT查询，包含WHERE条件和排序",
            "value": {
                "query": {
                    "select": {
                        "fields": [
                            {"field": "id"},
                            {"field": "name", "alias": "user_name"},
                            {"field": "email"},
                            {"field": "created_at"}
                        ]
                    },
                    "from_clause": {
                        "source": {"table": "users", "alias": "u"}
                    },
                    "where": {
                        "condition": {
                            "field": "u.active",
                            "operator": "EQ",
                            "value": True
                        }
                    },
                    "order_by": {
                        "fields": [
                            {"field": "u.name", "direction": "ASC"}
                        ]
                    },
                    "limit": 10
                },
                "mode": "dryRun",
                "target_dialect": "mysql",
                "options": {
                    "optimize": True,
                    "validate_syntax": True
                }
            }
        }
    
    @staticmethod
    def complex_join() -> Dict[str, Any]:
        """复杂JOIN查询示例。"""
        return {
            "summary": "复杂JOIN查询",
            "description": "包含多个JOIN、GROUP BY和HAVING的复杂查询",
            "value": {
                "query": {
                    "select": {
                        "fields": [
                            {"field": "u.name", "alias": "user_name"},
                            {"field": "COUNT(o.id)", "alias": "order_count"},
                            {"field": "SUM(o.amount)", "alias": "total_amount"},
                            {"field": "AVG(o.amount)", "alias": "avg_amount"}
                        ]
                    },
                    "from_clause": {
                        "source": {"table": "users", "alias": "u"}
                    },
                    "joins": [
                        {
                            "type": "LEFT",
                            "target": {"table": "orders", "alias": "o"},
                            "on": {
                                "field": "u.id",
                                "operator": "EQ", 
                                "value": {"field": "o.user_id"}
                            }
                        },
                        {
                            "type": "INNER",
                            "target": {"table": "products", "alias": "p"},
                            "on": {
                                "field": "o.product_id",
                                "operator": "EQ",
                                "value": {"field": "p.id"}
                            }
                        }
                    ],
                    "where": {
                        "condition": {
                            "type": "AND",
                            "conditions": [
                                {
                                    "field": "u.active",
                                    "operator": "EQ",
                                    "value": True
                                },
                                {
                                    "field": "o.created_at",
                                    "operator": "GTE",
                                    "value": "2024-01-01"
                                }
                            ]
                        }
                    },
                    "group_by": {
                        "fields": ["u.id", "u.name"]
                    },
                    "having": {
                        "condition": {
                            "field": "COUNT(o.id)",
                            "operator": "GT",
                            "value": 5
                        }
                    },
                    "order_by": {
                        "fields": [
                            {"field": "total_amount", "direction": "DESC"}
                        ]
                    },
                    "limit": 20
                },
                "mode": "dryRun",
                "target_dialect": "clickhouse",
                "source_dialect": "mysql",
                "options": {
                    "optimize": True,
                    "preserve_formatting": True
                }
            }
        }
    
    @staticmethod
    def window_functions() -> Dict[str, Any]:
        """窗口函数查询示例。"""
        return {
            "summary": "窗口函数查询",
            "description": "使用窗口函数进行排名和分析的查询",
            "value": {
                "query": {
                    "select": {
                        "fields": [
                            {"field": "department"},
                            {"field": "employee_name"},
                            {"field": "salary"},
                            {
                                "field": "RANK()",
                                "alias": "salary_rank",
                                "window": {
                                    "partition_by": ["department"],
                                    "order_by": [
                                        {"field": "salary", "direction": "DESC"}
                                    ]
                                }
                            },
                            {
                                "field": "AVG(salary)",
                                "alias": "dept_avg_salary",
                                "window": {
                                    "partition_by": ["department"]
                                }
                            }
                        ]
                    },
                    "from_clause": {
                        "source": {"table": "employees", "alias": "e"}
                    },
                    "where": {
                        "condition": {
                            "field": "e.active",
                            "operator": "EQ",
                            "value": True
                        }
                    },
                    "order_by": {
                        "fields": [
                            {"field": "department", "direction": "ASC"},
                            {"field": "salary_rank", "direction": "ASC"}
                        ]
                    }
                },
                "mode": "dryRun",
                "target_dialect": "postgresql"
            }
        }
    
    @staticmethod
    def subquery_example() -> Dict[str, Any]:
        """子查询示例。"""
        return {
            "summary": "子查询示例",
            "description": "包含子查询的复杂查询",
            "value": {
                "query": {
                    "select": {
                        "fields": [
                            {"field": "u.name"},
                            {"field": "u.email"},
                            {"field": "latest_order.order_date"}
                        ]
                    },
                    "from_clause": {
                        "source": {"table": "users", "alias": "u"}
                    },
                    "joins": [
                        {
                            "type": "LEFT",
                            "target": {
                                "subquery": {
                                    "select": {
                                        "fields": [
                                            {"field": "user_id"},
                                            {"field": "MAX(created_at)", "alias": "order_date"}
                                        ]
                                    },
                                    "from_clause": {
                                        "source": {"table": "orders"}
                                    },
                                    "group_by": {
                                        "fields": ["user_id"]
                                    }
                                },
                                "alias": "latest_order"
                            },
                            "on": {
                                "field": "u.id",
                                "operator": "EQ",
                                "value": {"field": "latest_order.user_id"}
                            }
                        }
                    ],
                    "where": {
                        "condition": {
                            "field": "u.id",
                            "operator": "IN",
                            "value": {
                                "subquery": {
                                    "select": {
                                        "fields": [{"field": "user_id"}]
                                    },
                                    "from_clause": {
                                        "source": {"table": "orders"}
                                    },
                                    "where": {
                                        "condition": {
                                            "field": "amount",
                                            "operator": "GT",
                                            "value": 100
                                        }
                                    }
                                }
                            }
                        }
                    }
                },
                "mode": "validate",
                "target_dialect": "mysql"
            }
        }
    
    @staticmethod
    def validation_example() -> Dict[str, Any]:
        """验证模式示例。"""
        return {
            "summary": "验证模式请求",
            "description": "使用validate模式验证查询有效性",
            "value": {
                "query": {
                    "select": {
                        "fields": [
                            {"field": "id"},
                            {"field": "name"}
                        ]
                    },
                    "from_clause": {
                        "source": {"table": "users"}
                    }
                },
                "mode": "validate",
                "target_dialect": "standard",
                "options": {
                    "strict_mode": True,
                    "check_table_existence": False
                }
            }
        }
    
    @staticmethod
    def comprehensive_example_1() -> Dict[str, Any]:
        """综合示例1：基本SELECT查询"""
        return {
            "summary": "综合示例1：基本SELECT查询",
            "description": "最简单的查询示例，选择用户基本信息",
            "value": {
                "query": {
                    "select": {
                        "fields": [
                            {"field": "id"},
                            {"field": "name"},
                            {"field": "email"}
                        ]
                    },
                    "from_clause": {
                        "source": {"table": "users", "alias": "u"}
                    }
                },
                "data_source": "mysql_main",
                "dry_run": True
            }
        }
    
    @staticmethod
    def comprehensive_example_2() -> Dict[str, Any]:
        """综合示例2：带WHERE条件的查询"""
        return {
            "summary": "综合示例2：带WHERE条件的查询",
            "description": "包含多个WHERE条件和IN操作符的查询",
            "value": {
                "query": {
                    "select": {
                        "fields": [
                            {"field": "id"},
                            {"field": "name"},
                            {"field": "status"},
                            {"field": "created_at"}
                        ]
                    },
                    "from_clause": {
                        "source": {"table": "users", "alias": "u"}
                    },
                    "where": {
                        "condition": {
                            "operator": "AND",
                            "conditions": [
                                {
                                    "field": "u.status",
                                    "operator": "IN",
                                    "value": ["active", "pending"]
                                },
                                {
                                    "field": "u.created_at",
                                    "operator": "GT",
                                    "value": "2024-01-01"
                                }
                            ]
                        }
                    },
                    "order_by": {
                        "fields": [
                            {"field": "u.created_at", "direction": "DESC"}
                        ]
                    },
                    "pagination": {
                        "limit": 20,
                        "offset": 0
                    }
                },
                "data_source": "mysql_main",
                "dry_run": True
            }
        }
    
    @staticmethod
    def comprehensive_example_3() -> Dict[str, Any]:
        """综合示例3：简单JOIN查询"""
        return {
            "summary": "综合示例3：简单JOIN查询",
            "description": "用户和订单的内连接查询（使用新的简化JOIN格式）",
            "value": {
                "query": {
                    "select": {
                        "fields": [
                            {"field": "u.name", "alias": "user_name"},
                            {"field": "o.id", "alias": "order_id"},
                            {"field": "o.total_amount"},
                            {"field": "o.order_date"}
                        ]
                    },
                    "from_clause": {
                        "source": {"table": "users", "alias": "u"}
                    },
                    "joins": [
                        {
                            "type": "INNER",
                            "target": {"table": "orders", "alias": "o"},
                            "on": {
                                "field": "u.id",
                                "operator": "EQ",
                                "value": {"field": "o.user_id"}
                            }
                        }
                    ],
                    "where": {
                        "condition": {
                            "field": "o.order_date",
                            "operator": "GTE",
                            "value": "2024-01-01"
                        }
                    },
                    "order_by": {
                        "fields": [
                            {"field": "o.order_date", "direction": "DESC"}
                        ]
                    }
                },
                "data_source": "mysql_main", 
                "dry_run": True
            }
        }
    
    @staticmethod
    def comprehensive_example_4() -> Dict[str, Any]:
        """综合示例4：多表JOIN查询"""
        return {
            "summary": "综合示例4：多表JOIN查询",
            "description": "用户、订单、产品三表连接的复杂查询",
            "value": {
                "query": {
                    "select": {
                        "fields": [
                            {"field": "u.name", "alias": "customer_name"},
                            {"field": "o.id", "alias": "order_id"},
                            {"field": "p.name", "alias": "product_name"},
                            {"field": "oi.quantity"},
                            {"field": "oi.price", "alias": "unit_price"},
                            {"field": "(oi.quantity * oi.price)", "alias": "line_total"}
                        ]
                    },
                    "from_clause": {
                        "source": {"table": "users", "alias": "u"}
                    },
                    "joins": [
                        {
                            "type": "INNER",
                            "target": {"table": "orders", "alias": "o"},
                            "on": {
                                "field": "u.id",
                                "operator": "EQ",
                                "value": {"field": "o.user_id"}
                            }
                        },
                        {
                            "type": "INNER",
                            "target": {"table": "order_items", "alias": "oi"},
                            "on": {
                                "field": "o.id",
                                "operator": "EQ",
                                "value": {"field": "oi.order_id"}
                            }
                        },
                        {
                            "type": "LEFT",
                            "target": {"table": "products", "alias": "p"},
                            "on": {
                                "field": "oi.product_id",
                                "operator": "EQ",
                                "value": {"field": "p.id"}
                            }
                        }
                    ],
                    "where": {
                        "condition": {
                            "operator": "AND",
                            "conditions": [
                                {
                                    "field": "o.order_date",
                                    "operator": "BETWEEN", 
                                    "value": ["2024-01-01", "2024-12-31"]
                                },
                                {
                                    "field": "oi.quantity",
                                    "operator": "GT",
                                    "value": 0
                                }
                            ]
                        }
                    },
                    "order_by": {
                        "fields": [
                            {"field": "o.order_date", "direction": "DESC"},
                            {"field": "line_total", "direction": "DESC"}
                        ]
                    }
                },
                "data_source": "mysql_main",
                "dry_run": True
            }
        }
    
    @staticmethod
    def comprehensive_example_5() -> Dict[str, Any]:
        """综合示例5：聚合查询与HAVING子句"""
        return {
            "summary": "综合示例5：聚合查询与HAVING子句",
            "description": "按类别统计订单，包含GROUP BY和HAVING条件",
            "value": {
                "query": {
                    "select": {
                        "fields": [
                            {"field": "p.category"},
                            {"field": "COUNT(DISTINCT o.id)", "alias": "order_count"},
                            {"field": "SUM(oi.quantity)", "alias": "total_quantity"},
                            {"field": "AVG(oi.price)", "alias": "avg_price"},
                            {"field": "SUM(oi.quantity * oi.price)", "alias": "total_revenue"}
                        ]
                    },
                    "from_clause": {
                        "source": {"table": "orders", "alias": "o"}
                    },
                    "joins": [
                        {
                            "type": "INNER",
                            "target": {"table": "order_items", "alias": "oi"},
                            "on": {
                                "field": "o.id",
                                "operator": "EQ",
                                "value": {"field": "oi.order_id"}
                            }
                        },
                        {
                            "type": "INNER",
                            "target": {"table": "products", "alias": "p"},
                            "on": {
                                "field": "oi.product_id",
                                "operator": "EQ",
                                "value": {"field": "p.id"}
                            }
                        }
                    ],
                    "where": {
                        "condition": {
                            "field": "o.order_date",
                            "operator": "GTE",
                            "value": "2024-01-01"
                        }
                    },
                    "group_by": {
                        "fields": ["p.category"]
                    },
                    "having": {
                        "condition": {
                            "operator": "AND",
                            "conditions": [
                                {
                                    "field": "COUNT(DISTINCT o.id)",
                                    "operator": "GT",
                                    "value": 10
                                },
                                {
                                    "field": "SUM(oi.quantity * oi.price)",
                                    "operator": "GTE",
                                    "value": 1000.0
                                }
                            ]
                        }
                    },
                    "order_by": {
                        "fields": [
                            {"field": "total_revenue", "direction": "DESC"}
                        ]
                    }
                },
                "data_source": "mysql_main",
                "dry_run": True
            }
        }
    
    @staticmethod
    def comprehensive_example_6() -> Dict[str, Any]:
        """综合示例6：复杂嵌套条件组"""
        return {
            "summary": "综合示例6：复杂嵌套条件组",
            "description": "包含深度嵌套逻辑条件的查询",
            "value": {
                "query": {
                    "select": {
                        "fields": [
                            {"field": "u.id"},
                            {"field": "u.name"},
                            {"field": "u.email"},
                            {"field": "u.status"},
                            {"field": "u.vip_level"}
                        ]
                    },
                    "from_clause": {
                        "source": {"table": "users", "alias": "u"}
                    },
                    "where": {
                        "condition": {
                            "operator": "OR",
                            "conditions": [
                                {
                                    "operator": "AND",
                                    "conditions": [
                                        {
                                            "field": "u.status",
                                            "operator": "EQ",
                                            "value": "active"
                                        },
                                        {
                                            "field": "u.last_login",
                                            "operator": "GTE",
                                            "value": "2024-01-01"
                                        }
                                    ]
                                },
                                {
                                    "operator": "AND",
                                    "conditions": [
                                        {
                                            "field": "u.vip_level",
                                            "operator": "IN",
                                            "value": ["gold", "platinum", "diamond"]
                                        },
                                        {
                                            "operator": "OR",
                                            "conditions": [
                                                {
                                                    "field": "u.total_spent",
                                                    "operator": "GTE",
                                                    "value": 1000.0
                                                },
                                                {
                                                    "field": "u.referral_count",
                                                    "operator": "GTE",
                                                    "value": 5
                                                }
                                            ]
                                        }
                                    ]
                                }
                            ]
                        }
                    },
                    "order_by": {
                        "fields": [
                            {"field": "u.vip_level", "direction": "DESC"},
                            {"field": "u.total_spent", "direction": "DESC"}
                        ]
                    }
                },
                "data_source": "mysql_main",
                "dry_run": True
            }
        }
    
    @staticmethod
    def comprehensive_example_7() -> Dict[str, Any]:
        """综合示例7：简单CTE查询"""
        return {
            "summary": "综合示例7：简单CTE查询",
            "description": "使用Common Table Expression的查询",
            "value": {
                "query": {
                    "with_clause": {
                        "ctes": [
                            {
                                "name": "active_users",
                                "query": "SELECT id, name, email FROM users WHERE status = 'active'",
                                "recursive": False
                            }
                        ]
                    },
                    "select": {
                        "fields": [
                            {"field": "au.id"},
                            {"field": "au.name"},
                            {"field": "au.email"},
                            {"field": "COUNT(o.id)", "alias": "order_count"}
                        ]
                    },
                    "from_clause": {
                        "source": {"table": "active_users", "alias": "au"}
                    },
                    "joins": [
                        {
                            "type": "LEFT",
                            "target": {"table": "orders", "alias": "o"},
                            "on": {
                                "field": "au.id",
                                "operator": "EQ",
                                "value": {"field": "o.user_id"}
                            }
                        }
                    ],
                    "group_by": {
                        "fields": ["au.id", "au.name", "au.email"]
                    },
                    "order_by": {
                        "fields": [
                            {"field": "order_count", "direction": "DESC"}
                        ]
                    }
                },
                "data_source": "mysql_main",
                "dry_run": True
            }
        }
    
    @staticmethod
    def comprehensive_example_8() -> Dict[str, Any]:
        """综合示例8：多个CTE的复杂查询"""
        return {
            "summary": "综合示例8：多个CTE的复杂查询",
            "description": "使用多个相互引用的CTE构建复杂查询",
            "value": {
                "query": {
                    "with_clause": {
                        "ctes": [
                            {
                                "name": "user_stats",
                                "query": "SELECT user_id, COUNT(*) as order_count, SUM(total_amount) as total_spent FROM orders WHERE order_date >= '2024-01-01' GROUP BY user_id",
                                "recursive": False
                            },
                            {
                                "name": "high_value_customers",
                                "query": "SELECT us.user_id, us.order_count, us.total_spent FROM user_stats us WHERE us.total_spent >= 1000 AND us.order_count >= 5",
                                "recursive": False
                            }
                        ]
                    },
                    "select": {
                        "fields": [
                            {"field": "u.name", "alias": "customer_name"},
                            {"field": "u.email"},
                            {"field": "hvc.order_count"},
                            {"field": "hvc.total_spent"},
                            {"field": "u.vip_level"},
                            {"field": "(hvc.total_spent / hvc.order_count)", "alias": "avg_order_value"}
                        ]
                    },
                    "from_clause": {
                        "source": {"table": "high_value_customers", "alias": "hvc"}
                    },
                    "joins": [
                        {
                            "type": "INNER",
                            "target": {"table": "users", "alias": "u"},
                            "on": {
                                "field": "hvc.user_id",
                                "operator": "EQ",
                                "value": {"field": "u.id"}
                            }
                        }
                    ],
                    "where": {
                        "condition": {
                            "field": "u.status",
                            "operator": "EQ",
                            "value": "active"
                        }
                    },
                    "order_by": {
                        "fields": [
                            {"field": "hvc.total_spent", "direction": "DESC"}
                        ]
                    }
                },
                "data_source": "mysql_main", 
                "dry_run": True
            }
        }
    
    @staticmethod
    def comprehensive_example_9() -> Dict[str, Any]:
        """综合示例9：终极复杂查询"""
        return {
            "summary": "综合示例9：终极复杂查询",
            "description": "综合所有功能的最复杂查询示例",
            "value": {
                "query": {
                    "with_clause": {
                        "ctes": [
                            {
                                "name": "monthly_stats",
                                "query": "SELECT DATE_FORMAT(order_date, '%Y-%m') as order_month, user_id, COUNT(*) as monthly_orders, SUM(total_amount) as monthly_revenue FROM orders WHERE order_date >= '2024-01-01' GROUP BY DATE_FORMAT(order_date, '%Y-%m'), user_id",
                                "recursive": False
                            },
                            {
                                "name": "user_categories",
                                "query": "SELECT u.id as user_id, u.name, u.email, u.vip_level, CASE WHEN AVG(ms.monthly_revenue) >= 500 THEN 'high_spender' WHEN AVG(ms.monthly_revenue) >= 200 THEN 'medium_spender' ELSE 'low_spender' END as spending_category FROM users u LEFT JOIN monthly_stats ms ON u.id = ms.user_id WHERE u.status = 'active' GROUP BY u.id, u.name, u.email, u.vip_level",
                                "recursive": False
                            }
                        ]
                    },
                    "select": {
                        "fields": [
                            {"field": "uc.name", "alias": "customer_name"},
                            {"field": "uc.email"},
                            {"field": "uc.vip_level"},
                            {"field": "uc.spending_category"},
                            {"field": "COUNT(DISTINCT o.id)", "alias": "total_orders"},
                            {"field": "SUM(oi.quantity)", "alias": "total_items"},
                            {"field": "AVG(o.total_amount)", "alias": "avg_order_value"},
                            {"field": "SUM(o.total_amount)", "alias": "lifetime_value"},
                            {"field": "COUNT(DISTINCT p.category)", "alias": "categories_purchased"},
                            {"field": "MAX(o.order_date)", "alias": "last_order_date"}
                        ]
                    },
                    "from_clause": {
                        "source": {"table": "user_categories", "alias": "uc"}
                    },
                    "joins": [
                        {
                            "type": "LEFT",
                            "target": {"table": "orders", "alias": "o"},
                            "on": {
                                "field": "uc.user_id",
                                "operator": "EQ",
                                "value": {"field": "o.user_id"}
                            }
                        },
                        {
                            "type": "LEFT", 
                            "target": {"table": "order_items", "alias": "oi"},
                            "on": {
                                "field": "o.id",
                                "operator": "EQ",
                                "value": {"field": "oi.order_id"}
                            }
                        },
                        {
                            "type": "LEFT",
                            "target": {"table": "products", "alias": "p"},
                            "on": {
                                "field": "oi.product_id",
                                "operator": "EQ",
                                "value": {"field": "p.id"}
                            }
                        }
                    ],
                    "where": {
                        "condition": {
                            "operator": "AND",
                            "conditions": [
                                {
                                    "operator": "OR",
                                    "conditions": [
                                        {
                                            "field": "uc.spending_category",
                                            "operator": "IN",
                                            "value": ["high_spender", "medium_spender"]
                                        },
                                        {
                                            "field": "uc.vip_level",
                                            "operator": "IN",
                                            "value": ["gold", "platinum", "diamond"]
                                        }
                                    ]
                                },
                                {
                                    "operator": "OR",
                                    "conditions": [
                                        {
                                            "field": "o.order_date",
                                            "operator": "IS_NULL",
                                            "value": None
                                        },
                                        {
                                            "field": "o.order_date",
                                            "operator": "GTE",
                                            "value": "2024-01-01"
                                        }
                                    ]
                                }
                            ]
                        }
                    },
                    "group_by": {
                        "fields": ["uc.user_id", "uc.name", "uc.email", "uc.vip_level", "uc.spending_category"]
                    },
                    "having": {
                        "condition": {
                            "operator": "OR",
                            "conditions": [
                                {
                                    "field": "SUM(o.total_amount)",
                                    "operator": "IS_NULL",
                                    "value": None
                                },
                                {
                                    "field": "SUM(o.total_amount)",
                                    "operator": "GTE", 
                                    "value": 500.0
                                }
                            ]
                        }
                    },
                    "order_by": {
                        "fields": [
                            {"field": "lifetime_value", "direction": "DESC"},
                            {"field": "total_orders", "direction": "DESC"},
                            {"field": "uc.name", "direction": "ASC"}
                        ]
                    },
                    "pagination": {
                        "limit": 50,
                        "offset": 0
                    }
                },
                "data_source": "mysql_main",
                "dry_run": True,
                "timeout_seconds": 60
            }
        }


class ResponseExamples:
    """响应示例数据类。"""
    
    @staticmethod
    def successful_dry_run() -> Dict[str, Any]:
        """成功的dryRun响应示例。"""
        return {
            "summary": "成功的dryRun响应",
            "description": "dryRun模式的成功响应，包含生成的SQL",
            "value": {
                "request_id": "req_1642951234567_abc123",
                "mode": "dryRun", 
                "status": "success",
                "sql_result": {
                    "sql": "SELECT u.id, u.name AS user_name, u.email, u.created_at FROM users u WHERE u.active = ? ORDER BY u.name ASC LIMIT 10",
                    "parameters": [True],
                    "dialect": "mysql",
                    "translation_applied": False,
                    "translation_warnings": [],
                    "tables_referenced": ["users"],
                    "estimated_complexity": "low"
                },
                "processing_time": 0.045,
                "metadata": {
                    "api_version": "2.0.0",
                    "server_info": "Universal Query API v2.0.0",
                    "target_dialect": "mysql",
                    "timestamp": datetime.now().isoformat()
                }
            }
        }
    
    @staticmethod
    def successful_validation() -> Dict[str, Any]:
        """成功的验证响应示例。"""
        return {
            "summary": "成功的验证响应",
            "description": "validate模式的成功响应",
            "value": {
                "request_id": "req_1642951234567_def456",
                "mode": "validate",
                "status": "success",
                "validation_result": {
                    "is_valid": True,
                    "errors": [],
                    "warnings": [
                        "建议为大型表添加WHERE条件以提升查询性能"
                    ],
                    "syntax_valid": True,
                    "semantic_valid": True
                },
                "processing_time": 0.023,
                "metadata": {
                    "api_version": "2.0.0",
                    "server_info": "Universal Query API v2.0.0",
                    "target_dialect": "standard"
                }
            }
        }
    
    @staticmethod
    def translation_applied() -> Dict[str, Any]:
        """应用了方言转换的响应示例。"""
        return {
            "summary": "方言转换响应",
            "description": "包含MySQL到ClickHouse方言转换的响应",
            "value": {
                "request_id": "req_1642951234567_ghi789",
                "mode": "dryRun",
                "status": "success",
                "sql_result": {
                    "sql": "SELECT u.id, u.name AS user_name, COUNT(o.id) AS order_count FROM users u LEFT JOIN orders o ON u.id = o.user_id WHERE u.active = 1 GROUP BY u.id, u.name HAVING COUNT(o.id) > 5 ORDER BY order_count DESC",
                    "parameters": [],
                    "dialect": "clickhouse",
                    "translation_applied": True,
                    "translation_warnings": [
                        "ClickHouse建议在GROUP BY中包含所有SELECT的非聚合字段",
                        "布尔值被转换为整数类型(1/0)"
                    ],
                    "tables_referenced": ["users", "orders"],
                    "estimated_complexity": "medium"
                },
                "processing_time": 0.089,
                "metadata": {
                    "api_version": "2.0.0",
                    "server_info": "Universal Query API v2.0.0",
                    "target_dialect": "clickhouse",
                    "source_dialect": "mysql"
                }
            }
        }
    
    @staticmethod
    def validation_failed() -> Dict[str, Any]:
        """验证失败的响应示例。"""
        return {
            "summary": "验证失败响应",
            "description": "包含验证错误的响应",
            "value": {
                "request_id": "req_1642951234567_jkl012",
                "mode": "validate", 
                "status": "validation_failed",
                "validation_result": {
                    "is_valid": False,
                    "errors": [
                        "SELECT语句缺少必需的字段列表",
                        "FROM子句中的表名不能为空"
                    ],
                    "warnings": [],
                    "syntax_valid": False,
                    "semantic_valid": False
                },
                "processing_time": 0.015,
                "metadata": {
                    "api_version": "2.0.0",
                    "server_info": "Universal Query API v2.0.0",
                    "target_dialect": "mysql"
                }
            }
        }


class ErrorExamples:
    """错误响应示例数据类。"""
    
    @staticmethod
    def validation_error() -> Dict[str, Any]:
        """请求验证错误示例。"""
        return {
            "summary": "请求验证错误",
            "description": "请求体格式错误时的响应",
            "value": {
                "request_id": "req_1642951234567_error1",
                "status": "validation_error",
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "query.select.fields字段不能为空",
                    "field": "query.select.fields",
                    "details": {
                        "type": "missing",
                        "input": None
                    }
                },
                "errors": [
                    {
                        "code": "VALIDATION_ERROR",
                        "message": "select.fields是必需字段",
                        "field": "query.select.fields"
                    }
                ],
                "metadata": {
                    "api_version": "2.0.0",
                    "validation_errors_count": 1
                }
            }
        }
    
    @staticmethod
    def authentication_error() -> Dict[str, Any]:
        """认证错误示例。"""
        return {
            "summary": "认证失败错误",
            "description": "API密钥无效或缺失时的响应",
            "value": {
                "request_id": "req_1642951234567_error2",
                "status": "error",
                "error": {
                    "code": "UNAUTHORIZED",
                    "message": "无效的API密钥",
                    "details": {
                        "authentication_type": "api_key",
                        "header": "X-API-Key"
                    }
                },
                "metadata": {
                    "api_version": "2.0.0",
                    "timestamp": datetime.now().isoformat()
                }
            }
        }
    
    @staticmethod
    def permission_error() -> Dict[str, Any]:
        """权限错误示例。"""
        return {
            "summary": "权限不足错误",
            "description": "用户权限不足时的响应",
            "value": {
                "request_id": "req_1642951234567_error3",
                "status": "error",
                "error": {
                    "code": "FORBIDDEN",
                    "message": "Execute模式需要QUERY_EXECUTE权限",
                    "details": {
                        "required_permission": "QUERY_EXECUTE",
                        "user_permissions": ["QUERY_READ", "CONFIG_READ"]
                    }
                },
                "metadata": {
                    "api_version": "2.0.0",
                    "timestamp": datetime.now().isoformat()
                }
            }
        }
    
    @staticmethod
    def server_error() -> Dict[str, Any]:
        """服务器错误示例。"""
        return {
            "summary": "服务器内部错误",
            "description": "服务器处理请求时出现内部错误",
            "value": {
                "request_id": "req_1642951234567_error4",
                "status": "error",
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "SQL构建过程中发生内部错误",
                    "details": {
                        "error_id": "err_1642951234567_internal",
                        "component": "sql_builder"
                    }
                },
                "metadata": {
                    "api_version": "2.0.0",
                    "timestamp": datetime.now().isoformat()
                }
            }
        }


def get_request_examples() -> Dict[str, Dict[str, Any]]:
    """
    获取请求示例集合。
    
    Returns:
        请求示例字典
    """
    return {
        # 原有示例
        "simple_select": QueryExamples.simple_select(),
        "complex_join": QueryExamples.complex_join(),
        "window_functions": QueryExamples.window_functions(),
        "subquery_example": QueryExamples.subquery_example(),
        "validation_example": QueryExamples.validation_example(),
        
        # 新的综合示例（从简单到复杂的9个示例）
        "comprehensive_example_1": QueryExamples.comprehensive_example_1(),
        "comprehensive_example_2": QueryExamples.comprehensive_example_2(),
        "comprehensive_example_3": QueryExamples.comprehensive_example_3(),
        "comprehensive_example_4": QueryExamples.comprehensive_example_4(),
        "comprehensive_example_5": QueryExamples.comprehensive_example_5(),
        "comprehensive_example_6": QueryExamples.comprehensive_example_6(),
        "comprehensive_example_7": QueryExamples.comprehensive_example_7(),
        "comprehensive_example_8": QueryExamples.comprehensive_example_8(),
        "comprehensive_example_9": QueryExamples.comprehensive_example_9()
    }


def get_response_examples() -> Dict[str, Dict[str, Any]]:
    """
    获取响应示例集合。
    
    Returns:
        响应示例字典
    """
    return {
        "successful_dry_run": ResponseExamples.successful_dry_run(),
        "successful_validation": ResponseExamples.successful_validation(),
        "translation_applied": ResponseExamples.translation_applied(),
        "validation_failed": ResponseExamples.validation_failed()
    }


def get_error_examples() -> Dict[str, Dict[str, Any]]:
    """
    获取错误示例集合。
    
    Returns:
        错误示例字典
    """
    return {
        "validation_error": ErrorExamples.validation_error(),
        "authentication_error": ErrorExamples.authentication_error(),
        "permission_error": ErrorExamples.permission_error(),
        "server_error": ErrorExamples.server_error()
    }


def get_openapi_examples() -> Dict[str, Any]:
    """
    获取用于OpenAPI规范的完整示例集合。
    
    Returns:
        OpenAPI示例字典
    """
    examples = {}
    
    # 添加请求示例
    request_examples = get_request_examples()
    for name, example in request_examples.items():
        examples[f"request_{name}"] = {
            "summary": example["summary"],
            "description": example["description"],
            "value": example["value"]
        }
    
    # 添加响应示例
    response_examples = get_response_examples()
    for name, example in response_examples.items():
        examples[f"response_{name}"] = {
            "summary": example["summary"],
            "description": example["description"],
            "value": example["value"]
        }
    
    # 添加错误示例
    error_examples = get_error_examples()
    for name, example in error_examples.items():
        examples[f"error_{name}"] = {
            "summary": example["summary"],
            "description": example["description"],
            "value": example["value"]
        }
    
    return examples


# cURL命令示例
CURL_EXAMPLES = {
    "simple_query": """
# 简单查询示例
curl -X POST "http://localhost:8000/api/v1/query" \\
     -H "Content-Type: application/json" \\
     -H "X-API-Key: your-api-key-here" \\
     -d '{
       "query": {
         "select": {
           "fields": [
             {"field": "id"},
             {"field": "name", "alias": "user_name"}
           ]
         },
         "from_clause": {
           "source": {"table": "users", "alias": "u"}
         },
         "where": {
           "condition": {
             "field": "u.active",
             "operator": "EQ",
             "value": true
           }
         }
       },
       "mode": "dryRun",
       "target_dialect": "mysql"
     }'
""".strip(),
    
    "health_check": """
# 健康检查（无需认证）
curl -X GET "http://localhost:8000/api/v1/health"
""".strip(),
    
    "get_stats": """
# 获取服务统计（需要认证）
curl -X GET "http://localhost:8000/api/v1/stats" \\
     -H "X-API-Key: your-api-key-here"
""".strip(),
    
    "list_datasources": """
# 获取数据源列表
curl -X GET "http://localhost:8000/api/v1/config/datasources" \\
     -H "X-API-Key: your-api-key-here"
""".strip()
}