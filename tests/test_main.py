"""
Test cases for the main FastAPI application.
"""

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient


class TestHealthEndpoint:
    """Test cases for the health check endpoint."""
    
    def test_health_check_sync(self, test_client: TestClient):
        """Test health check endpoint with synchronous client."""
        response = test_client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "healthy"
        assert "version" in data
        assert "timestamp" in data
        assert "service" in data
        assert data["service"] == "Universal Query API"
    
    @pytest.mark.asyncio
    async def test_health_check_async(self, async_client: AsyncClient):
        """Test health check endpoint with asynchronous client."""
        response = await async_client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "healthy"
        assert "version" in data
        assert "timestamp" in data
        assert "service" in data


class TestAPIEndpoints:
    """Test cases for API endpoints."""
    
    def test_api_info_endpoint(self, test_client: TestClient):
        """Test API info endpoint."""
        response = test_client.get("/api/v1")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "message" in data
        assert "version" in data
        assert "documentation" in data
        assert data["documentation"] == "/docs"
    
    def test_openapi_schema(self, test_client: TestClient):
        """Test OpenAPI schema endpoint."""
        response = test_client.get("/api/v1/openapi.json")
        assert response.status_code == 200
        
        schema = response.json()
        assert "openapi" in schema
        assert "info" in schema
        assert schema["info"]["title"] == "Universal Query API"
    
    def test_docs_endpoint(self, test_client: TestClient):
        """Test documentation endpoint."""
        response = test_client.get("/docs")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]