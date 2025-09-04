"""
JOIN Query Demonstration

Epic 3 Story 3.1: 复杂JOIN查询支持
Complete demonstration of all JOIN features including:
- All JOIN types (INNER, LEFT, RIGHT, FULL, CROSS)
- Multi-table JOINs
- Complex conditions
- ClickHouse GLOBAL JOINs
- Performance optimization
"""

import json
from typing import Dict, Any, List


class JoinQueryDemo:
    """Demonstration of JOIN query capabilities."""
    
    def __init__(self):
        """Initialize demo with sample query templates."""
        self.examples = {}
        self._initialize_examples()
    
    def _initialize_examples(self):
        """Initialize all JOIN examples."""
        
        # Basic JOIN types
        self.examples["inner_join"] = self._inner_join_example()
        self.examples["left_join"] = self._left_join_example()
        self.examples["right_join"] = self._right_join_example()
        self.examples["full_join"] = self._full_join_example()
        self.examples["cross_join"] = self._cross_join_example()
        
        # Advanced scenarios
        self.examples["multi_table"] = self._multi_table_join_example()
        self.examples["complex_conditions"] = self._complex_conditions_example()
        self.examples["expression_joins"] = self._expression_joins_example()
        self.examples["clickhouse_global"] = self._clickhouse_global_example()
        self.examples["self_join"] = self._self_join_example()
        
        # Real-world scenarios
        self.examples["ecommerce_analysis"] = self._ecommerce_analysis_example()
        self.examples["user_activity"] = self._user_activity_example()
        self.examples["financial_reporting"] = self._financial_reporting_example()
    
    def _inner_join_example(self) -> Dict[str, Any]:
        """Basic INNER JOIN example."""
        return {
            "name": "Basic INNER JOIN",
            "description": "Join users with their orders",
            "query": {
                "select": {
                    "fields": [
                        {"field": "u.id", "alias": "user_id"},
                        {"field": "u.name", "alias": "customer_name"},
                        {"field": "u.email"},
                        {"field": "o.order_id"},
                        {"field": "o.order_date"},
                        {"field": "o.total_amount"}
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
                            "join_type": "inner",
                            "source": {
                                "table": "orders",
                                "alias": "o"
                            },
                            "conditions": [
                                {
                                    "left_field": "u.id",
                                    "right_field": "o.user_id",
                                    "operator": "eq"
                                }
                            ]
                        }
                    ]
                },
                "where": {
                    "conditions": [
                        {
                            "field": "o.status",
                            "operator": "eq",
                            "value": "completed"
                        }
                    ]
                },
                "order_by": {
                    "fields": [
                        {"field": "o.order_date", "direction": "desc"}
                    ]
                }
            },
            "data_source": "ecommerce_db",
            "expected_sql": """
SELECT 
    `u`.`id` AS `user_id`,
    `u`.`name` AS `customer_name`,
    `u`.`email`,
    `o`.`order_id`,
    `o`.`order_date`,
    `o`.`total_amount`
FROM `users` AS `u`
INNER JOIN `orders` AS `o` ON `u`.`id` = `o`.`user_id`
WHERE `o`.`status` = :where_1
ORDER BY `o`.`order_date` DESC
            """.strip()
        }
    
    def _left_join_example(self) -> Dict[str, Any]:
        """LEFT JOIN with optional data."""
        return {
            "name": "LEFT OUTER JOIN",
            "description": "Get all users with optional profile information",
            "query": {
                "select": {
                    "fields": [
                        {"field": "u.id"},
                        {"field": "u.username"},
                        {"field": "u.email"},
                        {"field": "p.first_name"},
                        {"field": "p.last_name"},
                        {"field": "p.bio"},
                        {"field": "p.avatar_url"},
                        {"field": "CASE WHEN p.id IS NULL THEN 'No Profile' ELSE 'Has Profile' END", "alias": "profile_status"}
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
                            "join_type": "left",
                            "source": {
                                "table": "user_profiles",
                                "alias": "p"
                            },
                            "conditions": [
                                {
                                    "left_field": "u.id",
                                    "right_field": "p.user_id"
                                }
                            ]
                        }
                    ]
                },
                "where": {
                    "conditions": [
                        {
                            "field": "u.active",
                            "operator": "eq",
                            "value": True
                        }
                    ]
                }
            },
            "data_source": "user_management"
        }
    
    def _multi_table_join_example(self) -> Dict[str, Any]:
        """Complex multi-table JOIN scenario."""
        return {
            "name": "Multi-Table JOIN Chain",
            "description": "Join users -> orders -> order_items -> products -> categories",
            "query": {
                "select": {
                    "fields": [
                        {"field": "u.name", "alias": "customer"},
                        {"field": "o.order_id"},
                        {"field": "o.order_date"},
                        {"field": "p.product_name"},
                        {"field": "c.category_name"},
                        {"field": "oi.quantity"},
                        {"field": "oi.unit_price"},
                        {"field": "oi.quantity * oi.unit_price", "alias": "line_total"},
                        {"field": "COUNT(DISTINCT o.order_id) OVER (PARTITION BY u.id)", "alias": "customer_order_count"}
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
                            "join_type": "inner",
                            "source": {
                                "table": "orders",
                                "alias": "o"
                            },
                            "conditions": [
                                {"left_field": "u.id", "right_field": "o.user_id"}
                            ]
                        },
                        {
                            "join_type": "inner",
                            "source": {
                                "table": "order_items",
                                "alias": "oi"
                            },
                            "conditions": [
                                {"left_field": "o.id", "right_field": "oi.order_id"}
                            ]
                        },
                        {
                            "join_type": "inner",
                            "source": {
                                "table": "products",
                                "alias": "p"
                            },
                            "conditions": [
                                {"left_field": "oi.product_id", "right_field": "p.id"}
                            ]
                        },
                        {
                            "join_type": "left",
                            "source": {
                                "table": "categories",
                                "alias": "c"
                            },
                            "conditions": [
                                {"left_field": "p.category_id", "right_field": "c.id"}
                            ]
                        }
                    ]
                },
                "where": {
                    "conditions": [
                        {
                            "field": "o.order_date",
                            "operator": "gte",
                            "value": "2024-01-01"
                        },
                        {
                            "field": "o.status",
                            "operator": "in",
                            "value": ["completed", "shipped"]
                        }
                    ]
                },
                "order_by": {
                    "fields": [
                        {"field": "u.name", "direction": "asc"},
                        {"field": "o.order_date", "direction": "desc"}
                    ]
                }
            },
            "data_source": "sales_analytics"
        }
    
    def _complex_conditions_example(self) -> Dict[str, Any]:
        """JOIN with complex conditions and expressions."""
        return {
            "name": "Complex JOIN Conditions",
            "description": "Multiple conditions with different operators",
            "query": {
                "select": {
                    "fields": [
                        {"field": "e.event_name"},
                        {"field": "e.event_date"},
                        {"field": "e.attendees"},
                        {"field": "v.venue_name"},
                        {"field": "v.capacity"},
                        {"field": "v.city"}
                    ]
                },
                "from": {
                    "source": {
                        "table": "events",
                        "alias": "e"
                    }
                },
                "joins": {
                    "joins": [
                        {
                            "join_type": "inner",
                            "source": {
                                "table": "venues",
                                "alias": "v"
                            },
                            "conditions": [
                                {
                                    "left_field": "e.venue_id",
                                    "right_field": "v.id",
                                    "operator": "eq"
                                },
                                {
                                    "left_field": "e.attendees",
                                    "right_field": "v.capacity",
                                    "operator": "lte"
                                }
                            ],
                            "additional_conditions": [
                                {
                                    "field": "v.active",
                                    "operator": "eq",
                                    "value": True
                                },
                                {
                                    "field": "v.city",
                                    "operator": "in",
                                    "value": ["New York", "Los Angeles", "Chicago"]
                                }
                            ]
                        }
                    ]
                }
            },
            "data_source": "event_management"
        }
    
    def _expression_joins_example(self) -> Dict[str, Any]:
        """JOINs using expressions and functions."""
        return {
            "name": "Expression-Based JOINs",
            "description": "Using expressions and functions in JOIN conditions",
            "query": {
                "select": {
                    "fields": [
                        {"field": "s.sale_id"},
                        {"field": "s.customer_email"},
                        {"field": "c.customer_name"},
                        {"field": "s.region_code"},
                        {"field": "r.region_name"},
                        {"field": "s.sale_amount"}
                    ]
                },
                "from": {
                    "source": {
                        "table": "sales",
                        "alias": "s"
                    }
                },
                "joins": {
                    "joins": [
                        {
                            "join_type": "left",
                            "source": {
                                "table": "customers",
                                "alias": "c"
                            },
                            "conditions": [
                                {
                                    "left_field": "LOWER(TRIM(s.customer_email))",
                                    "right_field": "LOWER(c.email)",
                                    "operator": "eq"
                                }
                            ]
                        },
                        {
                            "join_type": "inner",
                            "source": {
                                "table": "regions",
                                "alias": "r"
                            },
                            "conditions": [
                                {
                                    "left_field": "COALESCE(s.region_code, 'DEFAULT')",
                                    "right_field": "UPPER(r.code)",
                                    "operator": "eq"
                                }
                            ]
                        }
                    ]
                }
            },
            "data_source": "sales_system"
        }
    
    def _clickhouse_global_example(self) -> Dict[str, Any]:
        """ClickHouse GLOBAL JOIN for distributed tables."""
        return {
            "name": "ClickHouse GLOBAL JOIN",
            "description": "Distributed table JOIN with GLOBAL modifier",
            "query": {
                "select": {
                    "fields": [
                        {"field": "l.timestamp"},
                        {"field": "l.user_id"},
                        {"field": "l.action"},
                        {"field": "l.ip_address"},
                        {"field": "u.username"},
                        {"field": "u.email"},
                        {"field": "u.user_type"}
                    ]
                },
                "from": {
                    "source": {
                        "table": "distributed_access_logs",
                        "alias": "l"
                    }
                },
                "joins": {
                    "joins": [
                        {
                            "join_type": "inner",
                            "source": {
                                "table": "users",
                                "alias": "u"
                            },
                            "conditions": [
                                {
                                    "left_field": "l.user_id",
                                    "right_field": "u.id"
                                }
                            ],
                            "is_global": true
                        }
                    ]
                },
                "where": {
                    "conditions": [
                        {
                            "field": "l.timestamp",
                            "operator": "gte",
                            "value": "2024-01-01 00:00:00"
                        },
                        {
                            "field": "l.action",
                            "operator": "in",
                            "value": ["login", "purchase", "admin_action"]
                        }
                    ]
                },
                "order_by": {
                    "fields": [
                        {"field": "l.timestamp", "direction": "desc"}
                    ]
                },
                "pagination": {
                    "limit": 10000
                }
            },
            "data_source": "clickhouse_cluster",
            "expected_sql": """
SELECT 
    `l`.`timestamp`,
    `l`.`user_id`,
    `l`.`action`,
    `l`.`ip_address`,
    `u`.`username`,
    `u`.`email`,
    `u`.`user_type`
FROM `distributed_access_logs` AS `l`
GLOBAL INNER JOIN `users` AS `u` ON `l`.`user_id` = `u`.`id`
WHERE `l`.`timestamp` >= :where_1 
  AND `l`.`action` IN (:where_2)
ORDER BY `l`.`timestamp` DESC
LIMIT :limit_1
            """.strip()
        }
    
    def _self_join_example(self) -> Dict[str, Any]:
        """Self-JOIN example for hierarchical data."""
        return {
            "name": "Self JOIN (Hierarchical Data)",
            "description": "Employee-manager relationship using self JOIN",
            "query": {
                "select": {
                    "fields": [
                        {"field": "e.employee_id"},
                        {"field": "e.name", "alias": "employee_name"},
                        {"field": "e.position"},
                        {"field": "e.salary"},
                        {"field": "m.name", "alias": "manager_name"},
                        {"field": "m.position", "alias": "manager_position"},
                        {"field": "d.department_name"}
                    ]
                },
                "from": {
                    "source": {
                        "table": "employees",
                        "alias": "e"
                    }
                },
                "joins": {
                    "joins": [
                        {
                            "join_type": "left",
                            "source": {
                                "table": "employees",
                                "alias": "m"
                            },
                            "conditions": [
                                {
                                    "left_field": "e.manager_id",
                                    "right_field": "m.employee_id"
                                }
                            ]
                        },
                        {
                            "join_type": "inner",
                            "source": {
                                "table": "departments",
                                "alias": "d"
                            },
                            "conditions": [
                                {
                                    "left_field": "e.department_id",
                                    "right_field": "d.id"
                                }
                            ]
                        }
                    ]
                },
                "order_by": {
                    "fields": [
                        {"field": "d.department_name", "direction": "asc"},
                        {"field": "e.name", "direction": "asc"}
                    ]
                }
            },
            "data_source": "hr_system"
        }
    
    def _ecommerce_analysis_example(self) -> Dict[str, Any]:
        """Real-world e-commerce analytics query."""
        return {
            "name": "E-commerce Customer Analysis",
            "description": "Comprehensive customer purchase analysis",
            "query": {
                "select": {
                    "fields": [
                        {"field": "c.customer_id"},
                        {"field": "c.customer_name"},
                        {"field": "c.email"},
                        {"field": "c.registration_date"},
                        {"field": "COUNT(DISTINCT o.order_id)", "alias": "total_orders"},
                        {"field": "SUM(o.total_amount)", "alias": "lifetime_value"},
                        {"field": "AVG(o.total_amount)", "alias": "avg_order_value"},
                        {"field": "MAX(o.order_date)", "alias": "last_order_date"},
                        {"field": "COUNT(DISTINCT p.category_id)", "alias": "categories_purchased"},
                        {"field": "STRING_AGG(DISTINCT cat.category_name, ', ')", "alias": "favorite_categories"}
                    ]
                },
                "from": {
                    "source": {
                        "table": "customers",
                        "alias": "c"
                    }
                },
                "joins": {
                    "joins": [
                        {
                            "join_type": "left",
                            "source": {
                                "table": "orders",
                                "alias": "o"
                            },
                            "conditions": [
                                {"left_field": "c.customer_id", "right_field": "o.customer_id"}
                            ],
                            "additional_conditions": [
                                {"field": "o.status", "operator": "eq", "value": "completed"}
                            ]
                        },
                        {
                            "join_type": "left",
                            "source": {
                                "table": "order_items",
                                "alias": "oi"
                            },
                            "conditions": [
                                {"left_field": "o.order_id", "right_field": "oi.order_id"}
                            ]
                        },
                        {
                            "join_type": "left",
                            "source": {
                                "table": "products",
                                "alias": "p"
                            },
                            "conditions": [
                                {"left_field": "oi.product_id", "right_field": "p.product_id"}
                            ]
                        },
                        {
                            "join_type": "left",
                            "source": {
                                "table": "categories",
                                "alias": "cat"
                            },
                            "conditions": [
                                {"left_field": "p.category_id", "right_field": "cat.category_id"}
                            ]
                        }
                    ]
                },
                "where": {
                    "conditions": [
                        {
                            "field": "c.registration_date",
                            "operator": "gte",
                            "value": "2023-01-01"
                        }
                    ]
                },
                "order_by": {
                    "fields": [
                        {"field": "lifetime_value", "direction": "desc", "nulls_first": false}
                    ]
                },
                "pagination": {
                    "limit": 100
                }
            },
            "data_source": "analytics_warehouse"
        }
    
    def _user_activity_example(self) -> Dict[str, Any]:
        """User activity analysis with time-based JOINs."""
        return {
            "name": "User Activity Analysis",
            "description": "Analyze user sessions and activities",
            "query": {
                "select": {
                    "fields": [
                        {"field": "u.user_id"},
                        {"field": "u.username"},
                        {"field": "s.session_start"},
                        {"field": "s.session_end"},
                        {"field": "s.duration_minutes"},
                        {"field": "COUNT(a.activity_id)", "alias": "activity_count"},
                        {"field": "STRING_AGG(a.activity_type, ',' ORDER BY a.timestamp)", "alias": "activity_sequence"}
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
                            "join_type": "inner",
                            "source": {
                                "table": "user_sessions",
                                "alias": "s"
                            },
                            "conditions": [
                                {"left_field": "u.user_id", "right_field": "s.user_id"}
                            ],
                            "additional_conditions": [
                                {"field": "s.session_start", "operator": "gte", "value": "2024-01-01"},
                                {"field": "s.duration_minutes", "operator": "gte", "value": 5}
                            ]
                        },
                        {
                            "join_type": "left",
                            "source": {
                                "table": "activities",
                                "alias": "a"
                            },
                            "conditions": [
                                {"left_field": "s.session_id", "right_field": "a.session_id"},
                                {"left_field": "a.timestamp", "right_field": "s.session_start", "operator": "gte"},
                                {"left_field": "a.timestamp", "right_field": "s.session_end", "operator": "lte"}
                            ]
                        }
                    ]
                }
            },
            "data_source": "user_analytics"
        }
    
    def _financial_reporting_example(self) -> Dict[str, Any]:
        """Financial reporting with FULL OUTER JOIN."""
        return {
            "name": "Financial Reporting",
            "description": "Monthly revenue vs expenses report",
            "query": {
                "select": {
                    "fields": [
                        {"field": "COALESCE(r.month, e.month)", "alias": "month"},
                        {"field": "COALESCE(r.total_revenue, 0)", "alias": "revenue"},
                        {"field": "COALESCE(e.total_expenses, 0)", "alias": "expenses"},
                        {"field": "COALESCE(r.total_revenue, 0) - COALESCE(e.total_expenses, 0)", "alias": "profit"}
                    ]
                },
                "from": {
                    "source": {
                        "subquery": {
                            "select": {
                                "fields": [
                                    {"field": "DATE_TRUNC('month', order_date)", "alias": "month"},
                                    {"field": "SUM(total_amount)", "alias": "total_revenue"}
                                ]
                            },
                            "from": {
                                "source": {"table": "orders"}
                            },
                            "where": {
                                "conditions": [
                                    {"field": "status", "operator": "eq", "value": "completed"}
                                ]
                            }
                        },
                        "alias": "r"
                    }
                },
                "joins": {
                    "joins": [
                        {
                            "join_type": "full",
                            "source": {
                                "subquery": {
                                    "select": {
                                        "fields": [
                                            {"field": "DATE_TRUNC('month', expense_date)", "alias": "month"},
                                            {"field": "SUM(amount)", "alias": "total_expenses"}
                                        ]
                                    },
                                    "from": {
                                        "source": {"table": "expenses"}
                                    }
                                },
                                "alias": "e"
                            },
                            "conditions": [
                                {"left_field": "r.month", "right_field": "e.month"}
                            ]
                        }
                    ]
                },
                "order_by": {
                    "fields": [
                        {"field": "month", "direction": "asc"}
                    ]
                }
            },
            "data_source": "financial_db"
        }
    
    def _full_join_example(self) -> Dict[str, Any]:
        """FULL OUTER JOIN example."""
        return {
            "name": "FULL OUTER JOIN",
            "description": "Data reconciliation between two systems",
            "query": {
                "select": {
                    "fields": [
                        {"field": "COALESCE(sys1.id, sys2.id)", "alias": "record_id"},
                        {"field": "sys1.value", "alias": "system1_value"},
                        {"field": "sys2.value", "alias": "system2_value"},
                        {"field": "CASE WHEN sys1.id IS NULL THEN 'Missing in System 1' WHEN sys2.id IS NULL THEN 'Missing in System 2' ELSE 'Present in Both' END", "alias": "status"}
                    ]
                },
                "from": {
                    "source": {
                        "table": "system1_data",
                        "alias": "sys1"
                    }
                },
                "joins": {
                    "joins": [
                        {
                            "join_type": "full",
                            "source": {
                                "table": "system2_data",
                                "alias": "sys2"
                            },
                            "conditions": [
                                {"left_field": "sys1.id", "right_field": "sys2.id"}
                            ]
                        }
                    ]
                }
            },
            "data_source": "data_reconciliation"
        }
    
    def _cross_join_example(self) -> Dict[str, Any]:
        """CROSS JOIN example."""
        return {
            "name": "CROSS JOIN",
            "description": "Generate all product-category combinations",
            "query": {
                "select": {
                    "fields": [
                        {"field": "p.product_name"},
                        {"field": "p.base_price"},
                        {"field": "c.category_name"},
                        {"field": "c.markup_percentage"},
                        {"field": "p.base_price * (1 + c.markup_percentage / 100)", "alias": "final_price"}
                    ]
                },
                "from": {
                    "source": {
                        "table": "base_products",
                        "alias": "p"
                    }
                },
                "joins": {
                    "joins": [
                        {
                            "join_type": "cross",
                            "source": {
                                "table": "pricing_categories",
                                "alias": "c"
                            }
                        }
                    ]
                },
                "where": {
                    "conditions": [
                        {"field": "p.active", "operator": "eq", "value": true},
                        {"field": "c.active", "operator": "eq", "value": true}
                    ]
                }
            },
            "data_source": "pricing_system"
        }
    
    def get_example(self, name: str) -> Dict[str, Any]:
        """Get specific example by name."""
        return self.examples.get(name, {})
    
    def list_examples(self) -> List[str]:
        """List all available examples."""
        return list(self.examples.keys())
    
    def print_example(self, name: str, format_json: bool = True):
        """Print example query in formatted JSON."""
        example = self.get_example(name)
        if not example:
            print(f"Example '{name}' not found.")
            return
        
        print(f"\\n{'='*60}")
        print(f"Example: {example['name']}")
        print(f"{'='*60}")
        print(f"Description: {example['description']}")
        print(f"Data Source: {example['query'].get('data_source', 'Not specified')}")
        
        if format_json:
            print("\\nQuery JSON:")
            print(json.dumps(example['query'], indent=2))
        
        if 'expected_sql' in example:
            print("\\nExpected SQL Output:")
            print(example['expected_sql'])
    
    def generate_all_examples(self, output_file: str = None):
        """Generate all examples to a file or stdout."""
        output = []
        
        for name in self.list_examples():
            example = self.get_example(name)
            output.append(f"# {example['name']}")
            output.append(f"# {example['description']}")
            output.append("")
            output.append(json.dumps({
                "query": example['query'],
                "data_source": example.get('data_source', 'default')
            }, indent=2))
            output.append("")
            output.append("-" * 80)
            output.append("")
        
        result = "\\n".join(output)
        
        if output_file:
            with open(output_file, 'w') as f:
                f.write(result)
            print(f"Examples written to {output_file}")
        else:
            print(result)


def main():
    """Demonstrate JOIN query capabilities."""
    demo = JoinQueryDemo()
    
    print("JOIN Query Demonstration")
    print("Epic 3 Story 3.1: 复杂JOIN查询支持")
    print("=" * 60)
    
    # Show available examples
    print("\\nAvailable Examples:")
    for i, name in enumerate(demo.list_examples(), 1):
        example = demo.get_example(name)
        print(f"{i:2d}. {example['name']}")
    
    # Show a few key examples
    key_examples = [
        "inner_join",
        "multi_table", 
        "clickhouse_global",
        "ecommerce_analysis"
    ]
    
    for example_name in key_examples:
        demo.print_example(example_name, format_json=False)
    
    print("\\n" + "="*60)
    print("✅ JOIN functionality demonstration complete!")
    print("\\nFeatures demonstrated:")
    print("- All JOIN types (INNER, LEFT, RIGHT, FULL, CROSS)")
    print("- Multi-table JOIN chains")
    print("- Complex JOIN conditions")
    print("- Expression-based JOINs")
    print("- ClickHouse GLOBAL JOINs")
    print("- Self JOINs for hierarchical data")
    print("- Real-world business scenarios")


if __name__ == "__main__":
    main()