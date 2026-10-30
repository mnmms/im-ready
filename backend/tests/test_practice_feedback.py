import asyncio

import httpx
import openai
import pytest

from app import run_log
from app.errors import ApiError
from app.practice_feedback import (FEEDBACK_PROMPT_VERSION, change_text, generate_feedback, neutral_feedback,
                                   previous_summary, reword_feedback)
from test_question_generation import FakeLLM

QUESTION = "가상 추천 프로젝트에서 모델 성능이 떨어졌을 때 원인을 어떻게 찾으셨나요?"
TRANSCRIPT = ("추천 모델의 클릭률이 갑자기 떨어졌습니다. 로그를 보니까 신규 상품 비율이 늘어서 임베딩이 없는 상품이 많았습니다. "
              "그래서 제가 콘텐츠 기반 임베딩을 추가했습니다.")
EVALUATION = {"star": {"s": True, "t": False, "a": True, "r": False},
              "competency": {"competency_id": "problem_solving", "score": 2,
                             "evidence": ["로그를 보니까 신규 상품 비율이 늘어서 임베딩이 없는 상품이 많았습니다"],
                             "comment": "원인을 로그로 확인했으나 결과가 없어 2점"}}
METRICS = {"speech_rate_wpm": 110, "filler_words": {"count": 6, "items": {"음": 4, "어": 2}},
           "tone": {"flag": None}, "tremor": {"flag": "high"}}
PREVIOUS = {"attempt_no": 1, "metrics": {"speech_rate_wpm": 95, "filler_words": {"count": 9, "items": {}}},
            "evaluation": {"star": {"s": True, "t": False, "a": False, "r": False},
                           "competency": {"competency_id": "problem_solving", "score": 1, "evidence": [], "comment": ""}},
            "feedback": {"guide": "본인이 한 행동을 \"제가\"로 시작해 말해 보세요."}}


def neutral(strengths=None, improvements=None, reflection="이전 가이드대로 \"제가\"로 시작했습니다.",
            guide="임베딩 추가 뒤 클릭률이 어떻게 바뀌었는지 덧붙여 보세요."):
    strengths = strengths if strengths is not None else [
        {"quote": "로그를 보니까 신규 상품 비율이 늘어서 임베딩이 없는 상품이 많았습니다", "point": "원인을 로그로 확인했다"}]
    items = [i if isinstance(i, dict) else {"in_answer": None, "text": i} for i in improvements or ["결과 수치가 없다"]]
    return {"strengths": strengths, "improvements": items, "guide": guide, "guide_reflection": reflection}


@pytest.fixture(autouse=True)
def logs(monkeypatch):
    rows = {}

    def insert(row):
        rows[f"r{len(rows) + 1}"] = dict(row)
        return f"r{len(rows)}"

    monkeypatch.setattr(run_log, "_insert", insert)
    monkeypatch.setattr(run_log, "_update", lambda rid, row: rows[rid].update(row))
    return rows


def run_neutral(llm, previous=None, metrics=METRICS):
    return asyncio.run(neutral_feedback("ai_engineer", "problem_solving", QUESTION, TRANSCRIPT, EVALUATION, metrics,
                                        previous, llm=llm))


def test_strength_quote_not_in_the_answer_is_dropped_and_counts_are_capped(logs):
    made_up = {"quote": "클릭률이 10% 올랐습니다", "point": "수치가 있다"}
    out = run_neutral(FakeLLM(neutral(strengths=[made_up, *neutral()["strengths"]], improvements=["a", "b", "c"])))
    assert [s["quote"] for s in out["strengths"]] == [EVALUATION["competency"]["evidence"][0]]
    assert out["improvements"] == ["a", "b"]
    row = logs["r1"]
    assert row["node"] == "answer_feedback" and row["prompt_version"] == FEEDBACK_PROMPT_VERSION
    assert row["output_summary"]["dropped_quotes"] == 1
    assert TRANSCRIPT not in str(row["input_summary"])   # never the answer text in run_logs


def test_first_attempt_has_no_comparison_even_if_the_model_writes_one():
    llm = FakeLLM(neutral())
    out = run_neutral(llm)
    assert out["comparison"] is None and out["guide_reflection"] is None
    assert "[이전 시도]" not in llm.calls[0]["messages"][1]["content"]


def test_prompt_gets_previous_attempt_and_only_the_voice_metrics_that_stand_out():
    llm = FakeLLM(neutral())
    run_neutral(llm, previous=PREVIOUS)
    message = llm.calls[0]["messages"][1]["content"]
    assert "점수: 1 → 2" in message and "이전 가이드: 본인이 한 행동을" in message
    assert "습관어 6회" in message and "목소리 떨림이 큼" in message and "억양" not in message

    quiet = FakeLLM(neutral())
    run_neutral(quiet, metrics={"filler_words": {"count": 2, "items": {"음": 2}}})
    assert "두드러진 항목 없음" in quiet.calls[0]["messages"][1]["content"]


def test_reword_keeps_neutral_text_when_items_change_or_a_quote_is_lost():
    n = run_neutral(FakeLLM(neutral()), previous=PREVIOUS)
    lost_quote = {"strengths": ["원인을 잘 찾으셨어요"], "improvements": ["결과 수치가 없어요"], "guide": "g", "guide_reflection": "c"}
    out = asyncio.run(reword_feedback(n, "friendly", llm=FakeLLM(lost_quote)))
    assert out["strengths"] == [f"\"{n['strengths'][0]['quote']}\" {n['strengths'][0]['point']}"]
    assert out["improvements"] == ["결과 수치가 없어요"]

    extra_item = {**lost_quote, "improvements": ["결과 수치가 없어요", "새로 만든 지적"]}
    out = asyncio.run(reword_feedback(n, "strict", llm=FakeLLM(extra_item)))
    assert out["improvements"] == n["improvements"] and out["guide"] == n["guide"]


def test_generate_feedback_returns_the_api_shape_with_stored_numbers():
    reworded = {"strengths": [f"\"{EVALUATION['competency']['evidence'][0]}\" 좋아요"], "improvements": ["수치를 더해요"],
                "guide": "클릭률 변화를 덧붙여요", "guide_reflection": "이전 가이드대로 말씀하셨어요."}
    llm = FakeLLM(neutral(), reworded)
    out = asyncio.run(generate_feedback("ai_engineer", "problem_solving", QUESTION, TRANSCRIPT, EVALUATION, METRICS,
                                        PREVIOUS, "friendly", llm=llm))
    assert set(out) == {"strengths", "improvements", "guide", "previous_attempt"}
    assert out["previous_attempt"] == {"attempt": 1, "score": 1, "star": PREVIOUS["evaluation"]["star"],
                                       "speech_rate_wpm": 95, "filler_count": 9,
                                       "summary": "점수가 1점에서 2점으로 올랐습니다. 새로 들어간 요소는 본인 행동입니다. 이전 가이드대로 말씀하셨어요."}
    assert len(llm.calls) == 2 and "친절한 관리자" in llm.calls[1]["messages"][0]["content"]
    assert previous_summary(None) is None


def test_llm_error_is_a_502():
    error = openai.APIConnectionError(request=httpx.Request("POST", "https://api.openai.com"))
    with pytest.raises(ApiError) as e:
        run_neutral(FakeLLM(error=error))
    assert e.value.status_code == 502 and e.value.code == "LLM_FAILED"


def test_five_point_answer_gets_no_improvements_even_if_the_model_writes_some():
    five = {**EVALUATION, "competency": {**EVALUATION["competency"], "score": 5}}
    out = asyncio.run(neutral_feedback("ai_engineer", "problem_solving", QUESTION, TRANSCRIPT, five, None, None,
                                       llm=FakeLLM(neutral(improvements=["이미 답변에 있는 것을 더 말하라"]))))
    assert out["improvements"] == []


def test_score_and_star_change_come_from_the_stored_values_not_the_model():
    def ev(score, star):
        return {"star": dict(zip("star", star)), "competency": {"score": score}}

    def prev(score, star):
        return {"evaluation": ev(score, star)}

    assert change_text(prev(3, [1, 0, 1, 1]), ev(3, [1, 0, 1, 1])) == "점수는 3점 그대로입니다. STAR 요소는 이전과 같습니다."
    assert change_text(prev(4, [1, 1, 1, 1]), ev(3, [1, 1, 0, 1])) == "점수가 4점에서 3점으로 내려갔습니다. 빠진 요소는 본인 행동입니다."
    assert change_text(prev(1, [1, 0, 0, 0]), ev(3, [1, 1, 1, 0])) == "점수가 1점에서 3점으로 올랐습니다. 새로 들어간 요소는 과제, 본인 행동입니다."
    # the e2e run: the model wrote "과제가 추가됨" although the task was missing in both attempts
    out = run_neutral(FakeLLM(neutral(reflection="가설 검증 데이터는 아직 빠져 있습니다.")),
                      previous={**PREVIOUS, "evaluation": {**PREVIOUS["evaluation"], "star": EVALUATION["star"]}})
    assert out["comparison"] == "점수가 1점에서 2점으로 올랐습니다. STAR 요소는 이전과 같습니다. 가설 검증 데이터는 아직 빠져 있습니다."


def test_point_the_answer_already_has_is_dropped_without_a_retry_when_others_remain(logs):
    present = {"in_answer": "그래서 제가 콘텐츠 기반 임베딩을 추가했습니다", "text": "본인 행동이 부족합니다"}
    llm = FakeLLM(neutral(improvements=[present, "결과 수치가 없다"]))
    assert run_neutral(llm)["improvements"] == ["결과 수치가 없다"]
    assert len(llm.calls) == 1
    assert logs["r1"]["output_summary"]["tries"] == 1 and logs["r1"]["output_summary"]["already_in_answer"] == 1


def test_no_point_left_is_retried_and_told_why(logs):
    present = {"in_answer": "그래서 제가 콘텐츠 기반 임베딩을 추가했습니다", "text": "본인 행동이 부족합니다"}
    llm = FakeLLM(neutral(improvements=[present]), neutral(improvements=["결과 수치가 없다"]))
    assert run_neutral(llm)["improvements"] == ["결과 수치가 없다"]
    assert len(llm.calls) == 2 and "본인 행동이 부족합니다" in llm.calls[1]["messages"][1]["content"]
    assert logs["r1"]["output_summary"]["tries"] == 2


def test_point_still_present_after_the_retry_is_dropped_without_more_calls():
    present = {"in_answer": "그래서 제가 콘텐츠 기반 임베딩을 추가했습니다", "text": "본인 행동이 부족합니다"}
    llm = FakeLLM(neutral(improvements=[present]))
    assert run_neutral(llm)["improvements"] == []
    assert len(llm.calls) == 2


def test_in_answer_quote_the_answer_does_not_have_keeps_the_point():
    made_up = {"in_answer": "클릭률이 3% 올랐습니다", "text": "결과 수치가 없다"}
    llm = FakeLLM(neutral(improvements=[made_up]))
    assert run_neutral(llm)["improvements"] == ["결과 수치가 없다"]
    assert len(llm.calls) == 1


def test_guide_repeating_the_previous_one_is_retried_once():
    same = PREVIOUS["feedback"]["guide"] + "."
    llm = FakeLLM(neutral(guide=same), neutral())
    assert run_neutral(llm, previous=PREVIOUS)["guide"] == neutral()["guide"]
    assert len(llm.calls) == 2 and "이전 가이드와 거의 같았다" in llm.calls[1]["messages"][1]["content"]
