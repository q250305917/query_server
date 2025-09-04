"""
Universal Query API Python客户端SDK模板。

这是一个完整的Python SDK实现，提供了简洁易用的API接口。
"""

import json
import asyncio
import logging
from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, asdict
from datetime import datetime
import aiohttp


# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class QueryField:
    """查询字段定义。"""
    field: str
    alias: Optional[str] = None
    window: Optional[Dict[str, Any]] = None


@dataclass 
class TableSource:
    """表源定义。"""
    table: str
    alias: Optional[str] = None


@dataclass
class JoinClause:
    """JOIN子句定义。"""
    type: str  # INNER, LEFT, RIGHT, FULL
    target: Union[TableSource, Dict]
    on: Dict[str, Any]


@dataclass
class Condition:
    """条件定义。"""
    field: Optional[str] = None
    operator: Optional[str] = None
    value: Optional[Any] = None
    type: Optional[str] = None  # AND, OR for composite conditions
    conditions: Optional[List['Condition']] = None


@dataclass
class QueryBuilder:
    """结构化查询构建器。"""
    select: Optional[Dict[str, Any]] = None
    from_clause: Optional[Dict[str, Any]] = None
    joins: Optional[List[Dict[str, Any]]] = None
    where: Optional[Dict[str, Any]] = None
    group_by: Optional[Dict[str, Any]] = None
    having: Optional[Dict[str, Any]] = None
    order_by: Optional[Dict[str, Any]] = None
    limit: Optional[int] = None
    
    def select_fields(self, fields: List[Union[str, QueryField]]) -> 'QueryBuilder':
        """设置SELECT字段。"""
        field_list = []
        for field in fields:
            if isinstance(field, str):
                field_list.append({"field": field})
            elif isinstance(field, QueryField):
                field_dict = {"field": field.field}
                if field.alias:
                    field_dict["alias"] = field.alias
                if field.window:
                    field_dict["window"] = field.window
                field_list.append(field_dict)
            else:
                field_list.append(field)
        
        self.select = {"fields": field_list}
        return self
    
    def from_table(self, table: str, alias: Optional[str] = None) -> 'QueryBuilder':
        """设置FROM子句。"""
        source = {"table": table}
        if alias:
            source["alias"] = alias
        self.from_clause = {"source": source}
        return self
    
    def join(self, join_type: str, table: str, on_condition: Dict, 
             table_alias: Optional[str] = None) -> 'QueryBuilder':
        """添加JOIN子句。"""
        if not self.joins:
            self.joins = []
        
        target = {"table": table}
        if table_alias:
            target["alias"] = table_alias
            
        self.joins.append({
            "type": join_type.upper(),
            "target": target,
            "on": on_condition
        })
        return self
    
    def where_condition(self, field: str, operator: str, value: Any) -> 'QueryBuilder':
        """设置WHERE条件。"""
        self.where = {
            "condition": {
                "field": field,
                "operator": operator,
                "value": value
            }
        }
        return self
    
    def group_by_fields(self, fields: List[str]) -> 'QueryBuilder':
        """设置GROUP BY字段。"""
        self.group_by = {"fields": fields}
        return self
    
    def having_condition(self, field: str, operator: str, value: Any) -> 'QueryBuilder':
        """设置HAVING条件。"""
        self.having = {
            "condition": {
                "field": field,
                "operator": operator,
                "value": value
            }
        }
        return self
    
    def order_by_field(self, field: str, direction: str = "ASC") -> 'QueryBuilder':
        """设置ORDER BY字段。"""
        if not self.order_by:
            self.order_by = {"fields": []}
        
        self.order_by["fields"].append({
            "field": field,
            "direction": direction.upper()
        })
        return self
    
    def limit_rows(self, count: int) -> 'QueryBuilder':
        """设置LIMIT。"""
        self.limit = count
        return self
    
    def build(self) -> Dict[str, Any]:
        """构建查询对象。"""
        query = {}
        
        if self.select:
            query["select"] = self.select
        if self.from_clause:
            query["from_clause"] = self.from_clause
        if self.joins:
            query["joins"] = self.joins
        if self.where:
            query["where"] = self.where
        if self.group_by:
            query["group_by"] = self.group_by
        if self.having:
            query["having"] = self.having
        if self.order_by:
            query["order_by"] = self.order_by
        if self.limit:
            query["limit"] = self.limit
            
        return query


class UniversalQueryAPIError(Exception):
    """API错误基类。"""
    def __init__(self, message: str, status_code: int = None, 
                 error_code: str = None, request_id: str = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.request_id = request_id


class AuthenticationError(UniversalQueryAPIError):
    """认证错误。"""
    pass


class PermissionError(UniversalQueryAPIError):
    """权限错误。"""
    pass


class ValidationError(UniversalQueryAPIError):
    """验证错误。"""
    pass


class ServerError(UniversalQueryAPIError):
    """服务器错误。"""
    pass


class UniversalQueryAPIClient:
    """Universal Query API Python客户端。"""
    
    def __init__(self, base_url: str, api_key: str, 
                 timeout: float = 30.0, debug: bool = False):
        """
        初始化API客户端。
        
        Args:
            base_url: API服务器基础URL
            api_key: API密钥
            timeout: 请求超时时间（秒）
            debug: 是否启用调试模式
        """
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.debug = debug
        
        # 设置日志级别
        if debug:
            logging.getLogger(__name__).setLevel(logging.DEBUG)
        
        logger.info(f"Universal Query API客户端初始化完成: {base_url}")
    
    async def _make_request(self, method: str, endpoint: str, 
                          data: Dict = None, params: Dict = None) -> Dict[str, Any]:
        """发送HTTP请求。"""
        url = f"{self.base_url}{endpoint}"
        headers = {
            "Content-Type": "application/json",
            "X-API-Key": self.api_key,
            "User-Agent": "UniversalQueryAPI-Python-Client/1.0.0"
        }
        
        if self.debug:
            logger.debug(f"{method} {url}")
            if data:
                logger.debug(f"Request body: {json.dumps(data, indent=2)}")
        
        async with aiohttp.ClientSession(timeout=self.timeout) as session:
            try:
                async with session.request(
                    method=method,
                    url=url,
                    headers=headers,
                    json=data,
                    params=params
                ) as response:
                    response_data = await response.json()
                    
                    if self.debug:
                        logger.debug(f"Response status: {response.status}")
                        logger.debug(f"Response body: {json.dumps(response_data, indent=2)}")
                    
                    if response.status == 200:
                        return response_data
                    elif response.status == 401:
                        raise AuthenticationError(
                            message=response_data.get("error", {}).get("message", "认证失败"),
                            status_code=response.status,
                            error_code=response_data.get("error", {}).get("code"),
                            request_id=response_data.get("request_id")
                        )
                    elif response.status == 403:
                        raise PermissionError(
                            message=response_data.get("error", {}).get("message", "权限不足"),
                            status_code=response.status,
                            error_code=response_data.get("error", {}).get("code"),
                            request_id=response_data.get("request_id")
                        )
                    elif response.status == 422:
                        errors = response_data.get("errors", [])
                        error_messages = [err.get("message", "") for err in errors]
                        raise ValidationError(
                            message="; ".join(error_messages) or "数据验证失败",
                            status_code=response.status,
                            error_code=response_data.get("error", {}).get("code"),
                            request_id=response_data.get("request_id")
                        )
                    elif response.status >= 500:
                        raise ServerError(
                            message=response_data.get("error", {}).get("message", "服务器内部错误"),
                            status_code=response.status,
                            error_code=response_data.get("error", {}).get("code"),
                            request_id=response_data.get("request_id")
                        )
                    else:
                        raise UniversalQueryAPIError(
                            message=f"API请求失败: HTTP {response.status}",
                            status_code=response.status,
                            request_id=response_data.get("request_id")
                        )
                        
            except aiohttp.ClientError as e:
                raise UniversalQueryAPIError(f"网络请求失败: {e}")
    
    async def dry_run_query(self, query: Union[Dict, QueryBuilder], 
                           target_dialect: str = "mysql",
                           source_dialect: Optional[str] = None,
                           options: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        执行dryRun查询，生成SQL但不执行。
        
        Args:
            query: 查询对象或QueryBuilder实例
            target_dialect: 目标数据库方言
            source_dialect: 源数据库方言（可选）
            options: 查询选项
            
        Returns:
            包含生成SQL的响应字典
        """
        if isinstance(query, QueryBuilder):
            query = query.build()
        
        request_data = {
            "query": query,
            "mode": "dryRun", 
            "target_dialect": target_dialect
        }
        
        if source_dialect:
            request_data["source_dialect"] = source_dialect
        if options:
            request_data["options"] = options
        
        return await self._make_request("POST", "/api/v1/query", request_data)
    
    async def validate_query(self, query: Union[Dict, QueryBuilder],
                           target_dialect: str = "mysql",
                           options: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        验证查询有效性。
        
        Args:
            query: 查询对象或QueryBuilder实例
            target_dialect: 目标数据库方言
            options: 验证选项
            
        Returns:
            包含验证结果的响应字典
        """
        if isinstance(query, QueryBuilder):
            query = query.build()
        
        request_data = {
            "query": query,
            "mode": "validate",
            "target_dialect": target_dialect
        }
        
        if options:
            request_data["options"] = options
        
        return await self._make_request("POST", "/api/v1/query", request_data)
    
    async def execute_query(self, query: Union[Dict, QueryBuilder],
                          target_dialect: str = "mysql",
                          options: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        执行查询并返回结果。
        
        注意：当前版本可能不支持execute模式。
        
        Args:
            query: 查询对象或QueryBuilder实例
            target_dialect: 目标数据库方言
            options: 执行选项
            
        Returns:
            包含查询结果的响应字典
        """
        if isinstance(query, QueryBuilder):
            query = query.build()
        
        request_data = {
            "query": query,
            "mode": "execute",
            "target_dialect": target_dialect
        }
        
        if options:
            request_data["options"] = options
        
        return await self._make_request("POST", "/api/v1/query", request_data)
    
    async def get_health(self) -> Dict[str, Any]:
        """获取服务健康状态。"""
        return await self._make_request("GET", "/api/v1/health")
    
    async def get_stats(self) -> Dict[str, Any]:
        """获取服务统计信息。"""
        return await self._make_request("GET", "/api/v1/stats")
    
    async def get_datasources(self) -> Dict[str, Any]:
        """获取数据源列表。"""
        return await self._make_request("GET", "/api/v1/config/datasources")
    
    async def get_system_status(self) -> Dict[str, Any]:
        """获取系统状态。"""
        return await self._make_request("GET", "/api/v1/config/status")
    
    # 便捷的查询构建方法
    def query(self) -> QueryBuilder:
        """创建新的查询构建器。"""
        return QueryBuilder()
    
    def select(self, *fields) -> QueryBuilder:
        """创建SELECT查询构建器。"""
        return QueryBuilder().select_fields(list(fields))


# 便捷函数
def create_client(base_url: str, api_key: str, **kwargs) -> UniversalQueryAPIClient:
    """创建API客户端实例。"""
    return UniversalQueryAPIClient(base_url, api_key, **kwargs)


# 使用示例
async def example_usage():
    """使用示例代码。"""
    
    # 1. 创建客户端
    client = create_client(
        base_url="http://localhost:8000",
        api_key="your-api-key-here",
        debug=True
    )
    
    # 2. 健康检查
    try:
        health = await client.get_health()
        print(f"服务状态: {health['status']}")
    except Exception as e:
        print(f"健康检查失败: {e}")
        return
    
    # 3. 使用查询构建器创建查询
    query = (client.query()
            .select_fields([
                QueryField("id"),
                QueryField("name", alias="user_name"),
                QueryField("email")
            ])
            .from_table("users", alias="u")
            .where_condition("u.active", "EQ", True)
            .order_by_field("u.name", "ASC")
            .limit_rows(10))
    
    # 4. 执行dryRun查询
    try:
        result = await client.dry_run_query(
            query=query,
            target_dialect="mysql",
            options={"optimize": True}
        )
        
        print(f"请求ID: {result['request_id']}")
        print(f"生成的SQL: {result['sql_result']['sql']}")
        print(f"参数: {result['sql_result']['parameters']}")
        
    except ValidationError as e:
        print(f"查询验证失败: {e.message}")
        print(f"请求ID: {e.request_id}")
        
    except AuthenticationError as e:
        print(f"认证失败: {e.message}")
        
    except PermissionError as e:
        print(f"权限不足: {e.message}")
        
    except ServerError as e:
        print(f"服务器错误: {e.message}")
        
    except UniversalQueryAPIError as e:
        print(f"API错误: {e.message}")
    
    # 5. 复杂查询示例
    complex_query = (client.query()
                    .select_fields([
                        QueryField("u.name", alias="user_name"),
                        QueryField("COUNT(o.id)", alias="order_count"),
                        QueryField("SUM(o.amount)", alias="total_amount")
                    ])
                    .from_table("users", alias="u")
                    .join("LEFT", "orders", 
                          {"field": "u.id", "operator": "EQ", "value": {"field": "o.user_id"}},
                          table_alias="o")
                    .group_by_fields(["u.id", "u.name"])
                    .having_condition("COUNT(o.id)", "GT", 5)
                    .order_by_field("total_amount", "DESC")
                    .limit_rows(20))
    
    try:
        result = await client.dry_run_query(
            query=complex_query,
            target_dialect="clickhouse",
            source_dialect="mysql"
        )
        
        print("\n复杂查询结果:")
        print(f"SQL: {result['sql_result']['sql']}")
        if result['sql_result']['translation_applied']:
            print("已应用方言转换")
            for warning in result['sql_result']['translation_warnings']:
                print(f"警告: {warning}")
                
    except Exception as e:
        print(f"复杂查询失败: {e}")
    
    # 6. 获取统计信息
    try:
        stats = await client.get_stats()
        print(f"\n服务统计:")
        print(f"成功率: {stats['service_stats']['success_rate']:.2%}")
        print(f"平均响应时间: {stats['service_stats']['avg_response_time']:.3f}秒")
        
    except PermissionError:
        print("获取统计信息需要CONFIG_READ权限")


if __name__ == "__main__":
    # 运行示例
    asyncio.run(example_usage())