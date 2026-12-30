"""Tests for Phase 1 root, health, and OpenAPI docs endpoints."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_endpoint() -> None:
    """Root endpoint should return application metadata and docs URL."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["application"] == "MuleTrace India"
    assert data["docs_url"] == "/docs"
    assert data["health_url"] == "/health"


def test_health_endpoint() -> None:
    """Health endpoint should report healthy status."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "application": "MuleTrace India",
    }


def test_swagger_docs_accessible() -> None:
    """Swagger UI and OpenAPI schema should be accessible."""
    docs_response = client.get("/docs")
    assert docs_response.status_code == 200

    openapi_response = client.get("/openapi.json")
    assert openapi_response.status_code == 200
    assert openapi_response.json()["info"]["title"] == "MuleTrace India"


def test_cors_headers_for_local_frontend() -> None:
    """CORS middleware should allow requests from local React dev origins."""
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"

