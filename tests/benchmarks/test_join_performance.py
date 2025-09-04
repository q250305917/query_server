"""
Performance benchmarks for JOIN query building.

Epic 3 Story 3.1: 复杂JOIN查询支持
"""

import time
import statistics
from typing import List, Tuple

from src.query_api.models import (
    JoinClause, JoinsClause, JoinCondition, JoinType,
    TableReference, ComparisonOperator,
    QueryObject, SelectClause, SelectField,
    FromClause, WhereClause, WhereCondition
)
from src.query_api.builders.join_builder import JoinBuilder, JoinOptimizer
from src.query_api.builders.sql_builder import SQLBuilder


class JoinPerformanceBenchmark:
    """Benchmark suite for JOIN query performance."""
    
    def __init__(self):
        self.builder = JoinBuilder(quote_identifiers=True)
        self.sql_builder = SQLBuilder()
        self.optimizer = JoinOptimizer()
    
    def benchmark_simple_join(self, iterations: int = 1000) -> dict:
        """Benchmark simple two-table JOIN."""
        joins = JoinsClause(joins=[
            JoinClause(
                join_type=JoinType.INNER,
                source=TableReference(table="orders", alias="o"),
                conditions=[
                    JoinCondition(
                        left_field="users.id",
                        right_field="o.user_id"
                    )
                ]
            )
        ])
        
        times = []
        for _ in range(iterations):
            start = time.perf_counter()
            sql, params = self.builder.build(joins)
            elapsed = time.perf_counter() - start
            times.append(elapsed)
        
        return {
            "name": "Simple JOIN",
            "iterations": iterations,
            "avg_time_ms": statistics.mean(times) * 1000,
            "median_time_ms": statistics.median(times) * 1000,
            "min_time_ms": min(times) * 1000,
            "max_time_ms": max(times) * 1000,
            "p95_time_ms": sorted(times)[int(len(times) * 0.95)] * 1000
        }
    
    def benchmark_multi_table_join(self, num_tables: int = 5, iterations: int = 1000) -> dict:
        """Benchmark multi-table JOIN chain."""
        joins_list = []
        
        for i in range(num_tables - 1):
            joins_list.append(
                JoinClause(
                    join_type=JoinType.INNER,
                    source=TableReference(table=f"table_{i+1}", alias=f"t{i+1}"),
                    conditions=[
                        JoinCondition(
                            left_field=f"t{i}.id" if i > 0 else "t0.id",
                            right_field=f"t{i+1}.ref_id"
                        )
                    ]
                )
            )
        
        joins = JoinsClause(joins=joins_list)
        
        times = []
        for _ in range(iterations):
            start = time.perf_counter()
            sql, params = self.builder.build(joins)
            elapsed = time.perf_counter() - start
            times.append(elapsed)
        
        return {
            "name": f"Multi-table JOIN ({num_tables} tables)",
            "tables": num_tables,
            "iterations": iterations,
            "avg_time_ms": statistics.mean(times) * 1000,
            "median_time_ms": statistics.median(times) * 1000,
            "min_time_ms": min(times) * 1000,
            "max_time_ms": max(times) * 1000,
            "p95_time_ms": sorted(times)[int(len(times) * 0.95)] * 1000
        }
    
    def benchmark_complex_conditions(self, iterations: int = 1000) -> dict:
        """Benchmark JOIN with complex conditions."""
        joins = JoinsClause(joins=[
            JoinClause(
                join_type=JoinType.INNER,
                source=TableReference(table="orders", alias="o"),
                conditions=[
                    JoinCondition(left_field="u.id", right_field="o.user_id"),
                    JoinCondition(
                        left_field="u.region",
                        right_field="o.region",
                        operator=ComparisonOperator.EQ
                    ),
                    JoinCondition(
                        left_field="o.created_at",
                        right_field="u.joined_at",
                        operator=ComparisonOperator.GTE
                    )
                ]
            ),
            JoinClause(
                join_type=JoinType.LEFT,
                source=TableReference(table="products", alias="p"),
                conditions=[
                    JoinCondition(left_field="o.product_id", right_field="p.id"),
                    JoinCondition(
                        left_field="COALESCE(p.category, 'default')",
                        right_field="'electronics'"
                    )
                ]
            )
        ])
        
        times = []
        for _ in range(iterations):
            start = time.perf_counter()
            sql, params = self.builder.build(joins)
            elapsed = time.perf_counter() - start
            times.append(elapsed)
        
        return {
            "name": "Complex JOIN conditions",
            "iterations": iterations,
            "avg_time_ms": statistics.mean(times) * 1000,
            "median_time_ms": statistics.median(times) * 1000,
            "min_time_ms": min(times) * 1000,
            "max_time_ms": max(times) * 1000,
            "p95_time_ms": sorted(times)[int(len(times) * 0.95)] * 1000
        }
    
    def benchmark_join_optimization(self, num_tables: int = 10, iterations: int = 1000) -> dict:
        """Benchmark JOIN order optimization."""
        # Create statistics for tables
        stats = {}
        for i in range(num_tables):
            # Vary table sizes
            stats[f"table_{i}"] = {"row_count": (i + 1) * 1000}
        
        optimizer = JoinOptimizer(statistics=stats)
        
        # Create unoptimized join list
        joins_list = []
        for i in range(num_tables - 1):
            join_type = JoinType.INNER if i % 2 == 0 else JoinType.LEFT
            joins_list.append(
                JoinClause(
                    join_type=join_type,
                    source=TableReference(table=f"table_{num_tables - i - 1}"),
                    conditions=[
                        JoinCondition(left_field="id", right_field="ref_id")
                    ]
                )
            )
        
        times = []
        for _ in range(iterations):
            start = time.perf_counter()
            optimized = optimizer.optimize_join_order(joins_list)
            elapsed = time.perf_counter() - start
            times.append(elapsed)
        
        return {
            "name": f"JOIN optimization ({num_tables} tables)",
            "tables": num_tables,
            "iterations": iterations,
            "avg_time_ms": statistics.mean(times) * 1000,
            "median_time_ms": statistics.median(times) * 1000,
            "min_time_ms": min(times) * 1000,
            "max_time_ms": max(times) * 1000,
            "p95_time_ms": sorted(times)[int(len(times) * 0.95)] * 1000
        }
    
    def benchmark_complete_query_with_joins(self, iterations: int = 1000) -> dict:
        """Benchmark complete query generation with JOINs."""
        query = QueryObject(
            select=SelectClause(fields=[
                SelectField(field="u.id"),
                SelectField(field="u.name"),
                SelectField(field="COUNT(o.id)", alias="order_count"),
                SelectField(field="SUM(oi.quantity * p.price)", alias="total_revenue")
            ]),
            from_clause=FromClause(
                source=TableReference(table="users", alias="u")
            ),
            joins=JoinsClause(joins=[
                JoinClause(
                    join_type=JoinType.LEFT,
                    source=TableReference(table="orders", alias="o"),
                    conditions=[
                        JoinCondition(left_field="u.id", right_field="o.user_id")
                    ]
                ),
                JoinClause(
                    join_type=JoinType.LEFT,
                    source=TableReference(table="order_items", alias="oi"),
                    conditions=[
                        JoinCondition(left_field="o.id", right_field="oi.order_id")
                    ]
                ),
                JoinClause(
                    join_type=JoinType.LEFT,
                    source=TableReference(table="products", alias="p"),
                    conditions=[
                        JoinCondition(left_field="oi.product_id", right_field="p.id")
                    ]
                )
            ]),
            where=WhereClause(
                conditions=[
                    WhereCondition(
                        field="o.status",
                        operator=ComparisonOperator.EQ,
                        value="completed"
                    )
                ]
            )
        )
        
        times = []
        for _ in range(iterations):
            start = time.perf_counter()
            result = self.sql_builder.build_query(query)
            elapsed = time.perf_counter() - start
            times.append(elapsed)
        
        return {
            "name": "Complete query with JOINs",
            "iterations": iterations,
            "avg_time_ms": statistics.mean(times) * 1000,
            "median_time_ms": statistics.median(times) * 1000,
            "min_time_ms": min(times) * 1000,
            "max_time_ms": max(times) * 1000,
            "p95_time_ms": sorted(times)[int(len(times) * 0.95)] * 1000
        }
    
    def run_all_benchmarks(self) -> List[dict]:
        """Run all benchmark tests."""
        results = []
        
        print("Running JOIN performance benchmarks...")
        
        # Simple JOIN
        print("  - Simple JOIN...")
        results.append(self.benchmark_simple_join())
        
        # Multi-table JOINs
        for num_tables in [3, 5, 10]:
            print(f"  - Multi-table JOIN ({num_tables} tables)...")
            results.append(self.benchmark_multi_table_join(num_tables))
        
        # Complex conditions
        print("  - Complex JOIN conditions...")
        results.append(self.benchmark_complex_conditions())
        
        # JOIN optimization
        print("  - JOIN optimization...")
        results.append(self.benchmark_join_optimization())
        
        # Complete query
        print("  - Complete query with JOINs...")
        results.append(self.benchmark_complete_query_with_joins())
        
        return results
    
    def print_results(self, results: List[dict]):
        """Print benchmark results in a formatted table."""
        print("\n" + "="*80)
        print("JOIN Query Performance Benchmark Results")
        print("="*80)
        
        for result in results:
            print(f"\n{result['name']}:")
            print(f"  Iterations: {result['iterations']}")
            if 'tables' in result:
                print(f"  Tables: {result['tables']}")
            print(f"  Average: {result['avg_time_ms']:.3f} ms")
            print(f"  Median: {result['median_time_ms']:.3f} ms")
            print(f"  Min: {result['min_time_ms']:.3f} ms")
            print(f"  Max: {result['max_time_ms']:.3f} ms")
            print(f"  P95: {result['p95_time_ms']:.3f} ms")
            
            # Calculate operations per second
            ops_per_sec = 1000 / result['avg_time_ms']
            print(f"  Throughput: {ops_per_sec:.0f} ops/sec")
        
        print("\n" + "="*80)


def main():
    """Run performance benchmarks."""
    benchmark = JoinPerformanceBenchmark()
    results = benchmark.run_all_benchmarks()
    benchmark.print_results(results)
    
    # Performance assertions
    print("\nPerformance Validation:")
    
    # Simple JOIN should be fast
    simple_join = next(r for r in results if r['name'] == 'Simple JOIN')
    if simple_join['avg_time_ms'] < 1.0:
        print("✓ Simple JOIN performance: EXCELLENT (<1ms)")
    elif simple_join['avg_time_ms'] < 5.0:
        print("✓ Simple JOIN performance: GOOD (<5ms)")
    else:
        print("✗ Simple JOIN performance: NEEDS OPTIMIZATION (>5ms)")
    
    # Multi-table JOIN scaling
    multi_5 = next(r for r in results if '5 tables' in r['name'])
    multi_10 = next(r for r in results if '10 tables' in r['name'])
    
    scaling_factor = multi_10['avg_time_ms'] / multi_5['avg_time_ms']
    if scaling_factor < 3.0:
        print(f"✓ Multi-table JOIN scaling: LINEAR (factor: {scaling_factor:.2f})")
    else:
        print(f"✗ Multi-table JOIN scaling: SUBOPTIMAL (factor: {scaling_factor:.2f})")
    
    # Complete query should be reasonable
    complete = next(r for r in results if 'Complete query' in r['name'])
    if complete['avg_time_ms'] < 10.0:
        print("✓ Complete query performance: GOOD (<10ms)")
    else:
        print("✗ Complete query performance: NEEDS OPTIMIZATION (>10ms)")


if __name__ == "__main__":
    main()