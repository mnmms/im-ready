import asyncio
import json
from types import SimpleNamespace

import httpx
import openai
import pytest

from app import run_log
from app.errors import ApiError
from app.job_posting import POSTING_PROMPT_VERSION, SCHEMA, structure_posting
from app.llm_config import llm_model

# Fake posting in the shape of a real Wanted v1 detail response (detail.name, not the spec's detail.position)
WANTED_JOB = {
    "id": 123456,
    "annual_from": 0,
    "annual_to": 100,
    "company": {"name": "가상회사"},
    "detail": {
        "name": "AI Engineer (신입)",
        "main_tasks": "• 추천 모델 개발\n• 모델 서빙",
        "requirements": "• PyTorch 사용 경험",
        "preferred_points": "• MLOps 경험",
        "benefits": "• 점심 제공",
    },
    "address": {"full_location": "가상시 가상구"},
}
LLM_RESULT = {
    "position": "AI 엔지니어", "company": None,
    "main_tasks": ["추천 모델 개발", "모델 서빙"], "requirements": ["PyTorch 사용 경험"], "preferred": ["MLOps 경험"],
    "keywords": ["PyTorch", "추천 시스템", "MLOps"], "annual_from": 3, "annual_to": None,
}


@pytest.fixture(autouse=True)
def logs(monkeypatch):
    rows = {}

    def insert(row):
        rows[f"r{len(rows) + 1}"] = dict(row)
        return f"r{len(rows)}"

    monkeypatch.setattr(run_log, "_insert", insert)
    monkeypatch.setattr(run_log, "_update", lambda rid, row: rows[rid].update(row))
    return rows


class FakeLLM:
    """Stands in for AsyncOpenAI chat completions and records the request."""

    def __init__(self, result=LLM_RESULT, error=None):
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))
        self._result, self._error = result, error

    async def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        usage = SimpleNamespace(prompt_tokens=100, completion_tokens=50, total_tokens=150)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(self._result)))], usage=usage)


def wanted(status=200, body=WANTED_JOB, seen=None):
    def handler(request):
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, json=body)
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def run(**kwargs):
    return asyncio.run(structure_posting(**kwargs))


def test_wanted_and_pasted_text_give_the_same_keys():
    by_id = run(posting_id="123456", llm=FakeLLM(), http=wanted())
    by_text = run(text="AI 엔지니어 채용. PyTorch 경험 필수", llm=FakeLLM())
    assert by_id.keys() == by_text.keys() == {"source", "posting_id", *SCHEMA["properties"]}
    assert (by_id["source"], by_id["posting_id"]) == ("wanted", "123456")
    assert (by_text["source"], by_text["posting_id"]) == ("text", None)


def test_wanted_fields_override_the_llm_and_100_years_means_no_upper_bound():
    result = run(posting_id="123456", llm=FakeLLM(), http=wanted())
    assert result["position"] == "AI Engineer (신입)"
    assert result["company"] == "가상회사"
    assert (result["annual_from"], result["annual_to"]) == (0, None)
    assert result["keywords"] == LLM_RESULT["keywords"]


def test_posting_url_is_accepted_and_keys_go_in_headers(monkeypatch):
    monkeypatch.setenv("WANTED_CLIENT_ID", "test-id")
    monkeypatch.setenv("WANTED_CLIENT_SECRET", "test-secret")
    seen = []
    result = run(posting_id="https://www.wanted.co.kr/wd/123456?utm_source=x#top", llm=FakeLLM(), http=wanted(seen=seen))
    assert result["posting_id"] == "123456"
    assert str(seen[0].url) == "https://openapi.wanted.jobs/v1/jobs/123456"
    assert seen[0].headers["wanted-client-id"] == "test-id"
    assert seen[0].headers["wanted-client-secret"] == "test-secret"


def test_llm_gets_only_the_posting_parts_the_questions_use():
    llm = FakeLLM()
    run(posting_id="123456", llm=llm, http=wanted())
    sent = llm.calls[0]["messages"][1]["content"]
    assert "추천 모델 개발" in sent and "PyTorch 사용 경험" in sent and "MLOps 경험" in sent
    assert "점심 제공" not in sent and "가상구" not in sent
    assert llm.calls[0]["model"] == llm_model()
    assert llm.calls[0]["response_format"]["json_schema"]["strict"] is True


def test_llm_model_setting_reaches_the_posting_call(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "test-model")
    llm = FakeLLM()
    run(posting_id="123456", llm=llm, http=wanted())
    assert llm.calls[0]["model"] == "test-model"


@pytest.mark.parametrize("http", [
    wanted(400, {"error_code": "JobNotExists", "message": "존재하지 않는 포지션입니다."}),
    wanted(200, {"unexpected": True}),
])
def test_wanted_failure_without_text_is_job_posting_failed(http):
    with pytest.raises(ApiError) as e:
        run(posting_id="999", llm=FakeLLM(), http=http)
    assert (e.value.status_code, e.value.code) == (502, "JOB_POSTING_FAILED")


def test_non_wanted_url_is_job_posting_failed_without_a_request():
    seen = []
    with pytest.raises(ApiError) as e:
        run(posting_id="https://example.com/wd/123", llm=FakeLLM(), http=wanted(seen=seen))
    assert e.value.code == "JOB_POSTING_FAILED"
    assert seen == []


def test_wanted_failure_falls_back_to_pasted_text():
    llm = FakeLLM()
    result = run(posting_id="999", text="가상 공고 본문", llm=llm, http=wanted(400, {"error_code": "JobNotExists"}))
    assert (result["source"], result["posting_id"]) == ("text", None)
    assert result["annual_from"] == 3   # the LLM's reading, since there is no API value
    assert llm.calls[0]["messages"][1]["content"] == "가상 공고 본문"


@pytest.mark.parametrize("posting_id, text", [(None, None), ("  ", "  \n")])
def test_missing_posting_is_job_posting_required(posting_id, text):
    with pytest.raises(ApiError) as e:
        run(posting_id=posting_id, text=text, llm=FakeLLM())
    assert (e.value.status_code, e.value.code) == (400, "JOB_POSTING_REQUIRED")


def test_too_long_text_is_rejected_before_the_llm():
    llm = FakeLLM()
    with pytest.raises(ApiError) as e:
        run(text="가" * 20_001, llm=llm)
    assert e.value.code == "INVALID_REQUEST"
    assert llm.calls == []


def test_llm_error_is_llm_failed_and_logged(logs):
    error = openai.APIConnectionError(request=httpx.Request("POST", "https://api.openai.com"))
    with pytest.raises(ApiError) as e:
        run(text="가상 공고 본문", llm=FakeLLM(error=error))
    assert (e.value.status_code, e.value.code) == (502, "LLM_FAILED")
    assert logs["r1"]["status"] == "failed"


def test_run_log_keeps_counts_not_the_posting_text(logs):
    run(text="가상 공고 본문", llm=FakeLLM())
    row = logs["r1"]
    assert (row["node"], row["model"], row["prompt_version"]) == ("posting_structuring", llm_model(), POSTING_PROMPT_VERSION)
    assert row["output_summary"] == {"main_tasks": 2, "requirements": 1, "preferred": 1, "keywords": 3}
    assert row["tokens"]["total_tokens"] == 150
    assert "가상 공고 본문" not in json.dumps(row, ensure_ascii=False)
