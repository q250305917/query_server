"""
嵌套WHERE条件功能测试

测试嵌套条件模型、构建器、验证逻辑和SQL生成的正确性。
包括性能测试和边界条件测试。
"""

import pytest
from pydantic import ValidationError

from src.query_api.models import WhereCondition, WhereGroup, WhereClause
from src.query_api.models.enums import ComparisonOperator, LogicalOperator
from src.query_api.builders.where import WhereBuilder
from src.query_api.builders.nested_conditions import (
    build_conditions, and_group, or_group, not_group, ConditionValidator
)


class TestWhereConditionModel:
    """测试WhereCondition模型"""
    
    def test_valid_condition_creation(self):
        """测试有效条件创建"""
        condition = WhereCondition(
            field="age",
            operator=ComparisonOperator.GT,
            value=18
        )
        assert condition.field == "age"
        assert condition.operator == ComparisonOperator.GT
        assert condition.value == 18
    
    def test_null_operator_validation(self):
        """测试NULL操作符验证"""
        # IS NULL 不应该有值
        condition = WhereCondition(
            field="deleted_at",
            operator=ComparisonOperator.IS_NULL
        )
        assert condition.value is None
        
        # IS NULL 有值应该报错
        with pytest.raises(ValidationError):
            WhereCondition(
                field="deleted_at",
                operator=ComparisonOperator.IS_NULL,
                value="something"
            )
    
    def test_list_operator_validation(self):
        """测试列表操作符验证"""
        # IN 操作符需要列表
        condition = WhereCondition(
            field="status",
            operator=ComparisonOperator.IN,
            value=["active", "pending"]
        )
        assert condition.value == ["active", "pending"]
        
        # IN 操作符传入非列表应该报错
        with pytest.raises(ValidationError):
            WhereCondition(
                field="status",
                operator=ComparisonOperator.IN,
                value="active"
            )
    
    def test_range_operator_validation(self):
        """测试范围操作符验证"""
        # BETWEEN 需要2元素列表
        condition = WhereCondition(
            field="age",
            operator=ComparisonOperator.BETWEEN,
            value=[18, 65]
        )
        assert condition.value == [18, 65]
        
        # BETWEEN 传入错误数量元素应该报错
        with pytest.raises(ValidationError):
            WhereCondition(
                field="age",
                operator=ComparisonOperator.BETWEEN,
                value=[18]
            )


class TestWhereGroupModel:
    """测试WhereGroup模型"""
    
    def test_and_group_creation(self):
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
    
    def test_not_group_validation(self):
        """测试NOT组验证"""
        cond = WhereCondition(field="deleted", operator=ComparisonOperator.EQ, value=True)
        
        # NOT 只能有一个条件
        group = WhereGroup(
            operator=LogicalOperator.NOT,
            conditions=[cond]
        )
        assert len(group.conditions) == 1
        
        # NOT 有多个条件应该报错
        cond2 = WhereCondition(field="archived", operator=ComparisonOperator.EQ, value=True)
        with pytest.raises(ValidationError):
            WhereGroup(
                operator=LogicalOperator.NOT,
                conditions=[cond, cond2]
            )
    
    def test_and_or_group_validation(self):
        """测试AND/OR组验证"""
        cond = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
        
        # AND/OR 至少需要两个条件
        with pytest.raises(ValidationError):
            WhereGroup(
                operator=LogicalOperator.AND,
                conditions=[cond]
            )
    
    def test_nesting_depth_calculation(self):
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
    
    def test_condition_counting(self):
        """测试条件计数"""
        cond1 = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
        cond2 = WhereCondition(field="status", operator=ComparisonOperator.EQ, value="active")
        cond3 = WhereCondition(field="vip", operator=ComparisonOperator.EQ, value=True)
        
        group1 = WhereGroup(operator=LogicalOperator.AND, conditions=[cond1, cond2])
        group2 = WhereGroup(operator=LogicalOperator.OR, conditions=[group1, cond3])
        
        assert group2.count_conditions() == 3


class TestWhereClauseModel:
    """测试WhereClause模型"""
    
    def test_simple_condition_clause(self):
        """测试简单条件子句"""
        condition = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
        clause = WhereClause(condition=condition)
        
        assert clause.get_nesting_depth() == 1
        assert clause.count_conditions() == 1
        assert clause.get_referenced_fields() == ["age"]
    
    def test_nested_group_clause(self):
        """测试嵌套组子句"""
        cond1 = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
        cond2 = WhereCondition(field="status", operator=ComparisonOperator.EQ, value="active")
        cond3 = WhereCondition(field="created_at", operator=ComparisonOperator.GTE, value="2023-01-01")
        
        group1 = WhereGroup(operator=LogicalOperator.AND, conditions=[cond1, cond2])
        group2 = WhereGroup(operator=LogicalOperator.OR, conditions=[group1, cond3])
        clause = WhereClause(condition=group2)
        
        assert clause.get_nesting_depth() == 2
        assert clause.count_conditions() == 3
        assert set(clause.get_referenced_fields()) == {"age", "status", "created_at"}
    
    def test_structure_validation(self):
        """测试结构验证"""
        # 正常结构
        cond = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
        clause = WhereClause(condition=cond)
        assert clause.validate_structure() is True
        
        # 深度过深的结构（需要构造一个很深的嵌套）
        deep_condition = cond
        for i in range(12):  # 超过10层限制
            deep_condition = WhereGroup(
                operator=LogicalOperator.AND,
                conditions=[deep_condition, cond]
            )
        
        deep_clause = WhereClause(condition=deep_condition)
        with pytest.raises(ValueError, match="exceeds maximum allowed depth"):
            deep_clause.validate_structure()


class TestWhereBuilder:
    """测试WHERE构建器"""
    
    def test_simple_condition_building(self):
        """测试简单条件构建"""
        condition = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
        clause = WhereClause(condition=condition)
        
        builder = WhereBuilder()
        sql, params = builder.build(clause)
        
        assert sql == "WHERE `age` > :param_1"
        assert params == {"param_1": 18}
    
    def test_and_group_building(self):
        """测试AND组构建"""
        cond1 = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
        cond2 = WhereCondition(field="status", operator=ComparisonOperator.EQ, value="active")
        
        group = WhereGroup(operator=LogicalOperator.AND, conditions=[cond1, cond2])
        clause = WhereClause(condition=group)
        
        builder = WhereBuilder()
        sql, params = builder.build(clause)
        
        assert sql == "WHERE (`age` > :param_1 AND `status` = :param_2)"
        assert params == {"param_1": 18, "param_2": "active"}
    
    def test_or_group_building(self):
        """测试OR组构建"""
        cond1 = WhereCondition(field="age", operator=ComparisonOperator.LT, value=18)
        cond2 = WhereCondition(field="senior", operator=ComparisonOperator.EQ, value=True)
        
        group = WhereGroup(operator=LogicalOperator.OR, conditions=[cond1, cond2])
        clause = WhereClause(condition=group)
        
        builder = WhereBuilder()
        sql, params = builder.build(clause)
        
        assert sql == "WHERE (`age` < :param_1 OR `senior` = :param_2)"
        assert params == {"param_1": 18, "param_2": True}
    
    def test_not_group_building(self):
        """测试NOT组构建"""
        condition = WhereCondition(field="deleted", operator=ComparisonOperator.EQ, value=True)
        not_group_cond = WhereGroup(operator=LogicalOperator.NOT, conditions=[condition])
        clause = WhereClause(condition=not_group_cond)
        
        builder = WhereBuilder()
        sql, params = builder.build(clause)
        
        assert sql == "WHERE NOT (`deleted` = :param_1)"
        assert params == {"param_1": True}
    
    def test_nested_groups_building(self):
        """测试嵌套组构建"""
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
    
    def test_bracket_optimization(self):
        """测试括号优化"""
        # 相同操作符的嵌套不需要额外括号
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
    
    def test_subquery_building(self):
        """测试子查询构建"""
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
    
    def test_in_operator_building(self):
        """测试IN操作符构建"""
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
    
    def test_between_operator_building(self):
        """测试BETWEEN操作符构建"""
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


class TestFluentBuilder:
    """测试流式构建器"""
    
    def test_simple_fluent_building(self):
        """测试简单流式构建"""
        condition = (
            build_conditions()
            .eq("status", "active")
            .gt("age", 18)
            .build()
        )
        
        assert isinstance(condition, WhereGroup)
        assert condition.operator == LogicalOperator.AND
        assert len(condition.conditions) == 2
    
    def test_nested_fluent_building(self):
        """测试嵌套流式构建"""
        condition = (
            build_conditions()
            .eq("status", "active")
            .group(lambda b: b.gt("age", 18).or_().eq("vip", True))
            .build()
        )
        
        assert isinstance(condition, WhereGroup)
        assert condition.operator == LogicalOperator.AND
        assert len(condition.conditions) == 2
        
        # 第二个条件应该是嵌套组
        nested_group = condition.conditions[1]
        assert isinstance(nested_group, WhereGroup)
        assert nested_group.operator == LogicalOperator.OR
    
    def test_various_operators(self):
        """测试各种操作符"""
        condition = (
            build_conditions()
            .eq("status", "active")
            .neq("deleted", True)
            .gt("age", 18)
            .gte("score", 80)
            .lt("attempts", 3)
            .lte("failures", 1)
            .in_("category", ["tech", "science"])
            .like("title", "%important%")
            .is_null("deleted_at")
            .is_not_null("updated_at")
            .between("created_at", "2023-01-01", "2023-12-31")
            .build()
        )
        
        assert condition.count_conditions() == 11


class TestConditionValidator:
    """测试条件验证器"""
    
    def test_nesting_depth_validation(self):
        """测试嵌套深度验证"""
        # 正常深度
        cond = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
        assert ConditionValidator.validate_nesting_depth(cond, max_depth=5) is True
        
        # 构建超深嵌套
        deep_condition = cond
        for i in range(8):
            deep_condition = WhereGroup(
                operator=LogicalOperator.AND,
                conditions=[deep_condition, cond]
            )
        
        with pytest.raises(ValueError, match="exceeds maximum"):
            ConditionValidator.validate_nesting_depth(deep_condition, max_depth=5)
    
    def test_condition_count_validation(self):
        """测试条件数量验证"""
        # 正常数量
        cond = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
        assert ConditionValidator.validate_condition_count(cond, max_count=10) is True
        
        # 构建大量条件
        conditions = [
            WhereCondition(field=f"field_{i}", operator=ComparisonOperator.EQ, value=i)
            for i in range(15)
        ]
        many_conditions = WhereGroup(operator=LogicalOperator.AND, conditions=conditions)
        
        with pytest.raises(ValueError, match="exceeds maximum"):
            ConditionValidator.validate_condition_count(many_conditions, max_count=10)
    
    def test_logical_structure_validation(self):
        """测试逻辑结构验证"""
        # 正常结构
        cond1 = WhereCondition(field="age", operator=ComparisonOperator.GT, value=18)
        cond2 = WhereCondition(field="status", operator=ComparisonOperator.EQ, value="active")
        
        and_group_valid = WhereGroup(operator=LogicalOperator.AND, conditions=[cond1, cond2])
        assert ConditionValidator.validate_logical_structure(and_group_valid) is True
        
        # NOT组有多个条件（无效）
        not_group_invalid = WhereGroup(operator=LogicalOperator.NOT, conditions=[cond1, cond2])
        with pytest.raises(ValueError, match="exactly one condition"):
            ConditionValidator.validate_logical_structure(not_group_invalid)


class TestPerformance:
    """性能测试"""
    
    def test_deep_nesting_performance(self):
        """测试深度嵌套性能"""
        import time
        
        # 构建相对深的嵌套结构
        condition = WhereCondition(field="base", operator=ComparisonOperator.EQ, value=1)
        
        for i in range(5):  # 5层嵌套
            condition = WhereGroup(
                operator=LogicalOperator.AND,
                conditions=[
                    condition,
                    WhereCondition(field=f"field_{i}", operator=ComparisonOperator.EQ, value=i)
                ]
            )
        
        clause = WhereClause(condition=condition)
        builder = WhereBuilder()
        
        # 测量构建时间
        start_time = time.time()
        sql, params = builder.build(clause)
        build_time = time.time() - start_time
        
        # 构建时间应该很短（<0.1秒）
        assert build_time < 0.1
        assert len(sql) > 0
        assert len(params) > 0
    
    def test_many_conditions_performance(self):
        """测试大量条件性能"""
        import time
        
        # 创建很多条件
        conditions = [
            WhereCondition(field=f"field_{i}", operator=ComparisonOperator.EQ, value=i)
            for i in range(50)  # 50个条件
        ]
        
        large_group = WhereGroup(operator=LogicalOperator.AND, conditions=conditions)
        clause = WhereClause(condition=large_group)
        builder = WhereBuilder()
        
        # 测量构建时间
        start_time = time.time()
        sql, params = builder.build(clause)
        build_time = time.time() - start_time
        
        # 构建时间应该很短
        assert build_time < 0.1
        assert len(params) == 50


if __name__ == "__main__":
    pytest.main([__file__, "-v"])