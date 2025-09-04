"""
Enumeration types for Universal Query API models
"""

from enum import Enum


class ComparisonOperator(str, Enum):
    """
    Comparison operators for WHERE conditions.
    
    Supports standard SQL comparison operations with clear naming.
    """
    
    # Equality operators
    EQ = "eq"              # Equal to (=)
    NEQ = "neq"            # Not equal to (!=, <>)
    
    # Comparison operators  
    GT = "gt"              # Greater than (>)
    GTE = "gte"            # Greater than or equal (>=)
    LT = "lt"              # Less than (<)
    LTE = "lte"            # Less than or equal (<=)
    
    # Set operators
    IN = "in"              # In list/set
    NOT_IN = "notIn"       # Not in list/set
    
    # Pattern operators
    LIKE = "like"          # SQL LIKE pattern matching
    NOT_LIKE = "notLike"   # SQL NOT LIKE pattern matching
    ILIKE = "ilike"        # Case-insensitive LIKE (PostgreSQL)
    NOT_ILIKE = "notIlike" # Case-insensitive NOT LIKE
    
    # Null operators
    IS_NULL = "isNull"     # IS NULL
    IS_NOT_NULL = "isNotNull"  # IS NOT NULL
    
    # Range operators
    BETWEEN = "between"    # BETWEEN x AND y
    NOT_BETWEEN = "notBetween"  # NOT BETWEEN x AND y
    
    # Subquery operators
    EXISTS = "exists"      # EXISTS (subquery)
    NOT_EXISTS = "notExists"  # NOT EXISTS (subquery)


class JoinType(str, Enum):
    """
    Types of SQL joins supported by the query engine.
    """
    
    INNER = "inner"        # INNER JOIN
    LEFT = "left"          # LEFT JOIN (LEFT OUTER JOIN)
    RIGHT = "right"        # RIGHT JOIN (RIGHT OUTER JOIN) 
    FULL = "full"          # FULL JOIN (FULL OUTER JOIN)
    CROSS = "cross"        # CROSS JOIN


class SortDirection(str, Enum):
    """
    Sort directions for ORDER BY clauses.
    """
    
    ASC = "asc"            # Ascending order
    DESC = "desc"          # Descending order


class LogicalOperator(str, Enum):
    """
    Logical operators for combining WHERE conditions.
    """
    
    AND = "and"            # Logical AND
    OR = "or"              # Logical OR
    NOT = "not"            # Logical NOT (unary)


class AggregateFunction(str, Enum):
    """
    Supported aggregate functions for SELECT expressions.
    """
    
    COUNT = "count"        # COUNT(*)
    SUM = "sum"            # SUM(field)
    AVG = "avg"            # AVG(field)  
    MIN = "min"            # MIN(field)
    MAX = "max"            # MAX(field)
    
    # String aggregates
    GROUP_CONCAT = "groupConcat"  # GROUP_CONCAT (MySQL)
    STRING_AGG = "stringAgg"      # STRING_AGG (PostgreSQL)
    
    # Statistical functions
    STDDEV = "stddev"      # Standard deviation
    VARIANCE = "variance"  # Variance


class DataSourceType(str, Enum):
    """
    Supported data source types.
    """
    
    CLICKHOUSE = "clickhouse"
    MYSQL = "mysql"
    POSTGRESQL = "postgresql"
    DORIS = "doris"


class WindowFunction(str, Enum):
    """
    Supported window functions for OVER clauses.
    
    Includes ranking, analytical, and value functions.
    """
    
    # 排名函数 (Ranking functions)
    ROW_NUMBER = "rowNumber"     # ROW_NUMBER()
    RANK = "rank"               # RANK()
    DENSE_RANK = "denseRank"    # DENSE_RANK()
    
    # 分析函数 (Analytical functions)
    LAG = "lag"                 # LAG(field, offset, default)
    LEAD = "lead"               # LEAD(field, offset, default)
    FIRST_VALUE = "firstValue"  # FIRST_VALUE(field)
    LAST_VALUE = "lastValue"    # LAST_VALUE(field)
    NTH_VALUE = "nthValue"      # NTH_VALUE(field, n)
    
    # 聚合函数作为窗口函数使用
    SUM_WINDOW = "sumWindow"    # SUM(field) OVER (...)
    AVG_WINDOW = "avgWindow"    # AVG(field) OVER (...)
    COUNT_WINDOW = "countWindow" # COUNT(field) OVER (...)
    MIN_WINDOW = "minWindow"    # MIN(field) OVER (...)
    MAX_WINDOW = "maxWindow"    # MAX(field) OVER (...)


class WindowFrameType(str, Enum):
    """
    Window frame types for ROWS and RANGE specifications.
    """
    
    ROWS = "rows"              # ROWS frame type
    RANGE = "range"            # RANGE frame type


class WindowFrameBound(str, Enum):
    """
    Window frame boundary specifications.
    """
    
    UNBOUNDED_PRECEDING = "unboundedPreceding"  # UNBOUNDED PRECEDING
    PRECEDING = "preceding"                     # N PRECEDING
    CURRENT_ROW = "currentRow"                  # CURRENT ROW
    FOLLOWING = "following"                     # N FOLLOWING
    UNBOUNDED_FOLLOWING = "unboundedFollowing"  # UNBOUNDED FOLLOWING