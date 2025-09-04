# JOIN Query Examples

Epic 3 Story 3.1: 复杂JOIN查询支持

This document provides comprehensive examples of using JOIN queries with the Universal Query API.

## Table of Contents

1. [Basic JOIN Types](#basic-join-types)
2. [Multi-Table JOINs](#multi-table-joins)
3. [Complex JOIN Conditions](#complex-join-conditions)
4. [ClickHouse GLOBAL JOINs](#clickhouse-global-joins)
5. [Performance Optimization](#performance-optimization)
6. [Best Practices](#best-practices)

## Basic JOIN Types

### INNER JOIN

The most common type of join, returns only matching rows from both tables.

```json
{
  "query": {
    "select": {
      "fields": [
        {"field": "u.name", "alias": "user_name"},
        {"field": "o.order_id"},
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
    }
  },
  "data_source": "mysql_main"
}
```

Generated SQL:
```sql
SELECT 
  `u`.`name` AS `user_name`,
  `o`.`order_id`,
  `o`.`total_amount`
FROM `users` AS `u`
INNER JOIN `orders` AS `o` ON `u`.`id` = `o`.`user_id`
```

### LEFT OUTER JOIN

Returns all rows from the left table and matching rows from the right table.

```json
{
  "query": {
    "select": {
      "fields": [
        {"field": "u.name"},
        {"field": "p.bio"},
        {"field": "p.avatar_url"}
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
            "table": "profiles",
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
    }
  },
  "data_source": "postgres_db"
}
```

### RIGHT OUTER JOIN

Returns all rows from the right table and matching rows from the left table.

```json
{
  "query": {
    "select": {
      "fields": [
        {"field": "d.name", "alias": "department"},
        {"field": "e.name", "alias": "employee"}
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
          "join_type": "right",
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
    }
  },
  "data_source": "hr_database"
}
```

### FULL OUTER JOIN

Returns all rows when there is a match in either table.

```json
{
  "query": {
    "select": {
      "fields": [
        {"field": "a.id", "alias": "table_a_id"},
        {"field": "b.id", "alias": "table_b_id"},
        {"field": "COALESCE(a.value, b.value)", "alias": "value"}
      ]
    },
    "from": {
      "source": {
        "table": "table_a",
        "alias": "a"
      }
    },
    "joins": {
      "joins": [
        {
          "join_type": "full",
          "source": {
            "table": "table_b",
            "alias": "b"
          },
          "conditions": [
            {
              "left_field": "a.key",
              "right_field": "b.key"
            }
          ]
        }
      ]
    }
  },
  "data_source": "analytics_db"
}
```

### CROSS JOIN

Cartesian product of two tables (no join condition).

```json
{
  "query": {
    "select": {
      "fields": [
        {"field": "p.product_name"},
        {"field": "c.category_name"}
      ]
    },
    "from": {
      "source": {
        "table": "products",
        "alias": "p"
      }
    },
    "joins": {
      "joins": [
        {
          "join_type": "cross",
          "source": {
            "table": "categories",
            "alias": "c"
          }
        }
      ]
    }
  },
  "data_source": "product_db"
}
```

## Multi-Table JOINs

### Three-Table JOIN

Joining users with orders and order items:

```json
{
  "query": {
    "select": {
      "fields": [
        {"field": "u.name", "alias": "customer"},
        {"field": "o.order_date"},
        {"field": "oi.product_id"},
        {"field": "oi.quantity"},
        {"field": "oi.price"}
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
              "right_field": "o.user_id"
            }
          ]
        },
        {
          "join_type": "inner",
          "source": {
            "table": "order_items",
            "alias": "oi"
          },
          "conditions": [
            {
              "left_field": "o.id",
              "right_field": "oi.order_id"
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
    }
  },
  "data_source": "ecommerce_db"
}
```

### Complex Multi-Table Analysis

Complete e-commerce analysis with multiple JOINs:

```json
{
  "query": {
    "select": {
      "fields": [
        {"field": "c.name", "alias": "customer_name"},
        {"field": "c.email"},
        {"field": "o.order_id"},
        {"field": "o.order_date"},
        {"field": "p.product_name"},
        {"field": "cat.category_name"},
        {"field": "oi.quantity"},
        {"field": "oi.price", "alias": "unit_price"},
        {"field": "oi.quantity * oi.price", "alias": "line_total"}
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
          "join_type": "inner",
          "source": {
            "table": "orders",
            "alias": "o"
          },
          "conditions": [
            {
              "left_field": "c.id",
              "right_field": "o.customer_id"
            }
          ]
        },
        {
          "join_type": "inner",
          "source": {
            "table": "order_items",
            "alias": "oi"
          },
          "conditions": [
            {
              "left_field": "o.id",
              "right_field": "oi.order_id"
            }
          ]
        },
        {
          "join_type": "inner",
          "source": {
            "table": "products",
            "alias": "p"
          },
          "conditions": [
            {
              "left_field": "oi.product_id",
              "right_field": "p.id"
            }
          ]
        },
        {
          "join_type": "left",
          "source": {
            "table": "categories",
            "alias": "cat"
          },
          "conditions": [
            {
              "left_field": "p.category_id",
              "right_field": "cat.id"
            }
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
        }
      ]
    },
    "order_by": {
      "fields": [
        {
          "field": "o.order_date",
          "direction": "desc"
        }
      ]
    }
  },
  "data_source": "sales_analytics"
}
```

## Complex JOIN Conditions

### Multiple Join Conditions

Join with multiple conditions on the same tables:

```json
{
  "query": {
    "select": {
      "fields": [
        {"field": "e1.name", "alias": "employee"},
        {"field": "e2.name", "alias": "manager"}
      ]
    },
    "from": {
      "source": {
        "table": "employees",
        "alias": "e1"
      }
    },
    "joins": {
      "joins": [
        {
          "join_type": "left",
          "source": {
            "table": "employees",
            "alias": "e2"
          },
          "conditions": [
            {
              "left_field": "e1.manager_id",
              "right_field": "e2.id"
            },
            {
              "left_field": "e1.department_id",
              "right_field": "e2.department_id"
            }
          ]
        }
      ]
    }
  },
  "data_source": "hr_system"
}
```

### Expression-Based Joins

Using expressions in JOIN conditions:

```json
{
  "query": {
    "select": {
      "fields": [
        {"field": "u.name"},
        {"field": "r.region_name"}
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
            "table": "regions",
            "alias": "r"
          },
          "conditions": [
            {
              "left_field": "COALESCE(u.region_code, 'DEFAULT')",
              "right_field": "UPPER(r.code)"
            }
          ]
        }
      ]
    }
  },
  "data_source": "regional_db"
}
```

### Non-Equality Joins

Using comparison operators other than equality:

```json
{
  "query": {
    "select": {
      "fields": [
        {"field": "e.event_name"},
        {"field": "e.event_date"},
        {"field": "p.promo_name"},
        {"field": "p.discount_percent"}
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
            "table": "promotions",
            "alias": "p"
          },
          "conditions": [
            {
              "left_field": "e.event_date",
              "right_field": "p.start_date",
              "operator": "gte"
            },
            {
              "left_field": "e.event_date",
              "right_field": "p.end_date",
              "operator": "lte"
            }
          ]
        }
      ]
    }
  },
  "data_source": "marketing_db"
}
```

## ClickHouse GLOBAL JOINs

For distributed ClickHouse tables, use GLOBAL JOIN to broadcast the right table:

```json
{
  "query": {
    "select": {
      "fields": [
        {"field": "l.timestamp"},
        {"field": "l.user_id"},
        {"field": "l.action"},
        {"field": "u.username"},
        {"field": "u.email"}
      ]
    },
    "from": {
      "source": {
        "table": "distributed_logs",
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
        }
      ]
    }
  },
  "data_source": "clickhouse_cluster"
}
```

Generated ClickHouse SQL:
```sql
SELECT 
  `l`.`timestamp`,
  `l`.`user_id`,
  `l`.`action`,
  `u`.`username`,
  `u`.`email`
FROM `distributed_logs` AS `l`
GLOBAL INNER JOIN `users` AS `u` ON `l`.`user_id` = `u`.`id`
WHERE `l`.`timestamp` >= :where_1
```

## Performance Optimization

### Using Join Hints

Provide hints to optimize join execution:

```json
{
  "query": {
    "select": {
      "fields": [
        {"field": "*"}
      ]
    },
    "from": {
      "source": {
        "table": "large_table",
        "alias": "lt"
      }
    },
    "joins": {
      "joins": [
        {
          "join_type": "inner",
          "source": {
            "table": "small_lookup_table",
            "alias": "st"
          },
          "conditions": [
            {
              "left_field": "lt.category_id",
              "right_field": "st.id"
            }
          ],
          "join_hints": {
            "broadcast": true
          }
        }
      ]
    }
  },
  "data_source": "analytics_db"
}
```

### Optimal Join Ordering

Place smaller tables and more selective joins first:

```json
{
  "query": {
    "select": {
      "fields": [
        {"field": "COUNT(*)", "alias": "total"}
      ]
    },
    "from": {
      "source": {
        "table": "fact_sales",
        "alias": "f"
      }
    },
    "joins": {
      "joins": [
        {
          "join_type": "inner",
          "source": {
            "table": "dim_product",
            "alias": "p"
          },
          "conditions": [
            {
              "left_field": "f.product_id",
              "right_field": "p.id"
            }
          ],
          "additional_conditions": [
            {
              "field": "p.category",
              "operator": "eq",
              "value": "Electronics"
            }
          ]
        },
        {
          "join_type": "inner",
          "source": {
            "table": "dim_customer",
            "alias": "c"
          },
          "conditions": [
            {
              "left_field": "f.customer_id",
              "right_field": "c.id"
            }
          ]
        },
        {
          "join_type": "inner",
          "source": {
            "table": "dim_date",
            "alias": "d"
          },
          "conditions": [
            {
              "left_field": "f.date_id",
              "right_field": "d.id"
            }
          ]
        }
      ]
    }
  },
  "data_source": "data_warehouse"
}
```

## Best Practices

### 1. Use Table Aliases

Always use short, meaningful aliases for better readability:

```json
{
  "from": {
    "source": {
      "table": "customer_orders",
      "alias": "co"
    }
  }
}
```

### 2. Specify Join Types Explicitly

Be explicit about join types for clarity:

```json
{
  "join_type": "inner"  // Not just "join"
}
```

### 3. Order Joins Logically

- Start with the smallest or most filtered table
- Join tables in order of relationship
- Place LEFT JOINs after INNER JOINs when possible

### 4. Use Appropriate Join Types

- **INNER JOIN**: When you need matching records from both tables
- **LEFT JOIN**: When you need all records from the left table
- **RIGHT JOIN**: Rarely used, consider rewriting as LEFT JOIN
- **FULL JOIN**: When you need all records from both tables
- **CROSS JOIN**: Use sparingly, produces Cartesian product

### 5. Optimize for Performance

- Index join columns
- Use GLOBAL JOIN for ClickHouse distributed tables
- Consider materialized views for complex joins
- Monitor query execution plans

### 6. Handle NULL Values

Be aware of NULL handling in outer joins:

```json
{
  "select": {
    "fields": [
      {"field": "COALESCE(p.profile_data, '{}')", "alias": "profile"}
    ]
  }
}
```

### 7. Avoid Redundant Joins

Don't join tables you don't need:

```json
// Bad: Joining products table but not using any columns from it
// Good: Only join tables whose columns you actually use
```

## Error Handling

Common errors and how to avoid them:

### Missing Join Conditions

```json
// Error: Non-CROSS JOIN requires conditions
{
  "join_type": "inner",
  "source": {"table": "orders"},
  "conditions": []  // Must have at least one condition
}
```

### Invalid Field References

```json
// Error: Referencing table not in FROM or JOIN
{
  "select": {
    "fields": [
      {"field": "x.id"}  // Table 'x' not defined
    ]
  }
}
```

### Ambiguous Column Names

```json
// Always qualify column names when joining tables
{
  "select": {
    "fields": [
      {"field": "users.id"},  // Good: qualified
      {"field": "id"}  // Bad: ambiguous if multiple tables have 'id'
    ]
  }
}
```