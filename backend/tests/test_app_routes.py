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
