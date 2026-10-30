import httpx
import pytest
from fastapi.testclient import TestClient

from app.errors import ApiError
from app.main import app


@app.get("/_test_error")
def _raise_test_error():
    raise ApiError(418, "TEST", "테스트")


@app.get("/_test_db_down/{kind}")
def _raise_db_down(kind: str):
    req = httpx.Request("GET", "https://db.test")
    if kind == "disconnect":
        raise httpx.RemoteProtocolError("Server disconnected", request=req)
    raise httpx.ConnectError("reset", request=req) if kind == "connect" else httpx.ReadTimeout("slow", request=req)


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


def test_unknown_route_uses_error_envelope():
    res = client.get("/nope")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "NOT_FOUND"


def test_wrong_method_uses_error_envelope():
    res = client.get("/sessions")
    assert res.status_code == 405
    assert res.json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_cors_origins_tolerate_spaces_after_commas(monkeypatch):
    import importlib

    import app.main as main

    monkeypatch.setenv("CORS_ORIGINS", "http://a.example, http://b.example")
    try:
        reloaded = importlib.reload(main)
        res = TestClient(reloaded.app).options(
            "/health",
            headers={"Origin": "http://b.example", "Access-Control-Request-Method": "GET"},
        )
        assert res.headers.get("access-control-allow-origin") == "http://b.example"
    finally:
        monkeypatch.delenv("CORS_ORIGINS")
        importlib.reload(main)


@pytest.mark.parametrize("kind", ["connect", "timeout", "disconnect"])
def test_db_connection_error_is_503_with_cors(kind):
    res = client.get(f"/_test_db_down/{kind}", headers={"Origin": "http://localhost:5173"})
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "DB_UNAVAILABLE"
    assert res.headers["access-control-allow-origin"] == "http://localhost:5173"
