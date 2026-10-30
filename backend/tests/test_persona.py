import asyncio
import json

import pytest

from app import persona, run_log
from app.question_generation import REWORD_PROMPT, SYSTEM_PROMPT, generate_questions
from test_question_generation import IDS, POSTING, RESUME, FakeLLM, answer


@pytest.fixture(autouse=True)
def logs(monkeypatch):
    rows = {}

    def insert(row):
        rows[f"r{len(rows) + 1}"] = dict(row)
        return f"r{len(rows)}"

    monkeypatch.setattr(run_log, "_insert", insert)
    monkeypatch.setattr(run_log, "_update", lambda rid, row: rows[rid].update(row))
    return rows


@pytest.mark.parametrize("name", ["friendly", "strict"])
@pytest.mark.parametrize("part", ["question", "feedback"])
def test_each_persona_has_both_parts_and_the_common_rules(name, part):
    block = persona.style(name, part)
    assert persona.PERSONAS[name]["name"] in block and persona.PERSONAS[name]["examples"][part] in block
    assert all(rule in block for rule in persona.COMMON)


def test_the_two_personas_word_things_differently():
    for part in ("question", "feedback"):
        assert persona.style("friendly", part) != persona.style("strict", part)
    assert persona.style("friendly", "question") != persona.style("friendly", "feedback")


def test_unknown_persona_is_rejected():
    with pytest.raises(ValueError):
        persona.style("nice", "question")


def reworded(prefix="말투"):
    return {i: f"{prefix} {i} 질문" for i in IDS}


def run(name, *results):
    llm = FakeLLM(*results)
    return asyncio.run(generate_questions("ai_engineer", RESUME, POSTING, persona=name, llm=llm)), llm


def test_persona_rewords_only_the_text_after_a_neutral_first_call():
    neutral = answer()
    questions, llm = run("strict", neutral, reworded())
    first, second = llm.calls
    assert first["messages"][0]["content"] == SYSTEM_PROMPT   # what to ask is decided without the persona
    assert second["messages"][0]["content"] == f"{REWORD_PROMPT}\n\n{persona.style('strict', 'question')}"
    assert json.loads(second["messages"][1]["content"]) == {cid: q["text"] for cid, q in neutral.items()}
    for q in questions:
        assert q["text"] == f"말투 {q['competency_id']} 질문"
        assert (q["resume_basis"], q["posting_basis"]) == (neutral[q["competency_id"]]["resume_basis"], "PyTorch")


def test_both_personas_ask_the_same_thing():
    friendly, _ = run("friendly", answer(), reworded("친절"))
    strict, _ = run("strict", answer(), reworded("엄격"))
    strip = lambda qs: [(q["competency_id"], q["resume_basis"], q["posting_basis"]) for q in qs]   # noqa: E731
    assert strip(friendly) == strip(strict)
    assert [q["text"] for q in friendly] != [q["text"] for q in strict]


def test_a_banned_term_added_by_the_rewording_falls_back_to_the_neutral_text():
    bad = {**reworded(), IDS[0]: "결혼하셨나요? 경험을 말씀해 주십시오."}
    questions, _ = run("strict", answer(), bad)
    assert questions[0]["text"] == answer()[IDS[0]]["text"] and questions[1]["text"] == f"말투 {IDS[1]} 질문"


def test_only_friendly_calls_the_user_applicant():
    assert "\"지원자님이\"" in persona.style("friendly", "question")
    assert "첫 문장을 \"지원자님,\"" in persona.style("friendly", "feedback")
    assert not any("지원자님" in persona.style("strict", part) for part in ("question", "feedback"))


def test_llm_model_setting_reaches_the_question_and_rewording_calls(monkeypatch, logs):
    monkeypatch.setenv("LLM_MODEL", "test-model")
    _, llm = run("friendly", answer(), reworded())
    assert [c["model"] for c in llm.calls] == ["test-model", "test-model"]
    assert [logs["r1"]["model"], logs["r2"]["model"]] == ["test-model", "test-model"]


def test_no_persona_is_one_neutral_call():
    questions, llm = run(None, answer())
    assert len(llm.calls) == 1 and questions[0]["text"] == answer()[IDS[0]]["text"]


def test_run_log_records_the_rewording_with_the_persona_version(logs):
    run("friendly", answer(), reworded())
    assert logs["r1"]["node"] == "question_generation"
    row = logs["r2"]
    assert (row["node"], row["prompt_version"]) == ("question_persona", persona.PERSONA_VERSION)
    assert row["input_summary"] == {"persona": "friendly", "questions": 5}
    assert row["output_summary"] == {"questions": 5, "kept_neutral": 0}
    assert "질문" not in json.dumps(row, ensure_ascii=False)


def test_setup_screen_shows_the_persona_examples():
    # the persona picker (F6-2) copies each name and question example; a prompt change must update the screen too
    from pathlib import Path
    setup = (Path(__file__).resolve().parents[2] / "frontend/web/src/screens/Setup.tsx").read_text(encoding="utf-8")
    for pid, p in persona.PERSONAS.items():
        assert f"id: '{pid}', name: '{p['name']}', sample: '{p['examples']['question']}'" in setup
