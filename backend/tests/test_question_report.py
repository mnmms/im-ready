import asyncio

import httpx
import openai
import pytest

from app import run_log
from app.errors import ApiError
from app.llm_config import PROMPT_VERSION
from app.question_report import build_report, trend, weaknesses
from test_question_generation import FakeLLM

QUESTION = "가상 추천 프로젝트에서 모델 성능이 떨어졌을 때 원인을 어떻게 찾으셨나요?"


def attempt(no, star, score, transcript, metrics=None, feedback=None):
    return {"attempt_no": no, "attempted_at": f"2026-10-30T0{no}:00:00+00:00", "score": score, "transcript_text": transcript,
            "evaluation": {"star": star, "competency": {"competency_id": "problem_solving", "score": score, "evidence": [],
                                                       "comment": "가상 코멘트"}},
            "metrics": metrics, "feedback": feedback}


ATTEMPTS = [
    attempt(2, {"s": True, "t": True, "a": True, "r": False}, 3, "로그를 보니 신규 상품이 많았습니다. 제가 임베딩을 추가했습니다.",
            {"speech_rate_wpm": 110, "filler_words": {"count": 2}, "pauses": {"total_sec": 1.5}},
            {"improvements": ["결과 수치가 없습니다"], "guide": "g"}),
    attempt(1, {"s": True, "t": False, "a": False, "r": False}, 1, "클릭률이 떨어졌습니다. 팀이 고쳤습니다.",
            {"speech_rate_wpm": 95, "filler_words": {"count": 9}}),
]


@pytest.fixture(autouse=True)
def logs(monkeypatch):
    rows = {}

    def insert(row):
        rows[f"r{len(rows) + 1}"] = dict(row)
        return f"r{len(rows)}"

    monkeypatch.setattr(run_log, "_insert", insert)
    monkeypatch.setattr(run_log, "_update", lambda rid, row: rows[rid].update(row))
    return rows


def run(llm, attempts=ATTEMPTS):
    return asyncio.run(build_report("ai_engineer", "problem_solving", QUESTION, attempts, llm=llm))


KEPT = {"point": "결과", "keep": "제가 임베딩을 추가했습니다.", "add": "그 뒤 클릭률이 [수치]만큼 바뀌었다고 덧붙입니다."}


def result(practice=None):
    return {"summary": "본인 행동이 들어가 1점에서 3점으로 올랐습니다.",
            "practice": practice if practice is not None else [KEPT]}


def test_trend_is_oldest_first_with_content_and_voice_apart_and_weaknesses_from_star():
    rows = trend(ATTEMPTS)
    assert [(r["attempt"], r["score"], r["speech_rate_wpm"], r["filler_count"]) for r in rows] == [(1, 1, 95, 9), (2, 3, 110, 2)]
    assert rows[0]["pause_total_sec"] is None and rows[1]["pause_total_sec"] == 1.5
    assert weaknesses(rows) == {"resolved": ["과제", "본인 행동"], "remaining": ["결과"]}


def test_report_shape_and_prompt_has_every_attempt_in_order(logs):
    llm = FakeLLM(result())
    out = run(llm)
    assert set(out) == {"attempts_count", "trend", "weaknesses", "summary", "practice", "last_feedback"}
    assert out["attempts_count"] == 2 and out["last_feedback"]["guide"] == "g"
    message = llm.calls[0]["messages"][1]["content"]
    assert message.index("[1회차]") < message.index("[2회차]") and "[남은 약점] 결과" in message
    assert "결과 수치가 없습니다" in message   # the last feedback's improvements
    row = logs["r1"]
    assert (row["node"], row["prompt_version"]) == ("question_report", PROMPT_VERSION)
    assert "임베딩" not in str(row["input_summary"])   # never the answer text in run_logs


def test_practice_must_keep_a_real_sentence_and_leave_a_blank(logs):
    not_said = {**KEPT, "keep": "제가 팀을 이끌었습니다."}
    earlier_attempt = {**KEPT, "keep": "팀이 고쳤습니다."}
    no_blank = {**KEPT, "add": "데이터 분석과 코드 수정을 주도했다고 덧붙입니다."}
    new_number = {**KEPT, "add": "클릭률이 12% 올랐고 [이유]를 덧붙입니다."}
    in_blank_is_fine = {**KEPT, "add": "[예: 3%처럼 바뀐 수치]를 덧붙입니다."}
    out = run(FakeLLM(result([not_said, earlier_attempt, no_blank, new_number, KEPT, in_blank_is_fine])))
    assert out["practice"] == [KEPT, in_blank_is_fine]
    assert logs["r1"]["output_summary"]["dropped_practice"] == 4


def test_llm_error_is_a_502():
    error = openai.APIConnectionError(request=httpx.Request("POST", "https://api.openai.com"))
    with pytest.raises(ApiError) as e:
        run(FakeLLM(error=error))
    assert e.value.status_code == 502 and e.value.code == "LLM_FAILED"
