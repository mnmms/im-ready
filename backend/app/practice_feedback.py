"""Answer feedback for practice mode (F4-1): the BARS evaluation of one attempt -> a short tip for the next retry.

The feedback explains the evaluation (F3-4), it never scores again: a strength quotes the answer (result first, then
action, task, situation), improvements come from the missing STAR elements and the comment, and the guide aims at the
next anchor (feed up, feed back, feed forward). v2 follows the rating criteria agreed in model-labs/practice-feedback. Like question generation (F1-4), a neutral version is written first and a second call only
changes the wording for the persona (persona.py), so switching the persona keeps the content.

A strength must quote the answer; a quote the transcript does not contain is dropped in code, the same check as the
evaluation's evidence. `previous_attempt` numbers come from the stored attempt, only its one-line summary is written
by the model.
"""
import json
import os
from difflib import SequenceMatcher
from typing import Any

from openai import AsyncOpenAI, OpenAIError

from app import persona as personas
from app import prompts, rubric
from app.errors import ApiError
from app.evaluation import _quoted, _squash
from app.llm_config import llm_model
from app.run_log import log_node, text_summary

FEEDBACK_PROMPT_VERSION = "v4"   # bump with prompts/answer_feedback.txt, feedback_reword.txt or SCHEMA; add a row to docs/VERSIONS.md 7번
MAX_STRENGTHS = 1
MAX_IMPROVEMENTS = 2
MAX_TRIES = 2
GUIDE_REPEAT_RATIO = 0.8   # F4-1 e2e: the repeated guide differed from the previous one by a few words only
# shortcut: fixed count until the voice metric thresholds are decided (ARCHITECTURE 음성 지표), then read them from there
FILLER_NOTICE = 5
STAR_NAMES = {"s": "상황", "t": "과제", "a": "본인 행동", "r": "결과"}

SYSTEM_PROMPT = prompts.load("answer_feedback")

SCHEMA = {
    "type": "object",
    "properties": {
        "strengths": {"type": "array", "items": {
            "type": "object", "properties": {"quote": {"type": "string"}, "point": {"type": "string"}},
            "required": ["quote", "point"], "additionalProperties": False}},
        # in_answer comes first: the model looks for the point in the answer before it may call it missing
        "improvements": {"type": "array", "items": {
            "type": "object", "properties": {"in_answer": {"type": ["string", "null"]}, "text": {"type": "string"}},
            "required": ["in_answer", "text"], "additionalProperties": False}},
        "guide": {"type": "string"},
        "guide_reflection": {"type": ["string", "null"]},
    },
    "required": ["strengths", "improvements", "guide", "guide_reflection"],
    "additionalProperties": False,
}

REWORD_PROMPT = prompts.load("feedback_reword")


def _voice_notes(metrics: dict[str, Any] | None) -> list[str]:
    """Only the metrics that stand out reach the prompt, so a normal delivery never turns into a tip."""
    if not metrics:
        return []
    notes = []
    fillers = (metrics.get("filler_words") or {}).get("count", 0)
    if fillers >= FILLER_NOTICE:
        notes.append(f"습관어 {fillers}회 ({', '.join(f'{w} {n}회' for w, n in metrics['filler_words']['items'].items())})")
    for key, name in (("tone", "억양 변화가 큼"), ("tremor", "목소리 떨림이 큼")):
        if (metrics.get(key) or {}).get("flag") == "high":
            notes.append(name)
    return notes


def _star_text(star: dict[str, bool]) -> str:
    return ", ".join(f"{STAR_NAMES[k]} {'있음' if v else '없음'}" for k, v in star.items())


def change_text(previous: dict[str, Any], evaluation: dict[str, Any]) -> str:
    """Score and STAR change between the stored attempts, written in code: the model got these wrong (F4-1 e2e)."""
    before, after = previous["evaluation"]["competency"]["score"], evaluation["competency"]["score"]
    score = (f"점수는 {after}점 그대로입니다." if before == after else
             f"점수가 {before}점에서 {after}점으로 {'올랐습니다' if after > before else '내려갔습니다'}.")
    was, now = previous["evaluation"]["star"], evaluation["star"]
    added = [STAR_NAMES[k] for k in STAR_NAMES if now[k] and not was[k]]
    lost = [STAR_NAMES[k] for k in STAR_NAMES if was[k] and not now[k]]
    star = " ".join([*([f"새로 들어간 요소는 {', '.join(added)}입니다."] if added else []),
                     *([f"빠진 요소는 {', '.join(lost)}입니다."] if lost else [])]) or "STAR 요소는 이전과 같습니다."
    return f"{score} {star}"


def previous_summary(previous: dict[str, Any] | None) -> dict[str, Any] | None:
    """The stored numbers of the last attempt, shown next to this one (API.md 3번 `feedback.previous_attempt`)."""
    if not previous:
        return None
    m = previous.get("metrics") or {}
    return {"attempt": previous["attempt_no"], "score": previous["evaluation"]["competency"]["score"],
            "star": previous["evaluation"]["star"], "speech_rate_wpm": m.get("speech_rate_wpm"),
            "filler_count": (m.get("filler_words") or {}).get("count")}


def _repeats(guide: str, previous: dict[str, Any] | None) -> bool:
    before = ((previous or {}).get("feedback") or {}).get("guide")
    return bool(before) and SequenceMatcher(None, _squash(guide), _squash(before)).ratio() >= GUIDE_REPEAT_RATIO


def _user_message(job: str, competency_id: str, question: str, transcript: str, evaluation: dict[str, Any],
                  metrics: dict[str, Any] | None, previous: dict[str, Any] | None) -> str:
    c = rubric.competency(job, competency_id)
    e = evaluation["competency"]
    anchors = "\n".join(f"{p}점: {text}" for p, text in sorted(c["anchors"].items()))
    evidence = "\n".join(f"- {q}" for q in e["evidence"]) or "- (없음)"
    voice = "\n".join(f"- {n}" for n in _voice_notes(metrics)) or "- (두드러진 항목 없음)"
    text = (f"[역량] {c['name']}: {c['definition']}\n\n[앵커]\n{anchors}\n\n[질문]\n{question}\n\n[답변 전사]\n{transcript}\n\n"
            f"[평가 결과]\n점수: {e['score']}\nSTAR: {_star_text(evaluation['star'])}\n근거 문장\n{evidence}\n"
            f"comment: {e['comment']}\n\n[음성 지표]\n{voice}")
    if previous:
        p = previous["evaluation"]
        guide = (previous.get("feedback") or {}).get("guide") or "(없음)"
        text += (f"\n\n[이전 시도] {previous['attempt_no']}회차\n점수: {p['competency']['score']} → {e['score']}\n"
                 f"STAR: {_star_text(p['star'])} → {_star_text(evaluation['star'])}\n이전 가이드: {guide}")
    return text


async def _chat(llm: AsyncOpenAI, model: str, system: str, user: str, name: str, schema: dict, run) -> dict[str, Any]:
    try:
        res = await llm.chat.completions.create(
            model=model, temperature=0,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            response_format={"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}},
        )
        out = json.loads(res.choices[0].message.content)
    except (OpenAIError, TypeError, ValueError, IndexError) as e:   # TypeError: content is None on a refusal
        raise ApiError(502, "LLM_FAILED", "피드백을 만들지 못했습니다. 다시 시도해 주세요.") from e
    u = getattr(res, "usage", None)
    if u:
        run.tokens = {"prompt_tokens": u.prompt_tokens, "completion_tokens": u.completion_tokens, "total_tokens": u.total_tokens}
    return out


async def neutral_feedback(
    job: str, competency_id: str, question: str, transcript: str, evaluation: dict[str, Any],
    metrics: dict[str, Any] | None = None, previous: dict[str, Any] | None = None,
    *, llm: AsyncOpenAI | None = None, user_id: str | None = None, session_id: str | None = None,
) -> dict[str, Any]:
    """{"strengths": [{quote, point}], "improvements": [str], "guide": str, "guide_reflection": str | None,
    "comparison": str | None} before persona wording. comparison is the code-made change plus guide_reflection.

    evaluation: what attempts.evaluation stores ({"star", "competency"}). previous: the last attempt row of this question
    (attempt_no, evaluation, metrics, feedback) or None for a first answer.
    """
    message = _user_message(job, competency_id, question, transcript, evaluation, metrics, previous)
    model = llm_model()
    llm = llm or AsyncOpenAI(api_key=os.getenv("LLM_API_KEY"))
    async with log_node(
        "answer_feedback", user_id=user_id, session_id=session_id, model=model, prompt_version=FEEDBACK_PROMPT_VERSION,
        input_summary={"job": job, "competency_id": competency_id, "score": evaluation["competency"]["score"],
                       "previous": previous is not None, **text_summary(transcript)},
    ) as run:
        # temperature is 0, so the retry has to be told what went wrong or it repeats the same answer
        for attempt in range(MAX_TRIES):
            out = await _chat(llm, model, SYSTEM_PROMPT, message, "feedback", SCHEMA, run)
            present = [i for i in out["improvements"] if i["in_answer"] and _quoted(i["in_answer"], transcript)]
            missing = [i["text"] for i in out["improvements"] if i not in present]
            repeated = _repeats(out["guide"], previous)
            # each retry adds about 2.5s (F4-1 e2e: 16.8s), so a point dropped from a list that still has others costs none
            emptied = bool(present) and not missing
            if not emptied and not repeated:
                break
            if emptied and attempt == 0:   # the guide was written around these points, so it has to change too
                message += ("\n\n[주의] 다음 지적은 답변에 이미 있는 내용이다. 보완점과 guide에서 뺀다: "
                            + " / ".join(i["text"] for i in present))
            if repeated and attempt == 0:
                message += "\n\n[주의] guide가 이전 가이드와 거의 같았다. 아직 안 된 것을 더 좁히거나 그다음 단계로 다시 쓴다."
        quoted = [s for s in out["strengths"] if _quoted(s["quote"], transcript)]
        dropped = len(out["strengths"]) - len(quoted)
        # a 5-point answer has nothing missing, so any improvement would be a made-up weakness (F4-1 rating v1)
        improvements = [] if evaluation["competency"]["score"] == 5 else missing[:MAX_IMPROVEMENTS]
        reflection = out["guide_reflection"] if previous else None
        out = {**out, "strengths": quoted[:MAX_STRENGTHS], "improvements": improvements, "guide_reflection": reflection,
               "comparison": " ".join(filter(None, [change_text(previous, evaluation), reflection])) if previous else None}
        # quotes the model wrote but the answer does not contain; a rising count means the prompt needs work
        run.output_summary = {"strengths": len(out["strengths"]), "improvements": len(out["improvements"]),
                              "dropped_quotes": dropped, "guide_reflection": reflection is not None,
                              "tries": attempt + 1, "already_in_answer": len(present), "guide_repeated": repeated}
    return out


async def reword_feedback(
    neutral: dict[str, Any], persona: str,
    *, llm: AsyncOpenAI | None = None, user_id: str | None = None, session_id: str | None = None,
) -> dict[str, Any]:
    """Persona wording of a neutral feedback: the same keys as plain strings. A strength whose quote the rewording lost
    keeps its neutral text, so every quote shown is still the user's own words. The code-made score and STAR change
    is not reworded, so the persona never changes a number."""
    plain = {"strengths": [f"\"{s['quote']}\" {s['point']}" for s in neutral["strengths"]],
             "improvements": neutral["improvements"], "guide": neutral["guide"], "guide_reflection": neutral["guide_reflection"]}
    lists = {"type": "array", "items": {"type": "string"}}
    schema = {"type": "object", "properties": {"strengths": lists, "improvements": lists, "guide": {"type": "string"},
                                               "guide_reflection": {"type": ["string", "null"]}},
              "required": list(plain), "additionalProperties": False}
    model = llm_model()
    llm = llm or AsyncOpenAI(api_key=os.getenv("LLM_API_KEY"))
    async with log_node(
        "feedback_persona", user_id=user_id, session_id=session_id, model=model,
        prompt_version=personas.PERSONA_VERSION, input_summary={"persona": persona},
    ) as run:
        out = await _chat(llm, model, f"{REWORD_PROMPT}\n\n{personas.style(persona, 'feedback')}",
                          json.dumps(plain, ensure_ascii=False), "reworded_feedback", schema, run)
        same_count = all(len(out[k]) == len(plain[k]) for k in ("strengths", "improvements"))
        if not same_count:   # an item was dropped or added: the content changed, so the wording is not used
            out = plain
        strengths = [r if s["quote"] in r else p
                     for s, r, p in zip(neutral["strengths"], out["strengths"], plain["strengths"])]
        out = {**out, "strengths": strengths, "guide_reflection": out["guide_reflection"] if plain["guide_reflection"] else None}
        run.output_summary = {"kept_neutral": not same_count,
                              "kept_neutral_strengths": sum(s == p for s, p in zip(strengths, plain["strengths"]))}
    return out


async def generate_feedback(
    job: str, competency_id: str, question: str, transcript: str, evaluation: dict[str, Any],
    metrics: dict[str, Any] | None, previous: dict[str, Any] | None, persona: str,
    *, llm: AsyncOpenAI | None = None, user_id: str | None = None, session_id: str | None = None,
) -> dict[str, Any]:
    """The `feedback` of API.md 3번: {strengths, improvements, guide, previous_attempt}. Raises ApiError 502 LLM_FAILED."""
    llm = llm or AsyncOpenAI(api_key=os.getenv("LLM_API_KEY"))
    ids = {"llm": llm, "user_id": user_id, "session_id": session_id}
    neutral = await neutral_feedback(job, competency_id, question, transcript, evaluation, metrics, previous, **ids)
    worded = await reword_feedback(neutral, persona, **ids)
    prev = previous_summary(previous)
    if prev:
        prev["summary"] = " ".join(filter(None, [change_text(previous, evaluation), worded["guide_reflection"]]))
    return {"strengths": worded["strengths"], "improvements": worded["improvements"], "guide": worded["guide"],
            "previous_attempt": prev}
