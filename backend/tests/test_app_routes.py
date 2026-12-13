"""Every API router should be reachable from the running app."""
from fastapi.testclient import TestClient

from app.main import app


def _paths():
    client = TestClient(app)
    response = client.get("/openapi.json")
    assert response.status_code == 200
    return set(response.json()["paths"])


def test_all_routers_are_mounted():
    paths = _paths()
    for prefix in ("/emails", "/ai", "/google", "/email/staging", "/contacts"):
        assert any(p.startswith(prefix) for p in paths), f"no routes under {prefix}"


def test_root_responds():
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200


def test_cors_origins_come_from_settings():
    from app.core.config import Settings

    settings = Settings(
        FRONTEND_URL="http://localhost:5173/",
        CORS_ORIGINS=" http://localhost:8080, ,http://localhost:5173",
    )
    assert settings.cors_origins == ["http://localhost:5173", "http://localhost:8080"]


def test_cors_allows_the_frontend_origin():
    client = TestClient(app)
    response = client.options(
        "/",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
