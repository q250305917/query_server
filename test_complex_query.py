#!/usr/bin/env python3
"""
复杂SQL查询测试脚本
基于Universal Query API规范构建复杂的CTE查询
"""

import json
import httpx
import asyncio
from typing import Dict, Any


class ComplexQueryTester:
    """复杂查询测试器"""
    
    def __init__(self, base_url: str = "http://localhost:8001"):
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def test_complex_cte_query(self):
        """测试复杂的CTE查询 - 客户销售分析"""
        print("🔍 测试复杂CTE查询：客户销售趋势分析")
        
        # 构建复杂查询：分析客户月度销售趋势，包含同比、环比和市场占比
        complex_query = {
            "dataSource": "clickhouse_analytics", 
            "dryRun": True,  # 只生成SQL不执行
            "params": {
                "start_date": "2024-01-01",
                "end_date": "2024-12-31",
                "min_order_amount": 100
            },
            "cacheControl": {
                "ttl": 1800,  # 30分钟缓存
                "force_refresh": False
            },
            "ctes": [
                {
                    "alias": "monthly_customer_sales",
                    "query": {
                        "from": {
                            "table": {"database": "sales", "name": "orders"},
                            "alias": "o"
                        },
                        "select": [
                            {"expr": "toStartOfMonth(o.order_date)", "alias": "sale_month"},
                            {"expr": "c.customer_id"},
                            {"expr": "c.customer_name"},
                            {"expr": "c.region"},
                            {"expr": "COUNT(o.order_id)", "alias": "order_count"},
                            {"expr": "SUM(o.total_amount)", "alias": "monthly_revenue"},
                            {"expr": "AVG(o.total_amount)", "alias": "avg_order_value"},
                            {"expr": "MAX(o.total_amount)", "alias": "max_order_value"}
                        ],
                        "joins": [
                            {
                                "table": {"database": "crm", "name": "customers"},
                                "alias": "c",
                                "type": "inner", 
                                "on": "o.customer_id = c.customer_id"
                            }
                        ],
                        "wheres": {
                            "conjunction": "and",
                            "conditions": [
                                {"field": "o.order_date", "operator": "gte", "value": "@start_date"},
                                {"field": "o.order_date", "operator": "lte", "value": "@end_date"},
                                {"field": "o.total_amount", "operator": "gte", "value": "@min_order_amount"},
                                {"field": "o.status", "operator": "in", "value": ["'completed'", "'shipped'"]}
                            ]
                        },
                        "group_by": [
                            "sale_month", 
                            "c.customer_id", 
                            "c.customer_name",
                            "c.region"
                        ]
                    }
                },
                {
                    "alias": "market_totals",
                    "query": {
                        "from": {
                            "table": {"name": "monthly_customer_sales"},
                            "alias": "mcs"
                        },
                        "select": [
                            {"expr": "sale_month"},
                            {"expr": "region"},
                            {"expr": "SUM(monthly_revenue)", "alias": "market_total"},
                            {"expr": "COUNT(DISTINCT customer_id)", "alias": "active_customers"}
                        ],
                        "group_by": ["sale_month", "region"]
                    }
                },
                {
                    "alias": "enriched_metrics", 
                    "query": {
                        "from": {
                            "table": {"name": "monthly_customer_sales"},
                            "alias": "mcs"
                        },
                        "select": [
                            {"expr": "mcs.*"},
                            # 环比增长率
                            {"expr": "LAG(monthly_revenue, 1) OVER (PARTITION BY customer_id ORDER BY sale_month)", "alias": "prev_month_revenue"},
                            # 同比数据
                            {"expr": "LAG(monthly_revenue, 12) OVER (PARTITION BY customer_id ORDER BY sale_month)", "alias": "yoy_revenue"},
                            # 累计销售额
                            {"expr": "SUM(monthly_revenue) OVER (PARTITION BY customer_id ORDER BY sale_month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)", "alias": "cumulative_revenue"},
                            # 市场份额
                            {"expr": "mt.market_total"},
                            {"expr": "mt.active_customers"},
                            {"expr": "monthly_revenue / mt.market_total * 100", "alias": "market_share_pct"}
                        ],
                        "joins": [
                            {
                                "table": {"name": "market_totals"},
                                "alias": "mt",
                                "type": "left",
                                "on": "mcs.sale_month = mt.sale_month AND mcs.region = mt.region"
                            }
                        ]
                    }
                }
            ],
            "query": {
                "from": {
                    "table": {"name": "enriched_metrics"},
                    "alias": "em"
                },
                "select": [
                    {"expr": "sale_month"},
                    {"expr": "customer_name"},
                    {"expr": "region"},
                    {"expr": "order_count"},
                    {"expr": "monthly_revenue"},
                    {"expr": "avg_order_value"},
                    # 计算环比增长率
                    {"expr": "CASE WHEN prev_month_revenue > 0 THEN (monthly_revenue - prev_month_revenue) / prev_month_revenue * 100 ELSE NULL END", "alias": "mom_growth_pct"},
                    # 计算同比增长率  
                    {"expr": "CASE WHEN yoy_revenue > 0 THEN (monthly_revenue - yoy_revenue) / yoy_revenue * 100 ELSE NULL END", "alias": "yoy_growth_pct"},
                    {"expr": "cumulative_revenue"},
                    {"expr": "market_share_pct"},
                    {"expr": "active_customers"},
                    # 客户排名
                    {"expr": "RANK() OVER (PARTITION BY sale_month, region ORDER BY monthly_revenue DESC)", "alias": "revenue_rank"}
                ],
                "wheres": {
                    "conjunction": "and", 
                    "comment": "筛选高价值客户和活跃月份",
                    "groups": [
                        {
                            "conjunction": "or",
                            "conditions": [
                                {"field": "monthly_revenue", "operator": "gte", "value": 5000},
                                {"field": "market_share_pct", "operator": "gte", "value": 5.0}
                            ]
                        }
                    ],
                    "conditions": [
                        {"field": "order_count", "operator": "gte", "value": 2}
                    ]
                },
                "having": {
                    "conjunction": "and",
                    "conditions": [
                        {"field": "COUNT(*)", "operator": "gte", "value": 1}
                    ]
                },
                "order_by": [
                    {"expr": "sale_month", "desc": True},
                    {"expr": "revenue_rank", "desc": False},
                    {"expr": "monthly_revenue", "desc": True}
                ],
                "limit": 100,
                "offset": 0
            }
        }
        
        return complex_query
    
    async def test_aggregation_query(self):
        """测试聚合查询 - 区域销售统计"""
        print("📊 测试聚合查询：区域销售统计分析")
        
        aggregation_query = {
            "dataSource": "mysql_analytics",
            "dryRun": True,
            "params": {
                "year": "2024", 
                "min_customers": 10
            },
            "query": {
                "from": {
                    "table": {"database": "analytics", "name": "sales_summary"},
                    "alias": "ss"
                },
                "select": [
                    {"expr": "ss.region"},
                    {"expr": "COUNT(DISTINCT ss.customer_id)", "alias": "unique_customers"},
                    {"expr": "SUM(ss.total_orders)", "alias": "total_orders"},
                    {"expr": "SUM(ss.revenue)", "alias": "total_revenue"},
                    {"expr": "AVG(ss.revenue)", "alias": "avg_revenue_per_customer"},
                    {"expr": "SUM(ss.revenue) / SUM(SUM(ss.revenue)) OVER () * 100", "alias": "revenue_share_pct"},
                    {"expr": "STDDEV(ss.revenue)", "alias": "revenue_stddev"}
                ],
                "joins": [
                    {
                        "table": {"database": "geo", "name": "regions"},
                        "alias": "r",
                        "type": "left",
                        "on": "ss.region = r.region_code"
                    }
                ],
                "wheres": {
                    "conjunction": "and",
                    "conditions": [
                        {"field": "YEAR(ss.order_date)", "operator": "eq", "value": "@year"},
                        {"field": "ss.revenue", "operator": "gt", "value": 0},
                        {"field": "r.is_active", "operator": "eq", "value": True}
                    ]
                },
                "group_by": ["ss.region"],
                "having": {
                    "conjunction": "and", 
                    "conditions": [
                        {"field": "COUNT(DISTINCT ss.customer_id)", "operator": "gte", "value": "@min_customers"},
                        {"field": "SUM(ss.revenue)", "operator": "gte", "value": 50000}
                    ]
                },
                "order_by": [
                    {"expr": "total_revenue", "desc": True}
                ],
                "limit": 20
            }
        }
        
        return aggregation_query
    
    async def execute_query(self, query: Dict[str, Any]) -> Dict[str, Any]:
        """执行查询"""
        try:
            response = await self.client.post(
                f"{self.base_url}/api/v1/query",
                json=query,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                print(f"❌ 查询失败: {response.status_code}")
                print(f"错误信息: {response.text}")
                return None
                
        except Exception as e:
            print(f"❌ 请求异常: {e}")
            return None
    
    async def run_tests(self):
        """运行所有测试"""
        print("🚀 开始复杂SQL查询测试\n")
        
        # 测试1: 复杂CTE查询
        print("=" * 80)
        cte_query = await self.test_complex_cte_query()
        print("📝 复杂CTE查询JSON结构:")
        print(json.dumps(cte_query, indent=2, ensure_ascii=False))
        
        print("\n🔄 执行查询...")
        result1 = await self.execute_query(cte_query)
        
        if result1:
            print("✅ CTE查询构建成功!")
            if 'sql' in result1:
                print("🔍 生成的SQL:")
                print(result1['sql'])
            if 'execution_time' in result1:
                print(f"⏱️  构建耗时: {result1['execution_time']:.3f}秒")
        
        # 测试2: 聚合查询
        print("\n" + "=" * 80)
        agg_query = await self.test_aggregation_query()
        print("📝 聚合查询JSON结构:")
        print(json.dumps(agg_query, indent=2, ensure_ascii=False))
        
        print("\n🔄 执行查询...")
        result2 = await self.execute_query(agg_query)
        
        if result2:
            print("✅ 聚合查询构建成功!")
            if 'sql' in result2:
                print("🔍 生成的SQL:")
                print(result2['sql'])
            if 'execution_time' in result2:
                print(f"⏱️  构建耗时: {result2['execution_time']:.3f}秒")
        
        print("\n" + "=" * 80)
        print("🎉 测试完成!")
    
    async def close(self):
        """关闭客户端"""
        await self.client.aclose()


async def main():
    """主函数"""
    tester = ComplexQueryTester()
    try:
        await tester.run_tests()
    finally:
        await tester.close()


if __name__ == "__main__":
    asyncio.run(main())