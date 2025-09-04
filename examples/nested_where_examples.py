"""
嵌套WHERE条件使用示例

演示如何构建和使用复杂的嵌套WHERE条件，包括多层嵌套、
逻辑操作符组合、子查询等高级特性。
"""

from src.query_api.models import WhereCondition, WhereGroup, WhereClause
from src.query_api.models.enums import ComparisonOperator, LogicalOperator
from src.query_api.builders.where import WhereBuilder
from src.query_api.builders.nested_conditions import (
    build_conditions, and_group, or_group, not_group
)


def example_simple_nested_conditions():
    """基础嵌套条件示例"""
    print("=== 基础嵌套条件示例 ===")
    
    # (age > 18 AND status = 'active') OR (vip = true AND premium = true)
    group1 = and_group(
        WhereCondition(field="age", operator=ComparisonOperator.GT, value=18),
        WhereCondition(field="status", operator=ComparisonOperator.EQ, value="active"),
        comment="基本用户筛选"
    )
    
    group2 = and_group(
        WhereCondition(field="vip", operator=ComparisonOperator.EQ, value=True),
        WhereCondition(field="premium", operator=ComparisonOperator.EQ, value=True),
        comment="VIP用户筛选"
    )
    
    main_group = or_group(group1, group2, comment="用户权限筛选")
    where_clause = WhereClause(condition=main_group)
    
    # 构建SQL
    builder = WhereBuilder(optimize_brackets=True)
    sql, params = builder.build(where_clause)
    
    print(f"SQL: {sql}")
    print(f"参数: {params}")
    print(f"嵌套深度: {where_clause.get_nesting_depth()}")
    print(f"条件总数: {where_clause.count_conditions()}")
    print()


def example_deep_nesting():
    """深度嵌套条件示例"""
    print("=== 深度嵌套条件示例 ===")
    
    # (((age > 18 AND age < 65) OR senior = true) AND active = true) OR admin = true
    age_range = and_group(
        WhereCondition(field="age", operator=ComparisonOperator.GT, value=18),
        WhereCondition(field="age", operator=ComparisonOperator.LT, value=65),
        comment="年龄范围"
    )
    
    age_or_senior = or_group(
        age_range,
        WhereCondition(field="senior", operator=ComparisonOperator.EQ, value=True),
        comment="年龄或老年用户"
    )
    
    active_users = and_group(
        age_or_senior,
        WhereCondition(field="active", operator=ComparisonOperator.EQ, value=True),
        comment="活跃用户筛选"
    )
    
    final_condition = or_group(
        active_users,
        WhereCondition(field="admin", operator=ComparisonOperator.EQ, value=True),
        comment="最终用户筛选"
    )
    
    where_clause = WhereClause(condition=final_condition)
    
    # 构建SQL  
    builder = WhereBuilder(optimize_brackets=True)
    sql, params = builder.build(where_clause)
    
    print(f"SQL: {sql}")
    print(f"参数: {params}")
    print(f"嵌套深度: {where_clause.get_nesting_depth()}")
    print(f"条件总数: {where_clause.count_conditions()}")
    print()


def example_fluent_builder():
    """流式构建器示例"""
    print("=== 流式构建器示例 ===")
    
    # 使用fluent API构建复杂条件
    condition = (
        build_conditions()
        .eq("status", "active")
        .gt("created_at", "2023-01-01")
        .group(lambda b: 
            b.in_("category", ["tech", "science", "business"])
             .or_()
             .gte("priority", 3)
        )
        .and_()
        .group(lambda b:
            b.is_not_null("updated_at")
             .like("title", "%important%")
        )
        .build(comment="文章筛选条件")
    )
    
    where_clause = WhereClause(condition=condition)
    
    # 构建SQL
    builder = WhereBuilder()
    sql, params = builder.build(where_clause)
    
    print(f"SQL: {sql}")
    print(f"参数: {params}")
    print()


def example_subquery_conditions():
    """子查询条件示例"""
    print("=== 子查询条件示例 ===")
    
    # 使用EXISTS子查询
    exists_condition = WhereCondition(
        field="user_id", 
        operator=ComparisonOperator.EXISTS,
        value="SELECT 1 FROM orders WHERE orders.user_id = users.id AND status = 'paid'"
    )
    
    # 组合条件
    main_condition = and_group(
        WhereCondition(field="active", operator=ComparisonOperator.EQ, value=True),
        exists_condition,
        comment="有付费订单的活跃用户"
    )
    
    where_clause = WhereClause(condition=main_condition)
    
    # 构建SQL
    builder = WhereBuilder()
    sql, params = builder.build(where_clause)
    
    print(f"SQL: {sql}")
    print(f"参数: {params}")
    print()


def example_not_conditions():
    """NOT条件示例"""
    print("=== NOT条件示例 ===")
    
    # NOT (deleted = true OR archived = true)
    deleted_or_archived = or_group(
        WhereCondition(field="deleted", operator=ComparisonOperator.EQ, value=True),
        WhereCondition(field="archived", operator=ComparisonOperator.EQ, value=True),
        comment="已删除或已归档"
    )
    
    not_deleted_archived = not_group(deleted_or_archived, comment="未删除且未归档")
    
    # 组合其他条件
    final_condition = and_group(
        not_deleted_archived,
        WhereCondition(field="status", operator=ComparisonOperator.EQ, value="published"),
        comment="可见内容筛选"
    )
    
    where_clause = WhereClause(condition=final_condition)
    
    # 构建SQL
    builder = WhereBuilder()
    sql, params = builder.build(where_clause)
    
    print(f"SQL: {sql}")
    print(f"参数: {params}")
    print()


def example_performance_analysis():
    """性能分析示例"""
    print("=== 性能分析示例 ===")
    
    # 构建一个复杂的嵌套条件
    complex_condition = or_group(
        and_group(
            WhereCondition(field="category", operator=ComparisonOperator.IN, value=["tech", "science"]),
            WhereCondition(field="priority", operator=ComparisonOperator.GTE, value=3),
            or_group(
                WhereCondition(field="author_id", operator=ComparisonOperator.IN, value=[1, 2, 3]),
                WhereCondition(field="featured", operator=ComparisonOperator.EQ, value=True)
            )
        ),
        and_group(
            WhereCondition(field="status", operator=ComparisonOperator.EQ, value="urgent"),
            not_group(
                or_group(
                    WhereCondition(field="deleted", operator=ComparisonOperator.EQ, value=True),
                    WhereCondition(field="archived", operator=ComparisonOperator.EQ, value=True)
                )
            )
        )
    )
    
    where_clause = WhereClause(condition=complex_condition)
    
    # 验证结构
    try:
        where_clause.validate_structure()
        print("✓ 结构验证通过")
    except ValueError as e:
        print(f"✗ 结构验证失败: {e}")
    
    # 分析性能指标
    builder = WhereBuilder()
    info = builder.get_condition_tree_info(where_clause)
    
    print(f"嵌套深度: {info['nesting_depth']}")
    print(f"条件总数: {info['condition_count']}")
    print(f"引用字段: {info['referenced_fields']}")
    print(f"包含嵌套组: {info['has_nested_groups']}")
    
    # 构建SQL
    sql, params = builder.build(where_clause)
    print(f"SQL长度: {len(sql)} 字符")
    print(f"参数数量: {len(params)}")
    print()


def example_optimization_comparison():
    """优化对比示例"""
    print("=== 优化对比示例 ===")
    
    # 创建相同的条件
    condition = and_group(
        and_group(
            WhereCondition(field="a", operator=ComparisonOperator.EQ, value=1),
            WhereCondition(field="b", operator=ComparisonOperator.EQ, value=2)
        ),
        and_group(
            WhereCondition(field="c", operator=ComparisonOperator.EQ, value=3),
            WhereCondition(field="d", operator=ComparisonOperator.EQ, value=4)
        )
    )
    
    where_clause = WhereClause(condition=condition)
    
    # 不优化括号
    builder_no_opt = WhereBuilder(optimize_brackets=False)
    sql_no_opt, _ = builder_no_opt.build(where_clause)
    print(f"不优化: {sql_no_opt}")
    
    # 优化括号
    builder_opt = WhereBuilder(optimize_brackets=True)
    sql_opt, _ = builder_opt.build(where_clause)
    print(f"优化后: {sql_opt}")
    print()


if __name__ == "__main__":
    example_simple_nested_conditions()
    example_deep_nesting()
    example_fluent_builder()
    example_subquery_conditions()
    example_not_conditions()
    example_performance_analysis()
    example_optimization_comparison()