"""Question report for practice mode (F4-1): every attempt at one question -> trend, weaknesses and how to fix them.

The answer feedback is a quick tip for the next retry; the report looks back over all attempts so a weakness that
keeps coming back is turned into a strength. The numbers come from the stored attempts in code: the score and voice
metric trends, and which STAR elements were missing first and are still missing now (content score and voice metrics
are never added together, PRD 8번). The model only writes the summary of the change and, for each weakness left, one
sentence of the last answer to keep and a frame to add. The sentence must be in the transcript and the frame must leave
blanks such as "[수치]" for what only the applicant knows, both checked in code, so a report never makes up an action.
"""
import json
import os
import re
from typing import Any

from openai import AsyncOpenAI, OpenAIError

from app import prompts, rubric
from app.errors import ApiError
from app.evaluation import _quoted
from app.llm_config import llm_model
from app.run_log import log_node, text_summary

REPORT_PROMPT_VERSION = "v2"   # bump with prompts/question_report.txt or SCHEMA; add a row to docs/VERSIONS.md 7번
MAX_PRACTICE = 2
STAR_NAMES = {"s": "상황", "t": "과제", "a": "본인 행동", "r": "결과"}
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_BLANK = re.compile(r"\[[^\]]+\]")

SYSTEM_PROMPT = prompts.load("question_report")

SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "practice": {"type": "array", "items": {
            "type": "object", "properties": {"point": {"type": "string"}, "keep": {"type": "string"}, "add": {"type": "string"}},
            "required": ["point", "keep", "add"], "additionalProperties": False}},
    },
    "required": ["summary", "practice"],
    "additionalProperties": False,
}


def trend(attempts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per attempt, oldest first: the content score and the voice metrics side by side, never summed."""
    rows = []
    for a in sorted(attempts, key=lambda a: a["attempt_no"]):
        m = a.get("metrics") or {}
        rows.append({"attempt": a["attempt_no"], "attempted_at": a["attempted_at"], "score": a["score"],
                     "star": a["evaluation"]["star"], "speech_rate_wpm": m.get("speech_rate_wpm"),
                     "filler_count": (m.get("filler_words") or {}).get("count"),
                     "pause_total_sec": (m.get("pauses") or {}).get("total_sec")})
    return rows


def weaknesses(rows: list[dict[str, Any]]) -> dict[str, list[str]]:
    """STAR elements missing in the first attempt and now present (resolved), and the ones the last attempt still lacks."""
    first, last = rows[0]["star"], rows[-1]["star"]
    return {"resolved": [STAR_NAMES[k] for k in STAR_NAMES if not first[k] and last[k]],
            "remaining": [STAR_NAMES[k] for k in STAR_NAMES if not last[k]]}


def _user_message(job: str, competency_id: str, question: str, attempts: list[dict[str, Any]], weak: dict) -> str:
    c = rubric.competency(job, competency_id)
    anchors = "\n".join(f"{p}점: {text}" for p, text in sorted(c["anchors"].items()))
    lines = [f"[역량] {c['name']}: {c['definition']}", f"[앵커]\n{anchors}", f"[질문]\n{question}"]
    for a in sorted(attempts, key=lambda a: a["attempt_no"]):
        e = a["evaluation"]
        star = ", ".join(f"{STAR_NAMES[k]} {'있음' if v else '없음'}" for k, v in e["star"].items())
        lines.append(f"[{a['attempt_no']}회차] 점수 {e['competency']['score']}, STAR: {star}\n"
                     f"comment: {e['competency']['comment']}\n답변 전사: {a['transcript_text']}")
    last_fb = attempts[-1].get("feedback") or {}
    lines.append(f"[마지막 피드백의 보완점]\n" + ("\n".join(f"- {i}" for i in last_fb.get("improvements", [])) or "- (없음)"))
    lines.append(f"[남은 약점] {', '.join(weak['remaining']) or '없음'}")
    lines.append(f"[해결된 약점] {', '.join(weak['resolved']) or '없음'}")
    return "\n\n".join(lines)


def _usable(item: dict[str, str], last: str, transcripts: str) -> bool:
    """keep is the applicant's own sentence, add leaves a blank and has no number the answers never said."""
    return (_quoted(item["keep"], last) and bool(_BLANK.search(item["add"]))
            and all(n in transcripts for n in _NUMBER.findall(_BLANK.sub("", item["add"]))))


async def build_report(
    job: str, competency_id: str, question: str, attempts: list[dict[str, Any]],
    *, llm: AsyncOpenAI | None = None, user_id: str | None = None, session_id: str | None = None,
) -> dict[str, Any]:
    """The practice question report: {attempts_count, trend, weaknesses, summary, practice, last_feedback}.

    attempts: the stored attempt rows of one question (attempt_no, attempted_at, score, evaluation, metrics,
    transcript_text, feedback), at least one. Raises ApiError 502 LLM_FAILED when the call or its output fails.
    """
    attempts = sorted(attempts, key=lambda a: a["attempt_no"])
    rows = trend(attempts)
    weak = weaknesses(rows)
    message = _user_message(job, competency_id, question, attempts, weak)
    transcripts = " ".join(a["transcript_text"] or "" for a in attempts)
    model = llm_model()
    llm = llm or AsyncOpenAI(api_key=os.getenv("LLM_API_KEY"))
    async with log_node(
        "question_report", user_id=user_id, session_id=session_id, model=model, prompt_version=REPORT_PROMPT_VERSION,
        input_summary={"job": job, "competency_id": competency_id, "attempts": len(attempts), **text_summary(transcripts)},
    ) as run:
        try:
            res = await llm.chat.completions.create(
                model=model, temperature=0,
                messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": message}],
                response_format={"type": "json_schema", "json_schema": {"name": "question_report", "strict": True, "schema": SCHEMA}},
            )
            out = json.loads(res.choices[0].message.content)
        except (OpenAIError, TypeError, ValueError, IndexError) as e:   # TypeError: content is None on a refusal
            raise ApiError(502, "LLM_FAILED", "리포트를 만들지 못했습니다. 다시 시도해 주세요.") from e
        u = getattr(res, "usage", None)
        if u:
            run.tokens = {"prompt_tokens": u.prompt_tokens, "completion_tokens": u.completion_tokens, "total_tokens": u.total_tokens}
        usable = [p for p in out["practice"] if _usable(p, attempts[-1]["transcript_text"] or "", transcripts)]
        practice = usable[:MAX_PRACTICE]
        # items that failed the check; a rising count means the prompt needs work
        run.output_summary = {"practice": len(practice), "dropped_practice": len(out["practice"]) - len(usable),
                              "remaining": len(weak["remaining"])}
    return {"attempts_count": len(attempts), "trend": rows, "weaknesses": weak, "summary": out["summary"],
            "practice": practice, "last_feedback": attempts[-1].get("feedback")}
