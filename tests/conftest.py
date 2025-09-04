"""
Test configuration and fixtures for Universal Query API tests.
"""

import pytest
import pytest_asyncio
from httpx import AsyncClient
from fastapi.testclient import TestClient

from src.query_api.main import app


@pytest.fixture
def test_client() -> TestClient:
    """
    Create a test client for synchronous testing.
    
    Returns:
        TestClient instance for the FastAPI app
    """
    return TestClient(app)


@pytest_asyncio.fixture
async def async_client() -> AsyncClient:
    """
    Create an async test client for asynchronous testing.
    
    Returns:
        AsyncClient instance for the FastAPI app
    """
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client


@pytest.fixture(scope="session")
def test_settings():
    """
    Test configuration settings.
    
    Returns:
        Dict with test configuration
    """
    return {
        "testing": True,
        "log_level": "DEBUG",
        "database_url": "sqlite:///:memory:"
    }