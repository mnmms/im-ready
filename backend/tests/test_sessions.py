import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

AUTH = {"Authorization": "Bearer test-token"}
RESUME_TEXT = "가상 이력서: 백엔드 개발자, 가상회사 2022.03-현재, 기술 Java Spring"
base_form_without_posting = {"job": "ai_engineer", "persona": "friendly", "mode": "practice", "resume_text": RESUME_TEXT}
base_form = base_form_without_posting | {"job_posting_text": "가상 공고: AI 엔지니어"}


def post_session(form=base_form, headers=AUTH):
    return client.post("/sessions", data=form, headers=headers)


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


@pytest.mark.parametrize("resume_text", [None, "짧음", "가" * 20001], ids=["missing", "too_short", "too_long"])
def test_create_session_requires_confirmed_resume_text_of_valid_length(resume_text):
    form = {k: v for k, v in base_form.items() if k != "resume_text"}
    if resume_text is not None:
        form["resume_text"] = resume_text
    res = post_session(form=form)
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "INVALID_REQUEST"


@pytest.mark.parametrize("override", [{"job": "server_dev"}, {"persona": "nice"}, {"mode": "test"}])
def test_create_session_rejects_unknown_enum(override):
    res = post_session(form=base_form | override)
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "INVALID_REQUEST"
