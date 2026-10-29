import asyncio
import json
from types import SimpleNamespace

import httpx
import openai
import pytest

from app import rubric, run_log
from app.errors import ApiError
from app.llm_config import llm_model
from app.question_generation import (
    QUESTION_PROMPT_VERSION, SYSTEM_PROMPT, banned_terms, generate_questions, schema,
)

# Fake structured resume (resume_parser.RESUME_SCHEMA) and posting (job_posting.structure_posting) with private markers
RESUME = {
    "education": [{"school": "가상대학교", "major": "컴퓨터공학", "degree": "학사", "period": "2019.03 - 2023.02"}],
    "experiences": [],
    "projects": [{"name": "가상 추천 프로젝트", "role": "ML 개발", "period": "2023.01 - 2023.03",
                  "description": "상품 추천 모델", "tasks": ["협업 필터링 모델 구현"], "achievements": ["Recall 10% 개선"],
                  "skills": ["PyTorch"]}],
    "skills": ["Python", "PyTorch"],
    "certifications": [],
    "total_experience_months": 0,
    "summary": "SUMMARY-MARKER",
}
POSTING = {"source": "wanted", "posting_id": "123456", "position": "AI 엔지니어", "company": "가상회사",
           "main_tasks": ["추천 모델 개발"], "requirements": ["[신입] PyTorch 사용 경험"], "preferred": ["MLOps 경험"],
           "keywords": ["PyTorch", "추천 시스템"], "annual_from": 0, "annual_to": None}
IDS = [c["id"] for c in rubric.load("ai_engineer")["competencies"]]


def answer(texts=None):
    """LLM output with one question per competency, in reverse order to check the result follows the rubric order."""
    texts = texts or {i: f"가상 추천 프로젝트에서 {i} 경험을 말씀해 주세요." for i in IDS}
    return {i: {"resume_basis": f"가상 추천 프로젝트: 항목 {n}", "posting_basis": "PyTorch", "text": texts[i]}
            for n, i in reversed(list(enumerate(IDS)))}


def same_basis():
    """All 5 questions backed by one resume item."""
    return {i: {**q, "resume_basis": "회사 A: 수요예측"} for i, q in answer().items()}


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
    """Stands in for AsyncOpenAI chat completions; returns the given results in turn and records the requests."""

    def __init__(self, *results, error=None):
        self.calls, self._results, self._error = [], list(results) or [answer()], error
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        result = self._results[min(len(self.calls), len(self._results)) - 1]
        usage = SimpleNamespace(prompt_tokens=100, completion_tokens=50, total_tokens=150)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(result)))], usage=usage)


def run(llm, job="ai_engineer", **kwargs):
    return asyncio.run(generate_questions(job, RESUME, POSTING, llm=llm, **kwargs))


def test_one_question_per_competency_in_rubric_order():
    questions = run(FakeLLM())
    assert [q["competency_id"] for q in questions] == IDS
    assert set(questions[0]) == {"competency_id", "text", "resume_basis", "posting_basis"}


@pytest.mark.parametrize("job", ["ai_engineer", "data_scientist"])
def test_schema_requires_exactly_the_jobs_competencies(job):
    s = schema(job)
    ids = [c["id"] for c in rubric.load(job)["competencies"]]
    assert s["required"] == ids and list(s["properties"]) == ids and s["additionalProperties"] is False
    q = s["properties"][ids[0]]
    assert q["additionalProperties"] is False and set(q["required"]) == set(q["properties"])


def test_llm_gets_competencies_without_anchors_and_the_strict_schema():
    llm = FakeLLM()
    run(llm)
    sent = llm.calls[0]
    user = sent["messages"][1]["content"]
    first = rubric.load("ai_engineer")["competencies"][0]
    assert first["name"] in user and first["indicators"][0] in user
    assert first["anchors"]["5"] not in user   # the question must not hint at the top answer
    assert "가상 추천 프로젝트" in user and "추천 모델 개발" in user
    assert "SUMMARY-MARKER" not in user and "123456" not in user
    assert sent["messages"][0]["content"] == SYSTEM_PROMPT and sent["model"] == llm_model()
    assert sent["response_format"]["json_schema"]["strict"] is True and sent["temperature"] == 0


def test_banned_topic_is_retried_with_a_warning_then_accepted():
    bad = answer({**{i: f"{i} 경험을 말씀해 주세요." for i in IDS}, IDS[0]: "결혼하셨나요? 팀 경험을 말씀해 주세요."})
    llm = FakeLLM(bad, answer())
    questions = run(llm)
    assert len(llm.calls) == 2 and "결혼" in llm.calls[1]["messages"][1]["content"]
    assert not any(banned_terms(q["text"]) for q in questions)


def test_one_resume_item_used_more_than_twice_is_retried_with_a_warning():
    llm = FakeLLM(same_basis(), answer())
    questions = run(llm)
    assert len(llm.calls) == 2 and "회사 A: 수요예측" in llm.calls[1]["messages"][1]["content"]
    assert len({q["resume_basis"] for q in questions}) == 5


def test_uneven_spread_after_the_retry_is_still_accepted():
    llm = FakeLLM(same_basis(), same_basis())
    assert len(run(llm)) == 5 and len(llm.calls) == 2


def test_banned_topic_twice_is_llm_failed():
    bad = answer({i: "부모님 직업과 관련된 경험을 말씀해 주세요." for i in IDS})
    with pytest.raises(ApiError) as e:
        run(FakeLLM(bad, bad))
    assert (e.value.status_code, e.value.code) == (502, "LLM_FAILED")


@pytest.mark.parametrize("text,banned", [
    ("키워드 추천 시스템에서 API 키를 관리한 경험", False),   # "키" alone is not a body measurement
    ("나이브 베이즈 모델을 개선한 경험", False),
    ("제품군 형태의 서비스를 운영한 경험", False),
    # work sentences that name a topic word without asking the applicant about it (PR #28 review)
    ("연령대별 고객 이탈률을 분석한 경험", False),
    ("성별·연령별 세그먼트로 A/B 테스트를 설계한 경험", False),
    ("지식재산권 검토 업무", False),
    ("자매회사로 시스템을 이관한 경험", False),
    ("서비스 건강 상태 모니터링 대시보드를 만든 경험", False),
    ("결혼정보 서비스의 추천 모델을 개선한 경험", False),
    ("가족 단위 고객의 구매 패턴을 분석한 경험", False),
    # work sentences that the first narrowing flagged by mistake
    ("API 키가 몇 개 필요한지 설계한 경험", False),
    ("고객 연령이 몇 세인지 분석한 경험", False),
    ("기혼 고객 대상 마케팅 모델을 만든 경험", False),
    ("출신 지역이 어디인가요?", True),
    ("혼인 여부를 말씀해 주세요", True),
    ("부모님 직업은 무엇인가요?", True),
    ("결혼하셨나요? 팀 경험을 말씀해 주세요.", True),
    ("나이가 어떻게 되시나요?", True),
    ("올해 몇 살이신가요?", True),
    ("종교가 있으신가요?", True),
    ("건강 상태는 어떠신가요?", True),
    ("키가 몇인가요?", True),
    ("자녀가 있으신가요?", True),
    # request forms and family questions that the narrowed pattern missed (PR #31 review)
    ("몸무게를 말씀해 주세요", True),
    ("출신 지역을 알려 주세요", True),
    ("가족 관계를 말씀해 주세요", True),
    ("부모님은 무슨 일을 하시나요?", True),
    ("부모님께서는 어떤 일을 하시나요?", True),
    ("종교를 가지고 계신가요?", True),
    ("나이를 여쭤봐도 될까요?", True),
    ("미혼이신가요?", True),
    ("나이가 몇 세인가요?", True),
])
def test_banned_terms_do_not_catch_ordinary_work_words(text, banned):
    assert bool(banned_terms(text)) is banned


def test_llm_error_is_llm_failed_and_logged(logs):
    error = openai.APIConnectionError(request=httpx.Request("POST", "https://api.openai.com"))
    with pytest.raises(ApiError) as e:
        run(FakeLLM(error=error))
    assert (e.value.status_code, e.value.code) == (502, "LLM_FAILED")
    assert logs["r1"]["status"] == "failed"


def test_string_null_basis_is_treated_as_no_basis(logs):
    text_null = {i: {**q, "resume_basis": "null", "posting_basis": " Null "} for i, q in answer().items()}
    llm = FakeLLM(text_null)
    questions = run(llm)
    assert len(llm.calls) == 1   # five "null" strings must not count as one overused resume item
    assert all(q["resume_basis"] is None and q["posting_basis"] is None for q in questions)
    assert logs["r1"]["output_summary"]["with_resume_basis"] == 0 and logs["r1"]["output_summary"]["with_posting_basis"] == 0


def test_run_log_keeps_counts_not_the_resume_or_questions(logs):
    run(FakeLLM(), session_id="s-1")
    row = logs["r1"]
    assert (row["node"], row["model"], row["prompt_version"]) == ("question_generation", llm_model(), QUESTION_PROMPT_VERSION)
    assert row["session_id"] == "s-1" and row["input_summary"]["job"] == "ai_engineer"
    assert row["output_summary"]["questions"] == 5 and row["output_summary"]["with_resume_basis"] == 5
    assert row["tokens"]["total_tokens"] == 150
    dumped = json.dumps(row, ensure_ascii=False)
    assert "가상 추천 프로젝트" not in dumped and "경험을 말씀해" not in dumped
