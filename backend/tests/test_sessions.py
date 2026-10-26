import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

PDF_BYTES = b"%PDF-1.4\n%fake\n"
AUTH = {"Authorization": "Bearer test-token"}
base_form_without_posting = {"job": "ai_engineer", "persona": "friendly", "mode": "practice"}
base_form = base_form_without_posting | {"job_posting_text": "가상 공고: AI 엔지니어"}


def post_session(form=base_form, headers=AUTH, file=("resume.pdf", PDF_BYTES, "application/pdf")):
    return client.post("/sessions", data=form, files={"resume": file}, headers=headers)


def test_create_session_returns_five_questions():
    res = post_session()
    assert res.status_code == 201
    body = res.json()
    assert body["session_id"].startswith("s_")
    assert (body["job"], body["persona"], body["mode"]) == ("ai_engineer", "friendly", "practice")
    assert len(body["questions"]) == 5
    assert set(body["questions"][0]) == {"id", "competency_id", "text"}


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer "}, {"Authorization": "Basic abc"}])
def test_create_session_rejects_missing_or_bad_token(headers):
    res = post_session(headers=headers)
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHORIZED"


def test_missing_token_wins_over_invalid_form():
    res = post_session(form={"job": "server_dev"}, headers={})
    assert res.status_code == 401


@pytest.mark.parametrize("posting", [{}, {"job_posting_text": "   "}])
def test_create_session_requires_job_posting(posting):
    res = post_session(form=base_form_without_posting | posting)
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "JOB_POSTING_REQUIRED"


def test_create_session_accepts_job_posting_id_only():
    res = post_session(form=base_form_without_posting | {"job_posting_id": "123456"})
    assert res.status_code == 201


def test_create_session_rejects_non_pdf_named_pdf():
    res = post_session(file=("resume.pdf", b"hello", "application/pdf"))
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "INVALID_FILE"


@pytest.mark.parametrize("override", [{"job": "server_dev"}, {"persona": "nice"}, {"mode": "test"}])
def test_create_session_rejects_unknown_enum(override):
    res = post_session(form=base_form | override)
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "INVALID_REQUEST"
