from app import db


def test_db_client_fails_fast_on_connect_and_retries_once(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-key")
    session = db.get_db.__wrapped__().postgrest.session
    assert session.timeout.connect == 10
    assert session.timeout.read == 120
    assert session._transport._pool._retries == 1
