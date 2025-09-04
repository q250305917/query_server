#!/usr/bin/env python3
"""
聚合功能使用示例

展示如何使用GROUP BY、HAVING和聚合函数构建各种查询
"""

def example_basic_aggregation():
    """基础聚合查询示例"""
    print("=== 基础聚合查询示例 ===")
    
    # 示例1: 按类别统计产品数量
    print("1. 按类别统计产品数量")
    print("JSON请求:")
    basic_query = {
        "query": {
            "select": {
                "fields": [
                    {"field": "category"},
                    {"function": "count", "alias": "product_count"}
                ]
            },
            "from": {"table": {"name": "products"}},
            "group_by": {
                "fields": [{"field": "category"}]
            }
        },
        "data_source": "mysql_main"
    }
    print_json_example(basic_query)
    
    print("生成的SQL:")
    print("SELECT `category`, COUNT(*) AS `product_count`")
    print("FROM `products`")
    print("GROUP BY `category`")
    print()

def example_multiple_aggregates():
    """多重聚合函数示例"""
    print("=== 多重聚合函数示例 ===")
    
    print("2. 销售统计报告")
    print("JSON请求:")
    sales_query = {
        "query": {
            "select": {
                "fields": [
                    {"field": "region"},
                    {"function": "count", "alias": "order_count"},
                    {"function": "sum", "field": "amount", "alias": "total_revenue"},
                    {"function": "avg", "field": "amount", "alias": "avg_order_value"},
                    {"function": "min", "field": "amount", "alias": "min_order"},
                    {"function": "max", "field": "amount", "alias": "max_order"}
                ]
            },
            "from": {"table": {"name": "orders"}},
            "group_by": {
                "fields": [{"field": "region"}]
            },
            "order_by": {
                "fields": [{"field": "total_revenue", "direction": "desc"}]
            }
        },
        "data_source": "clickhouse_analytics"
    }
    print_json_example(sales_query)
    
    print("生成的SQL:")
    print("SELECT `region`, COUNT(*) AS `order_count`, SUM(`amount`) AS `total_revenue`,")
    print("       AVG(`amount`) AS `avg_order_value`, MIN(`amount`) AS `min_order`,")
    print("       MAX(`amount`) AS `max_order`")
    print("FROM `orders`")
    print("GROUP BY `region`")
    print("ORDER BY `total_revenue` DESC")
    print()

def example_having_conditions():
    """HAVING条件示例"""
    print("=== HAVING条件示例 ===")
    
    print("3. 筛选高价值客户群")
    print("JSON请求:")
    having_query = {
        "query": {
            "select": {
                "fields": [
                    {"field": "customer_segment"},
                    {"function": "count", "alias": "customer_count"},
                    {"function": "sum", "field": "total_spent", "alias": "segment_revenue"}
                ]
            },
            "from": {"table": {"name": "customers"}},
            "where": {
                "conditions": [
                    {"field": "status", "operator": "eq", "value": "active"}
                ]
            },
            "group_by": {
                "fields": [{"field": "customer_segment"}]
            },
            "having": {
                "conditions": [
                    {"field": "COUNT(*)", "operator": "gte", "value": 10},
                    {"field": "SUM(total_spent)", "operator": "gt", "value": 50000}
                ],
                "operator": "and"
            },
            "order_by": {
                "fields": [{"field": "segment_revenue", "direction": "desc"}]
            }
        },
        "data_source": "mysql_crm"
    }
    print_json_example(having_query)
    
    print("生成的SQL:")
    print("SELECT `customer_segment`, COUNT(*) AS `customer_count`,")
    print("       SUM(`total_spent`) AS `segment_revenue`")
    print("FROM `customers`")
    print("WHERE `status` = :where_1")
    print("GROUP BY `customer_segment`")
    print("HAVING COUNT(*) >= :having_val_1 AND SUM(total_spent) > :having_val_2")
    print("ORDER BY `segment_revenue` DESC")
    print()

def example_distinct_aggregates():
    """DISTINCT聚合示例"""
    print("=== DISTINCT聚合示例 ===")
    
    print("4. 用户活跃度分析")
    print("JSON请求:")
    distinct_query = {
        "query": {
            "select": {
                "fields": [
                    {"field": "DATE(event_date)", "alias": "date"},
                    {"function": "count", "alias": "total_events"},
                    {"function": "count", "field": "user_id", "distinct": True, "alias": "unique_users"},
                    {"function": "count", "field": "session_id", "distinct": True, "alias": "unique_sessions"}
                ]
            },
            "from": {"table": {"name": "user_events"}},
            "where": {
                "conditions": [
                    {"field": "event_date", "operator": "gte", "value": "2023-01-01"}
                ]
            },
            "group_by": {
                "fields": [{"field": "DATE(event_date)"}]
            },
            "order_by": {
                "fields": [{"field": "date", "direction": "desc"}]
            }
        },
        "data_source": "clickhouse_events"
    }
    print_json_example(distinct_query)
    
    print("生成的SQL:")
    print("SELECT DATE(event_date) AS `date`, COUNT(*) AS `total_events`,")
    print("       COUNT(DISTINCT `user_id`) AS `unique_users`,")
    print("       COUNT(DISTINCT `session_id`) AS `unique_sessions`")
    print("FROM `user_events`")
    print("WHERE `event_date` >= :where_1")
    print("GROUP BY DATE(event_date)")
    print("ORDER BY `date` DESC")
    print()

def example_complex_aggregation():
    """复杂聚合查询示例"""
    print("=== 复杂聚合查询示例 ===")
    
    print("5. 电商业务综合分析")
    print("JSON请求:")
    complex_query = {
        "query": {
            "select": {
                "fields": [
                    {"field": "p.category"},
                    {"field": "u.region"}, 
                    {"function": "count", "alias": "order_count"},
                    {"function": "sum", "field": "o.amount", "alias": "total_revenue"},
                    {"function": "avg", "field": "o.amount", "alias": "avg_order_value"},
                    {"function": "count", "field": "o.user_id", "distinct": True, "alias": "unique_customers"},
                    {"function": "min", "field": "o.created_at", "alias": "first_order"},
                    {"function": "max", "field": "o.created_at", "alias": "last_order"}
                ]
            },
            "from": {"table": {"name": "orders", "alias": "o"}},
            "joins": {
                "joins": [
                    {
                        "type": "inner",
                        "table": {"name": "products", "alias": "p"},
                        "conditions": [{"left": "o.product_id", "operator": "eq", "right": "p.id"}]
                    },
                    {
                        "type": "left", 
                        "table": {"name": "users", "alias": "u"},
                        "conditions": [{"left": "o.user_id", "operator": "eq", "right": "u.id"}]
                    }
                ]
            },
            "where": {
                "conditions": [
                    {"field": "o.status", "operator": "in", "value": ["completed", "shipped", "delivered"]},
                    {"field": "o.created_at", "operator": "gte", "value": "2023-01-01"},
                    {"field": "p.active", "operator": "eq", "value": True}
                ],
                "operator": "and"
            },
            "group_by": {
                "fields": [
                    {"field": "p.category"},
                    {"field": "u.region"}
                ]
            },
            "having": {
                "conditions": [
                    {"field": "COUNT(*)", "operator": "gte", "value": 20},
                    {"field": "SUM(o.amount)", "operator": "gt", "value": 10000},
                    {"field": "COUNT(DISTINCT o.user_id)", "operator": "gte", "value": 5}
                ],
                "operator": "and"
            },
            "order_by": {
                "fields": [
                    {"field": "total_revenue", "direction": "desc"},
                    {"field": "order_count", "direction": "desc"}
                ]
            },
            "pagination": {
                "limit": 50,
                "offset": 0
            }
        },
        "data_source": "mysql_ecommerce"
    }
    print_json_example(complex_query)
    
    print("生成的SQL:")
    print("SELECT `p`.`category`, `u`.`region`, COUNT(*) AS `order_count`,")
    print("       SUM(`o`.`amount`) AS `total_revenue`, AVG(`o`.`amount`) AS `avg_order_value`,")
    print("       COUNT(DISTINCT `o`.`user_id`) AS `unique_customers`,")
    print("       MIN(`o`.`created_at`) AS `first_order`, MAX(`o`.`created_at`) AS `last_order`")
    print("FROM `orders` `o`")
    print("INNER JOIN `products` `p` ON `o`.`product_id` = `p`.`id`")
    print("LEFT JOIN `users` `u` ON `o`.`user_id` = `u`.`id`")
    print("WHERE `o`.`status` IN (:where_1, :where_2, :where_3)")
    print("  AND `o`.`created_at` >= :where_4")
    print("  AND `p`.`active` = :where_5")
    print("GROUP BY `p`.`category`, `u`.`region`")
    print("HAVING COUNT(*) >= :having_val_1")
    print("  AND SUM(o.amount) > :having_val_2")
    print("  AND COUNT(DISTINCT o.user_id) >= :having_val_3")
    print("ORDER BY `total_revenue` DESC, `order_count` DESC")
    print("LIMIT :limit_1 OFFSET :offset_1")
    print()

def example_time_based_aggregation():
    """时间维度聚合示例"""
    print("=== 时间维度聚合示例 ===")
    
    print("6. 时间序列分析")
    print("JSON请求:")
    time_query = {
        "query": {
            "select": {
                "fields": [
                    {"field": "YEAR(created_at)", "alias": "year"},
                    {"field": "MONTH(created_at)", "alias": "month"},
                    {"field": "DAY(created_at)", "alias": "day"},
                    {"function": "count", "alias": "daily_orders"},
                    {"function": "sum", "field": "amount", "alias": "daily_revenue"},
                    {"function": "avg", "field": "amount", "alias": "avg_daily_order"}
                ]
            },
            "from": {"table": {"name": "orders"}},
            "where": {
                "conditions": [
                    {"field": "created_at", "operator": "between", "value": ["2023-01-01", "2023-12-31"]},
                    {"field": "status", "operator": "neq", "value": "cancelled"}
                ]
            },
            "group_by": {
                "fields": [
                    {"field": "YEAR(created_at)"},
                    {"field": "MONTH(created_at)"},
                    {"field": "DAY(created_at)"}
                ]
            },
            "having": {
                "conditions": [
                    {"field": "COUNT(*)", "operator": "gt", "value": 0}
                ]
            },
            "order_by": {
                "fields": [
                    {"field": "year", "direction": "desc"},
                    {"field": "month", "direction": "desc"},
                    {"field": "day", "direction": "desc"}
                ]
            }
        },
        "data_source": "mysql_analytics"
    }
    print_json_example(time_query)
    
    print("生成的SQL:")
    print("SELECT YEAR(created_at) AS `year`, MONTH(created_at) AS `month`,")
    print("       DAY(created_at) AS `day`, COUNT(*) AS `daily_orders`,")
    print("       SUM(`amount`) AS `daily_revenue`, AVG(`amount`) AS `avg_daily_order`")
    print("FROM `orders`")
    print("WHERE `created_at` BETWEEN :where_1 AND :where_2")
    print("  AND `status` != :where_3")
    print("GROUP BY YEAR(created_at), MONTH(created_at), DAY(created_at)")
    print("HAVING COUNT(*) > :having_val_1")
    print("ORDER BY `year` DESC, `month` DESC, `day` DESC")
    print()

def print_json_example(query_dict):
    """打印JSON示例（简化版）"""
    import json
    print(json.dumps(query_dict, indent=2, ensure_ascii=False))
    print()

def main():
    """运行所有示例"""
    print("聚合功能使用示例")
    print("=" * 60)
    print("以下示例展示了如何使用新的聚合功能构建各种查询")
    print()
    
    example_basic_aggregation()
    example_multiple_aggregates()
    example_having_conditions()
    example_distinct_aggregates()
    example_complex_aggregation()
    example_time_based_aggregation()
    
    print("=" * 60)
    print("聚合功能特性总结:")
    print()
    print("✓ GROUP BY子句")
    print("  - 支持单字段和多字段分组")
    print("  - 支持表达式分组 (如 DATE(), YEAR())")
    print("  - 支持表限定符 (如 users.category)")
    print()
    print("✓ 聚合函数")
    print("  - 标准函数: COUNT, SUM, AVG, MIN, MAX")
    print("  - DISTINCT支持: COUNT(DISTINCT field)")
    print("  - 别名支持: AS alias_name")
    print()
    print("✓ HAVING子句")
    print("  - 支持所有比较操作符: =, >, <, >=, <=, !=")
    print("  - 支持IN, NOT IN, BETWEEN操作")
    print("  - 支持IS NULL, IS NOT NULL检查")
    print("  - 支持AND, OR逻辑组合")
    print("  - 参数化查询防SQL注入")
    print()
    print("✓ 完整查询支持")
    print("  - 与JOIN查询兼容")
    print("  - 与WHERE条件兼容")
    print("  - 与ORDER BY排序兼容")
    print("  - 与LIMIT分页兼容")
    print()
    print("使用建议:")
    print("• 合理使用索引优化GROUP BY性能")
    print("• HAVING条件尽量简单明确")
    print("• 大数据量聚合建议使用分页")
    print("• 时间维度聚合可考虑预聚合表")

if __name__ == "__main__":
    main()