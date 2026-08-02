from fastapi.testclient import TestClient

from trademind.main import app


def test_health() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_local_frontend_cors_preflight_is_allowed() -> None:
    for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
        with TestClient(app) as client:
            response = client.options(
                "/api/v1/imports",
                headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "GET",
                    "Access-Control-Request-Headers": "X-User-Id",
                },
            )

        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
        assert "X-User-Id" in response.headers["access-control-allow-headers"]
