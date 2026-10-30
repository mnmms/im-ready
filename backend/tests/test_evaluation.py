import asyncio
import inspect
import json
from types import SimpleNamespace

import httpx
import openai
import pytest

from app import rubric, run_log
from app.errors import ApiError
from app.evaluation import SCHEMA, SYSTEM_PROMPT, WEAKNESS_MODEL, evaluate_answer
from app.llm_config import PROMPT_VERSION, llm_model
from test_question_generation import FakeLLM as ChatLLM

class FakeLLM(ChatLLM):
    """Adds the Decisions API: `tags` maps weakness ids to probabilities, the rest of the competency's list gets 0."""

    def __init__(self, *results, error=None, tags=None, tag_error=None):
        super().__init__(*results, error=error)
        self.tag_calls, self.tags, self.tag_error = [], tags or {}, tag_error
        self.decisions = SimpleNamespace(create=self._decide)

    async def _decide(self, **kwargs):
        self.tag_calls.append(kwargs)
        if self.tag_error:
            raise self.tag_error
        answers = [{"type": "predicate", "name": q["name"], "probability": self.tags.get(q["name"], 0.0)}
                   for q in kwargs["questions"]]
        return SimpleNamespace(model_dump=lambda: {"answers": answers, "usage": {"input_tokens": 1000}})


QUESTION = "가상 추천 프로젝트에서 모델 성능이 떨어졌을 때 원인을 어떻게 찾으셨나요?"
TRANSCRIPT = ("음, 추천 모델의 클릭률이 갑자기 떨어졌습니다. 제가 맡은 일은 원인을 찾는 거였고요. "
              "로그를 보니까 신규 상품 비율이 늘어서 임베딩이 없는 상품이 많았습니다. "
              "그래서 제가 콘텐츠 기반 임베딩을 추가했고, 클릭률이 3% 회복됐습니다.")


def element(quote):
    return {"present": quote is not None, "quote": quote}


def result(star=None, evidence=None, score=3, comment="원인 가설을 로그로 확인했으나 재발 방지가 없다"):
    star = star or {"s": "추천 모델의 클릭률이 갑자기 떨어졌습니다", "t": "제가 맡은 일은 원인을 찾는 거였고요",
                    "a": "제가 콘텐츠 기반 임베딩을 추가했고", "r": "클릭률이 3% 회복됐습니다"}
    evidence = evidence if evidence is not None else ["로그를 보니까 신규 상품 비율이 늘어서 임베딩이 없는 상품이 많았습니다"]
    return {"star": {k: element(v) for k, v in star.items()}, "evidence": evidence, "comment": comment, "score": score}


@pytest.fixture(autouse=True)
def logs(monkeypatch):
    rows = {}

    def insert(row):
        rows[f"r{len(rows) + 1}"] = dict(row)
        return f"r{len(rows)}"

    monkeypatch.setattr(run_log, "_insert", insert)
    monkeypatch.setattr(run_log, "_update", lambda rid, row: rows[rid].update(row))
    return rows


def run(llm, transcript=TRANSCRIPT, competency_id="problem_solving", **kwargs):
    return asyncio.run(evaluate_answer("ai_engineer", competency_id, QUESTION, transcript, llm=llm, **kwargs))


def test_returns_the_api_evaluation_shape_with_versions():
    out = run(FakeLLM(result()))
    assert out["star"] == {"s": True, "t": True, "a": True, "r": True}
    assert out["competency"] == {"competency_id": "problem_solving", "score": 3,
                                 "evidence": ["로그를 보니까 신규 상품 비율이 늘어서 임베딩이 없는 상품이 많았습니다"],
                                 "comment": "원인 가설을 로그로 확인했으나 재발 방지가 없다"}
    assert (out["rubric_version"], out["prompt_version"], out["llm_model"]) == (
        rubric.version("ai_engineer"), PROMPT_VERSION, llm_model())


def test_llm_gets_the_competencys_criteria_question_and_answer_with_a_strict_schema():
    llm = FakeLLM(result())
    run(llm)
    sent = llm.calls[0]
    user = sent["messages"][1]["content"]
    c = rubric.competency("ai_engineer", "problem_solving")
    assert c["anchors"]["5"] in user and c["counter_indicators"][0] in user and c["indicators"][0] in user
    assert rubric.load("ai_engineer")["scoring_rules"][1] in user
    other = rubric.competency("ai_engineer", "collaboration")
    assert other["anchors"]["5"] not in user   # only the question's competency is scored
    assert QUESTION in user and TRANSCRIPT in user
    assert sent["messages"][0]["content"] == SYSTEM_PROMPT and sent["model"] == llm_model()
    assert sent["response_format"]["json_schema"]["strict"] is True and sent["temperature"] == 0


def test_schema_puts_reading_before_the_score():
    assert list(SCHEMA["properties"]) == ["star", "evidence", "comment", "score"]
    assert SCHEMA["properties"]["score"]["enum"] == [1, 2, 3, 4, 5]


def test_scoring_call_never_sees_the_weakness_list():
    # asked in the same call the tags lowered scores (model-labs/weakness-tags)
    llm = FakeLLM(result())
    run(llm)
    sent = llm.calls[0]
    assert rubric.competency("ai_engineer", "problem_solving")["weaknesses"][0]["id"] not in sent["messages"][1]["content"]
    assert sent["response_format"]["json_schema"]["schema"] == SCHEMA


def test_weakness_tags_over_the_threshold_are_kept():
    tags = {"problem_solving.no_recurrence_prevention": 0.97, "problem_solving.no_root_cause": 0.5,
            "problem_solving.no_before_after": 0.49}
    llm = FakeLLM(result(), tags=tags)
    assert run(llm)["weakness_tags"] == ["problem_solving.no_root_cause", "problem_solving.no_recurrence_prevention"]
    sent = llm.tag_calls[0]
    assert sent["model"] == WEAKNESS_MODEL
    c = rubric.competency("ai_engineer", "problem_solving")
    assert [q["name"] for q in sent["questions"]] == [w["id"] for w in c["weaknesses"]]
    assert all(q["type"] == "predicate" for q in sent["questions"])
    assert c["weaknesses"][0]["label"] in sent["questions"][0]["instructions"]
    assert QUESTION in sent["input"] and TRANSCRIPT in sent["input"] and "3점" in sent["input"]


def test_refused_question_is_not_a_tag():
    llm = FakeLLM(result(), tags={"problem_solving.no_root_cause": None})
    assert run(llm)["weakness_tags"] == []


def test_failed_tagging_keeps_the_evaluation_and_is_logged(logs):
    error = openai.APIConnectionError(request=httpx.Request("POST", "https://x"))
    out = run(FakeLLM(result(), tag_error=error))
    assert out["weakness_tags"] == [] and out["competency"]["score"] == 3
    assert (logs["r2"]["node"], logs["r2"]["status"]) == ("weakness_tagging", "failed")


def test_tagging_timeout_keeps_the_evaluation_and_is_logged(logs):
    out = run(FakeLLM(result(), tag_error=TimeoutError()))
    assert out["weakness_tags"] == [] and out["competency"]["score"] == 3
    assert (logs["r2"]["node"], logs["r2"]["status"]) == ("weakness_tagging", "timeout")


def test_tagging_is_logged_as_its_own_node(logs):
    run(FakeLLM(result(), tags={"problem_solving.no_root_cause": 0.9}), user_id="u-1", session_id="s-1")
    row = logs["r2"]
    assert (row["node"], row["status"], row["model"], row["prompt_version"]) == (
        "weakness_tagging", "success", WEAKNESS_MODEL, PROMPT_VERSION)
    assert (row["user_id"], row["session_id"]) == ("u-1", "s-1")
    assert row["output_summary"] == {"weakness_tags": ["problem_solving.no_root_cause"]}
    assert row["tokens"] == {"input_tokens": 1000} and TRANSCRIPT not in json.dumps(row, ensure_ascii=False)


def test_quotes_not_in_the_answer_are_dropped():
    made_up = result(star={"s": "추천 모델의 클릭률이 갑자기 떨어졌습니다", "t": None,
                           "a": "제가 A/B 테스트를 설계했습니다", "r": "클릭률이 3% 회복됐습니다"},
                     evidence=["매출이 10% 늘었습니다", "클릭률이 3% 회복됐습니다"])
    out = run(FakeLLM(made_up))
    assert out["star"] == {"s": True, "t": False, "a": False, "r": True}
    assert out["competency"]["evidence"] == ["클릭률이 3% 회복됐습니다"]


@pytest.mark.parametrize("missing", ["a", "r"])
def test_three_points_and_up_need_the_applicants_action_and_result(missing, logs):
    star = {"s": "추천 모델의 클릭률이 갑자기 떨어졌습니다", "t": None,
            "a": "제가 콘텐츠 기반 임베딩을 추가했고", "r": "클릭률이 3% 회복됐습니다", missing: None}
    out = run(FakeLLM(result(star=star, score=4)))
    assert out["competency"]["score"] == 2 and logs["r1"]["output_summary"]["capped"] is True
    assert out["competency"]["comment"].endswith("2점으로 조정했습니다.")   # the comment must not contradict the score


@pytest.mark.parametrize("quote,own", [
    ("저희 팀이 기획팀과 회의를 여러 번 해서 실시간 추천 대신 한 시간 단위 갱신으로 합의했습니다", False),
    ("팀장님이 비용 자료를 준비하셔서 설득이 잘 됐고", False),
    ("저희 팀이 정한 방향에 맞춰 제가 비용 자료를 만들었습니다", True),
    ("로그를 뽑아서 화면별 클릭 비율을 보여 드렸습니다", True),   # omitted subject is the applicant
])
def test_an_action_done_by_someone_else_is_not_the_applicants(quote, own):
    transcript = f"{quote}. 결과적으로 클릭률이 올랐습니다."
    star = {"s": None, "t": None, "a": quote, "r": "결과적으로 클릭률이 올랐습니다"}
    out = run(FakeLLM(result(star=star, evidence=[], score=3)), transcript=transcript)
    assert out["star"]["a"] is own and out["competency"]["score"] == (3 if own else 2)


def test_low_scores_are_not_raised_by_the_cap():
    star = {"s": "추천 모델의 클릭률이 갑자기 떨어졌습니다", "t": None, "a": None, "r": None}
    assert run(FakeLLM(result(star=star, score=1)))["competency"]["score"] == 1


def test_quotes_match_despite_spacing_and_punctuation():
    loose = result(evidence=["로그를 보니까  신규 상품 비율이 늘어서, 임베딩이 없는 상품이 많았습니다."])
    assert len(run(FakeLLM(loose))["competency"]["evidence"]) == 1


def test_quotes_joined_with_an_ellipsis_match_when_every_part_is_in_the_answer():
    joined = "제가 맡은 일은 원인을 찾는 거였고요 ... 제가 콘텐츠 기반 임베딩을 추가했고"
    made_up = "제가 맡은 일은 원인을 찾는 거였고요 ... 제가 A/B 테스트를 했고"
    out = run(FakeLLM(result(evidence=[joined, made_up])))
    assert out["competency"]["evidence"] == [joined]


def test_clauses_stitched_from_different_sentences_without_an_ellipsis_still_count():
    # gpt-4o-mini quoted an action this way; failing it dropped the action and capped a 5-point answer at 2
    stitched = "제가 맡은 일은 원인을 찾는 거였고요. 그래서 제가 콘텐츠 기반 임베딩을 추가했고, 클릭률이 3% 회복됐습니다."
    made_up = "제가 맡은 일은 원인을 찾는 거였고요. 그래서 제가 서버를 교체했고, 클릭률이 3% 회복됐습니다."
    assert run(FakeLLM(result(star={"s": "추천 모델의 클릭률이 갑자기 떨어졌습니다", "t": None,
                                    "a": stitched, "r": "클릭률이 3% 회복됐습니다"})))["star"]["a"] is True
    out = run(FakeLLM(result(star={"s": None, "t": None, "a": made_up, "r": "클릭률이 3% 회복됐습니다"}, score=4)))
    assert out["star"]["a"] is False and out["competency"]["score"] == 2


def test_evidence_is_deduplicated_and_capped():
    quotes = ["추천 모델의 클릭률이 갑자기 떨어졌습니다", "추천 모델의 클릭률이 갑자기 떨어졌습니다",
              "제가 맡은 일은 원인을 찾는 거였고요", "제가 콘텐츠 기반 임베딩을 추가했고", "클릭률이 3% 회복됐습니다"]
    evidence = run(FakeLLM(result(evidence=quotes)))["competency"]["evidence"]
    assert evidence == quotes[1:4]


@pytest.mark.parametrize("transcript", ["", "   "])
def test_blank_transcript_is_empty_speech_without_a_call(transcript):
    llm = FakeLLM(result())
    with pytest.raises(ApiError) as e:
        run(llm, transcript=transcript)
    assert (e.value.status_code, e.value.code) == (422, "EMPTY_SPEECH") and llm.calls == []


def test_unknown_competency_is_rejected_before_the_call():
    llm = FakeLLM(result())
    with pytest.raises(KeyError):
        run(llm, competency_id="nope")
    assert llm.calls == []


def test_llm_error_is_llm_failed_and_logged(logs):
    error = openai.APIConnectionError(request=httpx.Request("POST", "https://api.openai.com"))
    with pytest.raises(ApiError) as e:
        run(FakeLLM(error=error))
    assert (e.value.status_code, e.value.code) == (502, "LLM_FAILED")
    assert logs["r1"]["status"] == "failed"


def test_run_log_keeps_counts_not_the_answer(logs):
    made_up = result(evidence=["매출이 10% 늘었습니다", "클릭률이 3% 회복됐습니다"])
    run(FakeLLM(made_up), session_id="s-1")
    row = logs["r1"]
    assert (row["node"], row["model"], row["prompt_version"]) == ("answer_evaluation", llm_model(), PROMPT_VERSION)
    assert row["input_summary"]["competency_id"] == "problem_solving"
    assert row["output_summary"] == {"score": 3, "capped": False, "star": "star", "evidence": 1, "dropped_quotes": 1}
    dumped = json.dumps(row, ensure_ascii=False)
    assert "클릭률" not in dumped and "원인 가설" not in dumped


def test_persona_is_not_an_input():
    assert "persona" not in inspect.signature(evaluate_answer).parameters   # F6: switching persona keeps the score
