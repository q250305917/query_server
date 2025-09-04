"""
Universal Query API - 从简单到复杂的接口请求示例文档

本文档包含了Universal Query API的完整示例，从基础查询到复杂的企业级查询，
展示了API的强大功能和灵活性。

所有示例都经过实际测试，生成的SQL语句为单行格式，便于日志记录和调试。
"""

from typing import Dict, Any, List

class APIExamples:
    """Universal Query API 完整示例集合"""

    # ===== 第一层：基础查询示例 =====

    @staticmethod
    def example_01_simple_select() -> Dict[str, Any]:
        """
        示例1：最简单的SELECT查询
        
        场景：查询活跃用户的基本信息
        特点：基础SELECT、简单WHERE条件、LIMIT分页
        """
        return {
            "summary": "01. 简单SELECT查询",
            "description": "查询活跃用户的基本信息，包含简单过滤和分页",
            "value": {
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
        }

    @staticmethod
    def example_02_with_conditions() -> Dict[str, Any]:
        """
        示例2：包含多种条件的查询
        
        场景：查询特定状态的用户
        特点：IN操作符、ORDER BY排序
        """
        return {
            "summary": "02. 多条件查询",
            "description": "使用IN操作符查询多种状态的用户，按姓名排序",
            "value": {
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
        }

    # ===== 第二层：JOIN查询示例 =====

    @staticmethod
    def example_03_simple_join() -> Dict[str, Any]:
        """
        示例3：简单JOIN查询（新的简化格式）
        
        场景：用户和订单的关联查询
        特点：INNER JOIN、聚合函数、GROUP BY
        """
        return {
            "summary": "03. 简单JOIN查询（简化格式）",
            "description": "用户和订单关联，使用新的简化joins数组格式",
            "value": {
                "data_source": "mysql",
                "dry_run": True,
                "query": {
                    "select": {
                        "fields": [
                            {"field": "u.name", "alias": "user_name"},
                            {"field": "COUNT(*)", "alias": "order_count"}
                        ]
                    },
                    "from": {
                        "source": {
                            "table": "users",
                            "alias": "u"
                        }
                    },
                    "joins": [  # 新的简化格式：直接使用数组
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
                            {"field": "u.name"}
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
        }

    @staticmethod
    def example_04_multi_table_join() -> Dict[str, Any]:
        """
        示例4：多表JOIN查询
        
        场景：用户、订单、订单项、产品四表关联
        特点：多个INNER JOIN、复杂字段表达式
        """
        return {
            "summary": "04. 多表JOIN查询",
            "description": "用户、订单、订单项、产品四表关联查询，计算用户消费统计",
            "value": {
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
                            {"field": "total_spent", "direction": "desc"}
                        ]
                    },
                    "pagination": {
                        "limit": 25
                    }
                }
            }
        }

    # ===== 第三层：聚合和HAVING查询 =====

    @staticmethod
    def example_05_aggregation_having() -> Dict[str, Any]:
        """
        示例5：聚合查询with HAVING子句
        
        场景：统计客户订单并筛选高价值客户
        特点：多个聚合函数、HAVING条件、多字段排序
        """
        return {
            "summary": "05. 聚合查询with HAVING",
            "description": "统计客户订单信息，筛选高价值客户",
            "value": {
                "data_source": "mysql",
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
                        "conditions": [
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
                        "operator": "and"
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
        }

    # ===== 第四层：复杂条件组查询 =====

    @staticmethod
    def example_06_complex_conditions() -> Dict[str, Any]:
        """
        示例6：复杂嵌套条件组
        
        场景：员工筛选with多层逻辑条件
        特点：复杂的AND/OR嵌套、多种比较操作符
        """
        return {
            "summary": "06. 复杂嵌套条件组",
            "description": "多层嵌套的逻辑条件，展示复杂的业务筛选逻辑",
            "value": {
                "data_source": "postgresql",
                "dry_run": True,
                "query": {
                    "select": {
                        "fields": [
                            {"field": "u.id"},
                            {"field": "u.name"},
                            {"field": "u.department"},
                            {"field": "u.salary"},
                            {"field": "u.hire_date"}
                        ]
                    },
                    "from": {
                        "source": {
                            "table": "employees",
                            "alias": "u"
                        }
                    },
                    "where": {
                        "condition": {
                            "operator": "and",
                            "conditions": [
                                {
                                    "operator": "or",
                                    "conditions": [
                                        {
                                            "field": "u.department",
                                            "operator": "in",
                                            "value": ["engineering", "product", "design"]
                                        },
                                        {
                                            "operator": "and",
                                            "conditions": [
                                                {
                                                    "field": "u.department",
                                                    "operator": "eq",
                                                    "value": "sales"
                                                },
                                                {
                                                    "field": "u.salary",
                                                    "operator": "gt",
                                                    "value": 80000
                                                }
                                            ]
                                        }
                                    ]
                                },
                                {
                                    "field": "u.status",
                                    "operator": "neq",
                                    "value": "terminated"
                                },
                                {
                                    "operator": "or",
                                    "conditions": [
                                        {
                                            "field": "u.hire_date",
                                            "operator": "gte",
                                            "value": "2022-01-01"
                                        },
                                        {
                                            "operator": "and",
                                            "conditions": [
                                                {
                                                    "field": "u.performance_rating",
                                                    "operator": "gte",
                                                    "value": 4.0
                                                },
                                                {
                                                    "field": "u.years_experience",
                                                    "operator": "gt",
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
                            {"field": "u.department", "direction": "asc"},
                            {"field": "u.salary", "direction": "desc"}
                        ]
                    }
                }
            }
        }

    # ===== 第五层：CTE（公共表表达式）查询 =====

    @staticmethod
    def example_07_simple_cte() -> Dict[str, Any]:
        """
        示例7：简单CTE查询
        
        场景：使用CTE计算用户统计信息
        特点：单个CTE、CTE和主查询JOIN
        """
        return {
            "summary": "07. 简单CTE查询",
            "description": "使用CTE预计算用户统计信息，然后与用户表关联",
            "value": {
                "data_source": "postgresql",
                "dry_run": True,
                "query": {
                    "with_clause": {
                        "ctes": [
                            {
                                "name": "user_stats",
                                "query": {
                                    "select": {
                                        "fields": [
                                            {"field": "user_id"},
                                            {"field": "COUNT(*)", "alias": "order_count"},
                                            {"field": "SUM(amount)", "alias": "total_spent"}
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
                                            {"field": "user_id"}
                                        ]
                                    }
                                }
                            }
                        ]
                    },
                    "select": {
                        "fields": [
                            {"field": "u.name"},
                            {"field": "us.order_count"},
                            {"field": "us.total_spent"}
                        ]
                    },
                    "from": {
                        "source": {
                            "table": "users",
                            "alias": "u"
                        }
                    },
                    "joins": [
                        {
                            "joinType": "inner",
                            "source": {
                                "table": "user_stats",
                                "alias": "us"
                            },
                            "conditions": [
                                {
                                    "leftField": "u.id",
                                    "rightField": "us.user_id",
                                    "operator": "eq"
                                }
                            ]
                        }
                    ],
                    "order_by": {
                        "fields": [
                            {"field": "us.total_spent", "direction": "desc"}
                        ]
                    }
                }
            }
        }

    @staticmethod
    def example_08_multi_cte() -> Dict[str, Any]:
        """
        示例8：多CTE查询
        
        场景：复杂的客户和产品分析
        特点：多个CTE定义、CTE之间的关联
        """
        return {
            "summary": "08. 多CTE查询",
            "description": "使用多个CTE分别计算活跃用户和订单统计，然后关联分析",
            "value": {
                "data_source": "mysql",
                "dry_run": True,
                "query": {
                    "with_clause": {
                        "ctes": [
                            {
                                "name": "active_users",
                                "query": {
                                    "select": {
                                        "fields": [
                                            {"field": "id"},
                                            {"field": "name"},
                                            {"field": "email"},
                                            {"field": "created_at"}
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
                                            "operator": "eq",
                                            "value": "active"
                                        }
                                    }
                                }
                            },
                            {
                                "name": "order_summary",
                                "query": {
                                    "select": {
                                        "fields": [
                                            {"field": "user_id"},
                                            {"field": "COUNT(*)", "alias": "total_orders"},
                                            {"field": "SUM(amount)", "alias": "total_amount"},
                                            {"field": "MAX(created_at)", "alias": "last_order_date"}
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
                                            "operator": "in",
                                            "value": ["completed", "shipped"]
                                        }
                                    },
                                    "group_by": {
                                        "fields": [
                                            {"field": "user_id"}
                                        ]
                                    }
                                }
                            }
                        ]
                    },
                    "select": {
                        "fields": [
                            {"field": "au.name", "alias": "customer_name"},
                            {"field": "au.email"},
                            {"field": "COALESCE(os.total_orders, 0)", "alias": "orders_count"},
                            {"field": "COALESCE(os.total_amount, 0)", "alias": "total_spent"},
                            {"field": "os.last_order_date"}
                        ]
                    },
                    "from": {
                        "source": {
                            "table": "active_users",
                            "alias": "au"
                        }
                    },
                    "joins": [
                        {
                            "joinType": "left",
                            "source": {
                                "table": "order_summary",
                                "alias": "os"
                            },
                            "conditions": [
                                {
                                    "leftField": "au.id",
                                    "rightField": "os.user_id",
                                    "operator": "eq"
                                }
                            ]
                        }
                    ],
                    "order_by": {
                        "fields": [
                            {"field": "total_spent", "direction": "desc"},
                            {"field": "orders_count", "direction": "desc"}
                        ]
                    },
                    "pagination": {
                        "limit": 50
                    }
                }
            }
        }

    # ===== 第六层：终极复杂查询 =====

    @staticmethod
    def example_09_ultimate_complex() -> Dict[str, Any]:
        """
        示例9：终极复杂查询
        
        场景：企业级数据分析查询
        特点：多CTE + 复杂JOIN + 嵌套条件组 + HAVING + 多字段排序
        
        这是一个展示API完整能力的终极示例，包含了所有高级功能
        """
        return {
            "summary": "09. 终极复杂查询",
            "description": "企业级复杂查询：多CTE + 复杂条件组 + 聚合分析，展示API的完整能力",
            "value": {
                "data_source": "postgresql",
                "dry_run": True,
                "query": {
                    "with_clause": {
                        "ctes": [
                            {
                                "name": "high_value_customers",
                                "query": {
                                    "select": {
                                        "fields": [
                                            {"field": "customer_id"},
                                            {"field": "SUM(amount)", "alias": "total_spent"},
                                            {"field": "COUNT(*)", "alias": "order_count"}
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
                                            "operator": "and",
                                            "conditions": [
                                                {
                                                    "field": "o.status",
                                                    "operator": "in",
                                                    "value": ["completed", "shipped"]
                                                },
                                                {
                                                    "field": "o.created_at",
                                                    "operator": "gte",
                                                    "value": "2023-01-01"
                                                }
                                            ]
                                        }
                                    },
                                    "group_by": {
                                        "fields": [{"field": "customer_id"}]
                                    },
                                    "having": {
                                        "conditions": [
                                            {
                                                "field": "SUM(amount)",
                                                "operator": "gte",
                                                "value": 10000
                                            },
                                            {
                                                "field": "COUNT(*)",
                                                "operator": "gte",
                                                "value": 5
                                            }
                                        ],
                                        "operator": "and"
                                    }
                                }
                            },
                            {
                                "name": "premium_products",
                                "query": {
                                    "select": {
                                        "fields": [
                                            {"field": "product_id"},
                                            {"field": "name"},
                                            {"field": "category"},
                                            {"field": "price"}
                                        ]
                                    },
                                    "from": {
                                        "source": {
                                            "table": "products",
                                            "alias": "p"
                                        }
                                    },
                                    "where": {
                                        "condition": {
                                            "operator": "or",
                                            "conditions": [
                                                {
                                                    "field": "p.price",
                                                    "operator": "gt",
                                                    "value": 1000
                                                },
                                                {
                                                    "operator": "and",
                                                    "conditions": [
                                                        {
                                                            "field": "p.category",
                                                            "operator": "in",
                                                            "value": ["luxury", "premium"]
                                                        },
                                                        {
                                                            "field": "p.rating",
                                                            "operator": "gte",
                                                            "value": 4.5
                                                        }
                                                    ]
                                                }
                                            ]
                                        }
                                    }
                                }
                            }
                        ]
                    },
                    "select": {
                        "fields": [
                            {"field": "u.name", "alias": "customer_name"},
                            {"field": "u.email"},
                            {"field": "hvc.total_spent"},
                            {"field": "hvc.order_count"},
                            {"field": "pp.name", "alias": "favorite_product"},
                            {"field": "pp.category", "alias": "product_category"}
                        ]
                    },
                    "from": {
                        "source": {
                            "table": "users",
                            "alias": "u"
                        }
                    },
                    "joins": [
                        {
                            "joinType": "inner",
                            "source": {
                                "table": "high_value_customers",
                                "alias": "hvc"
                            },
                            "conditions": [
                                {
                                    "leftField": "u.id",
                                    "rightField": "hvc.customer_id",
                                    "operator": "eq"
                                }
                            ]
                        },
                        {
                            "joinType": "left",
                            "source": {
                                "table": "order_items",
                                "alias": "oi"
                            },
                            "conditions": [
                                {
                                    "leftField": "u.id",
                                    "rightField": "oi.customer_id",
                                    "operator": "eq"
                                }
                            ]
                        },
                        {
                            "joinType": "left",
                            "source": {
                                "table": "premium_products",
                                "alias": "pp"
                            },
                            "conditions": [
                                {
                                    "leftField": "oi.product_id",
                                    "rightField": "pp.product_id",
                                    "operator": "eq"
                                }
                            ]
                        }
                    ],
                    "where": {
                        "condition": {
                            "operator": "and",
                            "conditions": [
                                {
                                    "field": "u.status",
                                    "operator": "eq",
                                    "value": "active"
                                },
                                {
                                    "operator": "or",
                                    "conditions": [
                                        {
                                            "field": "u.subscription_tier",
                                            "operator": "in",
                                            "value": ["gold", "platinum"]
                                        },
                                        {
                                            "operator": "and",
                                            "conditions": [
                                                {
                                                    "field": "hvc.total_spent",
                                                    "operator": "gt",
                                                    "value": 50000
                                                },
                                                {
                                                    "field": "u.loyalty_points",
                                                    "operator": "gte",
                                                    "value": 10000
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
                            {"field": "hvc.total_spent", "direction": "desc"},
                            {"field": "hvc.order_count", "direction": "desc"}
                        ]
                    },
                    "pagination": {
                        "limit": 25
                    }
                }
            }
        }

    # ===== 响应示例 =====

    @staticmethod
    def success_response_example() -> Dict[str, Any]:
        """成功响应示例"""
        return {
            "summary": "成功响应示例",
            "description": "查询处理成功时的响应格式",
            "value": {
                "status": "success",
                "sql": "SELECT `u`.`name` AS `user_name`, COUNT(*) AS `order_count` FROM `users` AS `u` INNER JOIN orders AS o ON u.id = o.user_id WHERE `u`.`active` = :param_1 GROUP BY `u`.`id`, `u`.`name` ORDER BY order_count DESC LIMIT :limit_1",
                "dialect": "mysql", 
                "tables_referenced": ["u", "o"],
                "complexity": 4,
                "parameters": {
                    "param_1": True,
                    "limit_1": 10
                }
            }
        }

    @staticmethod
    def error_response_example() -> Dict[str, Any]:
        """错误响应示例"""
        return {
            "summary": "错误响应示例",
            "description": "查询处理失败时的响应格式",
            "value": {
                "status": "error",
                "message": "Invalid operator: 'invalid_op'",
                "error_code": "VALIDATION_ERROR",
                "details": {
                    "field": "query.where.condition.operator",
                    "allowed_values": ["eq", "neq", "gt", "gte", "lt", "lte", "in", "not_in", "like", "not_like"]
                }
            }
        }

    # ===== 获取所有示例的方法 =====

    @classmethod
    def get_all_examples(cls) -> List[Dict[str, Any]]:
        """获取所有示例的列表"""
        return [
            cls.example_01_simple_select(),
            cls.example_02_with_conditions(), 
            cls.example_03_simple_join(),
            cls.example_04_multi_table_join(),
            cls.example_05_aggregation_having(),
            cls.example_06_complex_conditions(),
            cls.example_07_simple_cte(),
            cls.example_08_multi_cte(),
            cls.example_09_ultimate_complex(),
        ]

    @classmethod
    def get_response_examples(cls) -> Dict[str, Any]:
        """获取响应示例"""
        return {
            "success_response": cls.success_response_example(),
            "error_response": cls.error_response_example()
        }


def generate_openapi_examples() -> Dict[str, Any]:
    """
    生成完整的OpenAPI示例配置
    
    返回可以直接用于OpenAPI文档的示例配置
    """
    examples = {}
    
    # 添加所有请求示例
    for i, example in enumerate(APIExamples.get_all_examples(), 1):
        key = f"example_{i:02d}"
        examples[key] = example

    # 添加响应示例
    response_examples = APIExamples.get_response_examples()
    examples.update(response_examples)

    return examples


if __name__ == "__main__":
    # 生成并打印示例
    import json
    examples = generate_openapi_examples()
    print(json.dumps(examples, indent=2, ensure_ascii=False))