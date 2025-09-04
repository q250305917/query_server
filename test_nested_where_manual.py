"""
嵌套WHERE条件功能手动测试

不依赖pytest，直接运行测试验证功能正确性。
"""

import traceback
from src.query_api.models import WhereCondition, WhereGroup, WhereClause
from src.query_api.models.enums import ComparisonOperator, LogicalOperator
from src.query_api.builders.where import WhereBuilder
from src.query_api.builders.nested_conditions import (
    build_conditions, and_group, or_group, not_group, ConditionValidator
)


class TestRunner:
    """简单的测试运行器"""
    
    def __init__(self):
        self.passed = 0
        self.failed = 0
    
    def test(self, test_name, test_func):
        """运行单个测试"""
        try:
            test_func()
            print(f"✅ {test_name}")
            self.passed += 1
        except Exception as e:
            print(f"❌ {test_name}: {str(e)}")
            print(f"   {traceback.format_exc()}")
            self.failed += 1
    
    def summary(self):
        """输出测试摘要"""
        total = self.passed + self.failed
        print(f"\n测试结果: {self.passed}/{total} 通过")
        if self.failed > 0:
            print(f"失败: {self.failed}")


def test_basic_condition_creation():
    """测试基本条件创建"""
    condition = WhereCondition(
        field="age",
        operator=ComparisonOperator.GT,
        value=18
    )
    assert condition.field == "age"
    assert condition.operator == ComparisonOperator.GT
    assert condition.value == 18


def test_and_group_creation():
    """测试AND组创建"""
    cond1 = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
    cond2 = WhereCondition(field="status", operator=ComparisonOperator.EQ, value="active")
    
    group = WhereGroup(
        operator=LogicalOperator.AND,
        conditions=[cond1, cond2],
        comment="年龄和状态筛选"
    )
    
    assert group.operator == LogicalOperator.AND
    assert len(group.conditions) == 2
    assert group.comment == "年龄和状态筛选"


def test_nesting_depth_calculation():
    """测试嵌套深度计算"""
    # 简单组（深度1）
    cond1 = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
    cond2 = WhereCondition(field="status", operator=ComparisonOperator.EQ, value="active")
    simple_group = WhereGroup(operator=LogicalOperator.AND, conditions=[cond1, cond2])
    assert simple_group.get_nesting_depth() == 1
    
    # 嵌套组（深度2）
    cond3 = WhereCondition(field="vip", operator=ComparisonOperator.EQ, value=True)
    nested_group = WhereGroup(
        operator=LogicalOperator.OR,
        conditions=[simple_group, cond3]
    )
    assert nested_group.get_nesting_depth() == 2


def test_condition_counting():
    """测试条件计数"""
    cond1 = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
    cond2 = WhereCondition(field="status", operator=ComparisonOperator.EQ, value="active")
    cond3 = WhereCondition(field="vip", operator=ComparisonOperator.EQ, value=True)
    
    group1 = WhereGroup(operator=LogicalOperator.AND, conditions=[cond1, cond2])
    group2 = WhereGroup(operator=LogicalOperator.OR, conditions=[group1, cond3])
    
    assert group2.count_conditions() == 3


def test_where_clause_analysis():
    """测试WHERE子句分析"""
    cond1 = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
    cond2 = WhereCondition(field="status", operator=ComparisonOperator.EQ, value="active")
    cond3 = WhereCondition(field="created_at", operator=ComparisonOperator.GTE, value="2023-01-01")
    
    group1 = WhereGroup(operator=LogicalOperator.AND, conditions=[cond1, cond2])
    group2 = WhereGroup(operator=LogicalOperator.OR, conditions=[group1, cond3])
    clause = WhereClause(condition=group2)
    
    assert clause.get_nesting_depth() == 2
    assert clause.count_conditions() == 3
    assert set(clause.get_referenced_fields()) == {"age", "status", "created_at"}


def test_simple_condition_sql_building():
    """测试简单条件SQL构建"""
    condition = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
    clause = WhereClause(condition=condition)
    
    builder = WhereBuilder()
    sql, params = builder.build(clause)
    
    assert sql == "WHERE `age` > :param_1"
    assert params == {"param_1": 18}


def test_and_group_sql_building():
    """测试AND组SQL构建"""
    cond1 = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
    cond2 = WhereCondition(field="status", operator=ComparisonOperator.EQ, value="active")
    
    group = WhereGroup(operator=LogicalOperator.AND, conditions=[cond1, cond2])
    clause = WhereClause(condition=group)
    
    builder = WhereBuilder()
    sql, params = builder.build(clause)
    
    assert sql == "WHERE (`age` > :param_1 AND `status` = :param_2)"
    assert params == {"param_1": 18, "param_2": "active"}


def test_or_group_sql_building():
    """测试OR组SQL构建"""
    cond1 = WhereCondition(field="age", operator=ComparisonOperator.LT, value=18)
    cond2 = WhereCondition(field="senior", operator=ComparisonOperator.EQ, value=True)
    
    group = WhereGroup(operator=LogicalOperator.OR, conditions=[cond1, cond2])
    clause = WhereClause(condition=group)
    
    builder = WhereBuilder()
    sql, params = builder.build(clause)
    
    assert sql == "WHERE (`age` < :param_1 OR `senior` = :param_2)"
    assert params == {"param_1": 18, "param_2": True}


def test_not_group_sql_building():
    """测试NOT组SQL构建"""
    condition = WhereCondition(field="deleted", operator=ComparisonOperator.EQ, value=True)
    not_group_cond = WhereGroup(operator=LogicalOperator.NOT, conditions=[condition])
    clause = WhereClause(condition=not_group_cond)
    
    builder = WhereBuilder()
    sql, params = builder.build(clause)
    
    assert sql == "WHERE NOT (`deleted` = :param_1)"
    assert params == {"param_1": True}


def test_nested_groups_sql_building():
    """测试嵌套组SQL构建"""
    # (age > 18 AND status = 'active') OR (vip = true AND premium = true)
    group1 = and_group(
        WhereCondition(field="age", operator=ComparisonOperator.GT, value=18),
        WhereCondition(field="status", operator=ComparisonOperator.EQ, value="active")
    )
    
    group2 = and_group(
        WhereCondition(field="vip", operator=ComparisonOperator.EQ, value=True),
        WhereCondition(field="premium", operator=ComparisonOperator.EQ, value=True)
    )
    
    main_group = or_group(group1, group2)
    clause = WhereClause(condition=main_group)
    
    builder = WhereBuilder()
    sql, params = builder.build(clause)
    
    expected_sql = "WHERE ((`age` > :param_1 AND `status` = :param_2) OR (`vip` = :param_3 AND `premium` = :param_4))"
    assert sql == expected_sql
    assert len(params) == 4


def test_subquery_sql_building():
    """测试子查询SQL构建"""
    subquery = "SELECT 1 FROM orders WHERE orders.user_id = users.id"
    condition = WhereCondition(
        field="user_id",
        operator=ComparisonOperator.EXISTS,
        value=subquery
    )
    clause = WhereClause(condition=condition)
    
    builder = WhereBuilder()
    sql, params = builder.build(clause)
    
    assert sql == f"WHERE EXISTS ({subquery})"
    assert params == {}


def test_in_operator_sql_building():
    """测试IN操作符SQL构建"""
    condition = WhereCondition(
        field="status",
        operator=ComparisonOperator.IN,
        value=["active", "pending", "approved"]
    )
    clause = WhereClause(condition=condition)
    
    builder = WhereBuilder()
    sql, params = builder.build(clause)
    
    assert sql == "WHERE `status` IN (:param_1, :param_2, :param_3)"
    assert params == {"param_1": "active", "param_2": "pending", "param_3": "approved"}


def test_between_operator_sql_building():
    """测试BETWEEN操作符SQL构建"""
    condition = WhereCondition(
        field="age",
        operator=ComparisonOperator.BETWEEN,
        value=[18, 65]
    )
    clause = WhereClause(condition=condition)
    
    builder = WhereBuilder()
    sql, params = builder.build(clause)
    
    assert sql == "WHERE `age` BETWEEN :param_1 AND :param_2"
    assert params == {"param_1": 18, "param_2": 65}


def test_fluent_builder():
    """测试流式构建器"""
    condition = (
        build_conditions()
        .eq("status", "active")
        .gt("age", 18)
        .build()
    )
    
    assert isinstance(condition, WhereGroup)
    assert condition.operator == LogicalOperator.AND
    assert len(condition.conditions) == 2


def test_bracket_optimization():
    """测试括号优化"""
    cond1 = WhereCondition(field="a", operator=ComparisonOperator.EQ, value=1)
    cond2 = WhereCondition(field="b", operator=ComparisonOperator.EQ, value=2)
    cond3 = WhereCondition(field="c", operator=ComparisonOperator.EQ, value=3)
    
    group1 = and_group(cond1, cond2)
    group2 = and_group(group1, cond3)
    clause = WhereClause(condition=group2)
    
    # 优化括号
    builder_opt = WhereBuilder(optimize_brackets=True)
    sql_opt, _ = builder_opt.build(clause)
    
    # 不优化括号
    builder_no_opt = WhereBuilder(optimize_brackets=False)
    sql_no_opt, _ = builder_no_opt.build(clause)
    
    # 优化后的SQL应该更简洁
    assert len(sql_opt) <= len(sql_no_opt)
    assert "AND" in sql_opt
    print(f"优化前: {sql_no_opt}")
    print(f"优化后: {sql_opt}")


def test_structure_validation():
    """测试结构验证"""
    # 正常结构
    cond = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
    clause = WhereClause(condition=cond)
    assert clause.validate_structure() is True
    
    print("结构验证测试通过")


def test_helper_functions():
    """测试辅助函数"""
    cond1 = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
    cond2 = WhereCondition(field="status", operator=ComparisonOperator.EQ, value="active")
    
    # 测试and_group
    and_group_result = and_group(cond1, cond2)
    assert and_group_result.operator == LogicalOperator.AND
    assert len(and_group_result.conditions) == 2
    
    # 测试or_group
    or_group_result = or_group(cond1, cond2)
    assert or_group_result.operator == LogicalOperator.OR
    assert len(or_group_result.conditions) == 2
    
    # 测试not_group
    not_group_result = not_group(cond1)
    assert not_group_result.operator == LogicalOperator.NOT
    assert len(not_group_result.conditions) == 1


def run_all_tests():
    """运行所有测试"""
    runner = TestRunner()
    
    print("开始运行嵌套WHERE条件测试...\n")
    
    # 基础功能测试
    runner.test("基本条件创建", test_basic_condition_creation)
    runner.test("AND组创建", test_and_group_creation)
    runner.test("嵌套深度计算", test_nesting_depth_calculation)
    runner.test("条件计数", test_condition_counting)
    runner.test("WHERE子句分析", test_where_clause_analysis)
    
    # SQL构建测试
    runner.test("简单条件SQL构建", test_simple_condition_sql_building)
    runner.test("AND组SQL构建", test_and_group_sql_building)
    runner.test("OR组SQL构建", test_or_group_sql_building)
    runner.test("NOT组SQL构建", test_not_group_sql_building)
    runner.test("嵌套组SQL构建", test_nested_groups_sql_building)
    runner.test("子查询SQL构建", test_subquery_sql_building)
    runner.test("IN操作符SQL构建", test_in_operator_sql_building)
    runner.test("BETWEEN操作符SQL构建", test_between_operator_sql_building)
    
    # 高级功能测试
    runner.test("流式构建器", test_fluent_builder)
    runner.test("括号优化", test_bracket_optimization)
    runner.test("结构验证", test_structure_validation)
    runner.test("辅助函数", test_helper_functions)
    
    runner.summary()
    return runner.failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    if success:
        print("\n🎉 所有测试通过！嵌套WHERE条件功能正常工作。")
    else:
        print("\n⚠️  有测试失败，请检查代码。")