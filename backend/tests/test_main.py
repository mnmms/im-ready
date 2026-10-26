from fastapi.testclient import TestClient

from app.errors import ApiError
from app.main import app


@app.get("/_test_error")
def _raise_test_error():
    raise ApiError(418, "TEST", "테스트")


client = TestClient(app)


def test_health_returns_ok():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_cors_preflight_allows_local_frontend_without_token():
    res = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert res.status_code == 200
    assert res.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_api_error_uses_error_envelope():
    res = client.get("/_test_error")
    assert res.status_code == 418
    assert res.json() == {"error": {"code": "TEST", "message": "테스트"}}
