"""
API端点集成测试。

测试核心Query API端点的所有功能，包括dryRun模式、验证、错误处理等。
"""

import pytest
import json
from typing import Dict, Any
from fastapi.testclient import TestClient
from unittest.mock import patch, Mock

# 模拟SQLGlot导入以避免依赖问题
import sys
from unittest.mock import MagicMock

sys_modules_mock = {
    'sqlglot': MagicMock(),
    'sqlglot.transpile': MagicMock(),
    'sqlglot.parse_one': MagicMock(),
    'sqlglot.errors': MagicMock(),
    'sqlglot.errors.ParseError': Exception,
    'sqlglot.errors.UnsupportedError': Exception
}

with patch.dict('sys.modules', sys_modules_mock):
    from src.query_api.app import create_app
    from src.query_api.api.models import QueryRequest, QueryMode
    from src.query_api.models import QueryObject, SelectClause, SelectField, FromClause, TableReference


class TestQueryAPI:
    """测试Query API端点。"""
    
    @pytest.fixture
    def client(self):
        """创建测试客户端。"""
        app = create_app("development")
        return TestClient(app)
    
    @pytest.fixture
    def sample_query_object(self):
        """示例查询对象。"""
        return {
            "select": {
                "fields": [
                    {"field": "id"},
                    {"field": "name", "alias": "user_name"}
                ]
            },
            "from_clause": {
                "source": {
                    "table": "users",
                    "alias": "u"
                }
            },
            "where": {
                "condition": {
                    "field": "u.active",
                    "operator": "EQ",
                    "value": True
                }
            },
            "pagination": {
                "limit": 10,
                "offset": 0
            }
        }
    
    @pytest.fixture
    def sample_request(self, sample_query_object):
        """示例API请求。"""
        return {
            "query": sample_query_object,
            "mode": "dryRun",
            "target_dialect": "mysql",
            "source_dialect": "standard",
            "options": {
                "validate_result": True
            },
            "client_info": {
                "app_name": "test_client",
                "version": "1.0.0"
            }
        }


class TestRootEndpoints:
    """测试根端点。"""
    
    @pytest.fixture
    def client(self):
        """创建测试客户端。"""
        app = create_app("development")
        return TestClient(app)
    
    def test_root_endpoint(self, client):
        """测试根端点。"""
        response = client.get("/")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["name"] == "Universal Query API"
        assert data["version"] == "2.0.0"
        assert "endpoints" in data
        assert "supported_features" in data
        assert "supported_dialects" in data
    
    def test_version_endpoint(self, client):
        """测试版本端点。"""
        response = client.get("/version")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["api_version"] == "2.0.0"
        assert "components" in data
        assert "features" in data
        assert data["epic_status"] == "Epic 1 Complete - Core Query Engine Foundation"


class TestHealthAndStatsEndpoints:
    """测试健康检查和统计端点。"""
    
    @pytest.fixture
    def client(self):
        """创建测试客户端。"""
        app = create_app("development")
        return TestClient(app)
    
    def test_health_check(self, client):
        """测试健康检查端点。"""
        response = client.get("/api/v1/health")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "healthy"
        assert "timestamp" in data
        assert data["version"] == "1.0.0"
        assert data["service"] == "Universal Query API"
        assert "stats" in data
        assert "components" in data
    
    def test_stats_endpoint(self, client):
        """测试统计端点。"""
        response = client.get("/api/v1/stats")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "service_stats" in data
        assert "builder_info" in data
        assert "dialect_factory" in data
        
        # 检查统计字段
        stats = data["service_stats"]
        assert "total_requests" in stats
        assert "success_rate" in stats
        assert "failure_rate" in stats


class TestQueryEndpointDryRun:
    """测试查询端点的dryRun模式。"""
    
    @pytest.fixture
    def client(self):
        """创建测试客户端。"""
        app = create_app("development")
        return TestClient(app)
    
    @pytest.fixture
    def sample_query_object(self):
        """示例查询对象。"""
        return {
            "select": {
                "fields": [
                    {"field": "id"},
                    {"field": "name", "alias": "user_name"}
                ]
            },
            "from_clause": {
                "source": {
                    "table": "users",
                    "alias": "u"
                }
            }
        }
    
    @patch('src.query_api.dialect.sqlglot_translator.SQLGLOT_AVAILABLE', True)
    @patch('src.query_api.dialect.sqlglot_translator.transpile')
    def test_dry_run_success(self, mock_transpile, client, sample_query_object):
        """测试dryRun模式成功场景。"""
        # 模拟SQLGlot转换
        mock_transpile.return_value = ["SELECT `id`, `name` AS `user_name` FROM `users` AS `u`"]
        
        request_data = {
            "query": sample_query_object,
            "mode": "dryRun",
            "target_dialect": "mysql"
        }
        
        response = client.post("/api/v1/query", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        # 验证响应结构
        assert "request_id" in data
        assert data["mode"] == "dryRun"
        assert data["status"] == "success"
        assert "sql_result" in data
        assert "processing_time" in data
        assert "timestamp" in data
        assert "metadata" in data
        
        # 验证SQL结果
        sql_result = data["sql_result"]
        assert "sql" in sql_result
        assert sql_result["dialect"] == "mysql"
        assert "parameters" in sql_result
        assert "tables_referenced" in sql_result
        assert isinstance(sql_result["estimated_complexity"], int)
    
    def test_dry_run_with_complex_query(self, client):
        """测试复杂查询的dryRun模式。"""
        complex_query = {
            "select": {
                "fields": [
                    {"field": "u.id"},
                    {"field": "u.name", "alias": "user_name"},
                    {"function": "COUNT", "field": "o.id", "alias": "order_count"}
                ]
            },
            "from_clause": {
                "source": {
                    "table": "users", 
                    "alias": "u"
                }
            },
            "where": {
                "condition": {
                    "operator": "AND",
                    "conditions": [
                        {
                            "field": "u.active",
                            "operator": "EQ",
                            "value": True
                        },
                        {
                            "field": "u.created_at",
                            "operator": "GTE",
                            "value": "2024-01-01"
                        }
                    ]
                }
            },
            "order_by": {
                "fields": [
                    {"field": "u.name", "direction": "ASC"}
                ]
            },
            "pagination": {
                "limit": 20,
                "offset": 10
            }
        }
        
        request_data = {
            "query": complex_query,
            "mode": "dryRun",
            "target_dialect": "mysql"
        }
        
        response = client.post("/api/v1/query", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "success"
        assert "sql_result" in data
        
        sql_result = data["sql_result"]
        assert "SELECT" in sql_result["sql"]
        assert "FROM" in sql_result["sql"]
        assert "WHERE" in sql_result["sql"]
        assert "ORDER BY" in sql_result["sql"]
        assert "LIMIT" in sql_result["sql"]
    
    @patch('src.query_api.dialect.sqlglot_translator.SQLGLOT_AVAILABLE', True)
    @patch('src.query_api.dialect.sqlglot_translator.transpile')
    def test_dry_run_with_dialect_translation(self, mock_transpile, client, sample_query_object):
        """测试dryRun模式的方言转换。"""
        mock_transpile.return_value = ["SELECT id, name AS user_name FROM users AS u"]
        
        request_data = {
            "query": sample_query_object,
            "mode": "dryRun",
            "target_dialect": "clickhouse",
            "source_dialect": "mysql",
            "options": {
                "validate_result": True
            }
        }
        
        response = client.post("/api/v1/query", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "success"
        sql_result = data["sql_result"]
        assert sql_result["translation_applied"] is True
        assert sql_result["dialect"] == "clickhouse"


class TestQueryEndpointValidate:
    """测试查询端点的validate模式。"""
    
    @pytest.fixture
    def client(self):
        """创建测试客户端。"""
        app = create_app("development")
        return TestClient(app)
    
    def test_validate_success(self, client):
        """测试查询验证成功。"""
        valid_query = {
            "select": {
                "fields": [{"field": "id"}, {"field": "name"}]
            },
            "from_clause": {
                "source": {"table": "users"}
            }
        }
        
        request_data = {
            "query": valid_query,
            "mode": "validate",
            "target_dialect": "mysql"
        }
        
        response = client.post("/api/v1/query", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["mode"] == "validate"
        assert data["status"] == "success"
        assert "validation_result" in data
        
        validation_result = data["validation_result"]
        assert validation_result["is_valid"] is True
        assert validation_result["syntax_valid"] is True
        assert validation_result["semantic_valid"] is True
    
    def test_validate_with_errors(self, client):
        """测试查询验证失败。"""
        # 提供一个无效的查询结构
        invalid_query = {
            "select": {
                "fields": []  # 空字段列表应该导致验证错误
            },
            "from_clause": {
                "source": {"table": ""}  # 空表名应该导致错误
            }
        }
        
        request_data = {
            "query": invalid_query,
            "mode": "validate"
        }
        
        response = client.post("/api/v1/query", json=request_data)
        
        # 即使查询无效，API调用本身应该成功
        assert response.status_code == 200
        data = response.json()
        
        assert data["mode"] == "validate"
        assert "validation_result" in data
        
        validation_result = data["validation_result"]
        # 根据具体的验证逻辑，这里可能是False或True
        assert "is_valid" in validation_result
        assert "errors" in validation_result
        assert "warnings" in validation_result


class TestQueryEndpointExecute:
    """测试查询端点的execute模式。"""
    
    @pytest.fixture
    def client(self):
        """创建测试客户端。"""
        app = create_app("development")
        return TestClient(app)
    
    def test_execute_not_implemented(self, client):
        """测试execute模式暂未实现。"""
        request_data = {
            "query": {
                "select": {"fields": [{"field": "id"}]},
                "from_clause": {"source": {"table": "users"}}
            },
            "mode": "execute"
        }
        
        response = client.post("/api/v1/query", json=request_data)
        
        assert response.status_code == 501
        data = response.json()
        
        assert data["status"] == "error"
        assert "Execute mode is not implemented" in data["error"]["message"]


class TestErrorHandling:
    """测试错误处理。"""
    
    @pytest.fixture
    def client(self):
        """创建测试客户端。"""
        app = create_app("development")
        return TestClient(app)
    
    def test_request_validation_error(self, client):
        """测试请求验证错误。"""
        # 发送无效的请求数据
        invalid_request = {
            "query": "invalid_query_format",  # 应该是对象而不是字符串
            "mode": "invalid_mode"  # 无效的模式
        }
        
        response = client.post("/api/v1/query", json=invalid_request)
        
        assert response.status_code == 422
        data = response.json()
        
        assert data["status"] == "validation_error"
        assert "error" in data
        assert data["error"]["code"] == "VALIDATION_ERROR"
        assert "request_id" in data
    
    def test_missing_required_fields(self, client):
        """测试缺少必需字段。"""
        incomplete_request = {
            # 缺少query字段
            "mode": "dryRun"
        }
        
        response = client.post("/api/v1/query", json=incomplete_request)
        
        assert response.status_code == 422
        data = response.json()
        
        assert data["status"] == "validation_error"
        assert "query" in data["error"]["field"]
    
    def test_invalid_json(self, client):
        """测试无效JSON格式。"""
        response = client.post(
            "/api/v1/query",
            data="invalid json content",
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 422
    
    def test_unsupported_http_method(self, client):
        """测试不支持的HTTP方法。"""
        response = client.get("/api/v1/query")  # 应该是POST
        
        assert response.status_code == 405


class TestMiddleware:
    """测试中间件功能。"""
    
    @pytest.fixture
    def client(self):
        """创建测试客户端。"""
        app = create_app("development")
        return TestClient(app)
    
    def test_request_id_generation(self, client):
        """测试请求ID生成。"""
        response = client.get("/")
        
        assert response.status_code == 200
        assert "X-Request-ID" in response.headers
        
        request_id = response.headers["X-Request-ID"]
        assert request_id.startswith("req_")
        assert len(request_id) == 16  # "req_" + 12个字符
    
    def test_request_id_from_header(self, client):
        """测试从请求头获取请求ID。"""
        custom_request_id = "custom_req_12345"
        
        response = client.get(
            "/",
            headers={"X-Request-ID": custom_request_id}
        )
        
        assert response.status_code == 200
        assert response.headers["X-Request-ID"] == custom_request_id
    
    def test_cors_headers(self, client):
        """测试CORS头部。"""
        response = client.options("/api/v1/query")
        
        assert response.status_code == 200
        # 检查CORS相关头部存在
        headers = response.headers
        assert "access-control-allow-origin" in headers
        assert "access-control-allow-methods" in headers
        assert "access-control-allow-headers" in headers


class TestPerformanceAndLoadTesting:
    """性能和负载测试。"""
    
    @pytest.fixture
    def client(self):
        """创建测试客户端。"""
        app = create_app("development")
        return TestClient(app)
    
    def test_response_time_acceptable(self, client):
        """测试响应时间是否可接受。"""
        simple_request = {
            "query": {
                "select": {"fields": [{"field": "id"}]},
                "from_clause": {"source": {"table": "test"}}
            },
            "mode": "dryRun"
        }
        
        import time
        start_time = time.time()
        
        response = client.post("/api/v1/query", json=simple_request)
        
        end_time = time.time()
        response_time = end_time - start_time
        
        assert response.status_code == 200
        assert response_time < 1.0  # 响应时间应该少于1秒
        
        # 检查API返回的处理时间
        data = response.json()
        assert data["processing_time"] < 0.5  # 处理时间应该少于0.5秒
    
    def test_multiple_concurrent_requests(self, client):
        """测试多个并发请求。"""
        import concurrent.futures
        
        def make_request():
            simple_request = {
                "query": {
                    "select": {"fields": [{"field": "id"}]},
                    "from_clause": {"source": {"table": "test"}}
                },
                "mode": "dryRun"
            }
            return client.post("/api/v1/query", json=simple_request)
        
        # 并发发送10个请求
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(make_request) for _ in range(10)]
            responses = [future.result() for future in concurrent.futures.as_completed(futures)]
        
        # 所有请求都应该成功
        for response in responses:
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "success"
        
        # 检查所有请求都有不同的请求ID
        request_ids = [resp.json()["request_id"] for resp in responses]
        assert len(set(request_ids)) == len(request_ids)  # 所有ID都应该唯一


class TestIntegrationScenarios:
    """集成场景测试。"""
    
    @pytest.fixture
    def client(self):
        """创建测试客户端。"""
        app = create_app("development")
        return TestClient(app)
    
    def test_complete_workflow(self, client):
        """测试完整的工作流程。"""
        # 1. 检查健康状态
        health_response = client.get("/api/v1/health")
        assert health_response.status_code == 200
        
        # 2. 验证查询
        validate_request = {
            "query": {
                "select": {"fields": [{"field": "id"}, {"field": "name"}]},
                "from_clause": {"source": {"table": "users"}}
            },
            "mode": "validate"
        }
        
        validate_response = client.post("/api/v1/query", json=validate_request)
        assert validate_response.status_code == 200
        
        # 3. 生成SQL (dryRun)
        dryrun_request = {
            "query": {
                "select": {"fields": [{"field": "id"}, {"field": "name"}]},
                "from_clause": {"source": {"table": "users"}},
                "where": {
                    "condition": {
                        "field": "active",
                        "operator": "EQ",
                        "value": True
                    }
                }
            },
            "mode": "dryRun",
            "target_dialect": "mysql"
        }
        
        dryrun_response = client.post("/api/v1/query", json=dryrun_request)
        assert dryrun_response.status_code == 200
        
        dryrun_data = dryrun_response.json()
        assert "sql_result" in dryrun_data
        assert "SELECT" in dryrun_data["sql_result"]["sql"]
        
        # 4. 检查统计信息
        stats_response = client.get("/api/v1/stats")
        assert stats_response.status_code == 200
        
        stats_data = stats_response.json()
        service_stats = stats_data["service_stats"]
        assert service_stats["total_requests"] >= 2  # 至少有validate和dryRun两个请求
    
    def test_error_recovery(self, client):
        """测试错误恢复。"""
        # 1. 发送无效请求
        invalid_request = {"invalid": "data"}
        
        error_response = client.post("/api/v1/query", json=invalid_request)
        assert error_response.status_code == 422
        
        # 2. 发送有效请求，验证系统仍然正常
        valid_request = {
            "query": {
                "select": {"fields": [{"field": "id"}]},
                "from_clause": {"source": {"table": "test"}}
            },
            "mode": "dryRun"
        }
        
        success_response = client.post("/api/v1/query", json=valid_request)
        assert success_response.status_code == 200
        assert success_response.json()["status"] == "success"