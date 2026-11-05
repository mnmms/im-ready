import asyncio
import logging
from datetime import datetime, timezone
from functools import cache
from typing import Any, Literal
from uuid import UUID

import parselmouth
from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from postgrest.exceptions import APIError
from pydantic import BaseModel

from app import rubric
from app.audio import decode_audio
from app.auth import require_token
from app.db import get_db
from app.errors import ApiError
from app.evaluation import evaluate_answer
from app.job_posting import structure_posting
from app.metrics import METRICS_VERSION, compute_metrics
from app.llm_config import PROMPT_VERSION, llm_model
from app.practice_feedback import generate_feedback
from app.question_report import build_report
from app.question_generation import generate_questions
from app.resume_parser import MAX_TEXT_CHARS, MIN_TEXT_CHARS, structure_resume
from app.run_log import collect_run_ids, link_attempt
from app.stt import STT_MODEL, transcribe
from app.tts import synthesize
from app.vision import parse_vision

log = logging.getLogger(__name__)

Job = Literal["ai_engineer", "data_scientist"]
Persona = Literal["friendly", "strict"]
Mode = Literal["practice", "real"]
EndReason = Literal["user_stop", "time_limit", "silence"]

# shortcut: every request is the first dev user (backend/db/seeds/dev_user.sql), replace with the logged-in user in F7-1
DEV_USER_ID = "00000000-0000-0000-0000-000000000001"
# Total attempts per question including the first answer (API.md 3번, PRD 3번). Real mode has no retry.
ATTEMPT_LIMIT = {"practice": 5, "real": 1}


class Question(BaseModel):
    id: str
    competency_id: str
    text: str


class SessionCreated(BaseModel):
    session_id: str
    job: Job
    persona: Persona
    mode: Mode
    questions: list[Question]


class AnswerSaved(BaseModel):
    answer_id: str
    attempt: int
    rubric_version: str
    attempted_at: str
    # transcript, metrics and evaluation are filled here (F2-5), feedback in practice mode (F4-1)
    transcript: dict[str, Any] | None = None
    metrics: dict[str, Any] | None = None
    evaluation: dict[str, Any] | None = None
    # the webcam summary the browser sent, returned as stored; null without a camera (F10-3)
    vision: dict[str, Any] | None = None
    feedback: dict[str, Any] | None = None


class QuestionReport(BaseModel):
    """Practice mode question report (API.md 4번, F4-1): trend of every attempt plus how to fix what is left."""
    question_id: str
    attempts_count: int
    trend: list[dict[str, Any]]
    weaknesses: dict[str, list[str]]
    summary: str
    practice: list[dict[str, str]]
    last_feedback: dict[str, Any] | None


class SessionEnded(BaseModel):
    session_id: str
    status: Literal["ended"]
    end_reason: EndReason
    ended_at: str


@cache
def ensure_competencies(job: Job) -> None:
    """questions.competency_id references competencies, so copy the rubric (the source of truth) into the table once per process.
    Weakness tags go along, so attempts.weakness_tags ids can be read back with their labels."""
    competencies = rubric.load(job)["competencies"]
    rows = [{"id": c["id"], "job": job, "name": c["name"], "definition": c["definition"]} for c in competencies]
    get_db().table("competencies").upsert(rows).execute()
    tags = [{"id": w["id"], "competency_id": c["id"], "label": w["label"]} for c in competencies for w in c["weaknesses"]]
    get_db().table("weakness_tags").upsert(tags).execute()


def _one(table: str, **filters: str) -> dict[str, Any] | None:
    query = get_db().table(table).select("*")
    for column, value in filters.items():
        query = query.eq(column, value)
    rows = query.execute().data
    return rows[0] if rows else None


def _session_in_progress(session_id: UUID) -> dict[str, Any]:
    session = _one("sessions", id=str(session_id))
    if session is None:
        raise ApiError(404, "NOT_FOUND", "세션을 찾을 수 없습니다.")
    if session["status"] != "in_progress":
        raise ApiError(409, "SESSION_ENDED", "이미 종료된 세션입니다.")
    return session


router = APIRouter(dependencies=[Depends(require_token)])


@router.post("/sessions", status_code=201, response_model=SessionCreated)
async def create_session(
    resume_text: str = Form(..., min_length=MIN_TEXT_CHARS, max_length=MAX_TEXT_CHARS),
    job: Job = Form(...),
    persona: Persona = Form(...),
    mode: Mode = Form(...),
    job_posting_id: str | None = Form(None),
    job_posting_text: str | None = Form(None),
) -> SessionCreated:
    if not (job_posting_id or "").strip() and not (job_posting_text or "").strip():
        raise ApiError(400, "JOB_POSTING_REQUIRED", "채용공고 ID나 공고 텍스트 중 하나를 입력해 주세요.")
    # The session row comes first so that run_logs of the LLM calls can point at it (FK run_logs.session_id).
    session_id = await asyncio.to_thread(_insert_session, job, persona, mode)
    try:
        # resume_text is what the user confirmed after POST /resumes/redact; structure_resume redacts it once more.
        resume_task = asyncio.create_task(structure_resume(resume_text, user_id=DEV_USER_ID, session_id=session_id))
        try:
            posting = await structure_posting(job_posting_id, job_posting_text, user_id=DEV_USER_ID, session_id=session_id)
        except BaseException:
            resume_task.cancel()   # gather would let the resume LLM call run on after a failed posting (e.g. a bad Wanted ID)
            raise
        resume = await resume_task
        questions = await generate_questions(job, resume, posting, persona=persona, user_id=DEV_USER_ID, session_id=session_id)
        return await asyncio.to_thread(_fill_session, session_id, job, persona, mode, resume, posting, questions)
    except Exception:
        # Roll back so no half-made session stays (not the user-facing delete that API.md 6번 rules out).
        # The failed node's run_logs row keeps its time and user, but its session_id becomes null (on delete set null).
        try:
            await asyncio.to_thread(_delete_session, session_id)
        except Exception:
            log.warning("could not delete half-made session %s", session_id, exc_info=True)
        raise


def _insert_session(job: Job, persona: Persona, mode: Mode) -> str:
    ensure_competencies(job)
    return get_db().table("sessions").insert({
        "user_id": DEV_USER_ID, "job": job, "mode": mode, "persona": persona, "rubric_version": rubric.version(job),
    }).execute().data[0]["id"]


def _delete_session(session_id: str) -> None:
    get_db().table("sessions").delete().eq("id", session_id).execute()   # questions cascade


def _fill_session(
    session_id: str, job: Job, persona: Persona, mode: Mode,
    resume: dict[str, Any], posting: dict[str, Any], generated: list[dict[str, Any]],
) -> SessionCreated:
    db = get_db()
    # Only structured results are stored, never the resume text or the raw posting [제안: 10.27], API.md 1번
    db.table("sessions").update({
        "resume_structured": resume, "posting_structured": posting, "posting_source": posting["source"],
    }).eq("id", session_id).execute()
    # resume_basis/posting_basis have no column yet; they only steer the generation
    questions = db.table("questions").insert([
        {"session_id": session_id, "position": i, "competency_id": q["competency_id"], "text": q["text"]}
        for i, q in enumerate(generated, start=1)
    ]).execute().data
    questions.sort(key=lambda q: q["position"])
    return SessionCreated(
        session_id=session_id, job=job, persona=persona, mode=mode,
        questions=[Question(id=q["id"], competency_id=q["competency_id"], text=q["text"]) for q in questions],
    )


@router.get("/sessions/{session_id}/questions/{question_id}/audio")
async def question_audio(session_id: UUID, question_id: UUID) -> Response:
    # An ended session still serves audio: the report may replay a question. The audio is made per request, never stored.
    session = await asyncio.to_thread(_one, "sessions", id=str(session_id))
    question = session and await asyncio.to_thread(_one, "questions", id=str(question_id), session_id=session["id"])
    if not question:
        raise ApiError(404, "NOT_FOUND", "이 세션의 질문을 찾을 수 없습니다.")
    audio = await synthesize(question["text"], user_id=session["user_id"], session_id=session["id"])
    return Response(audio, media_type="audio/mpeg")


def _next_attempt_no(session: dict[str, Any], question: dict[str, Any]) -> int:
    done = get_db().table("attempts").select("attempt_no").eq("question_id", question["id"]).execute().data
    attempt_no = max((a["attempt_no"] for a in done), default=0) + 1
    if attempt_no > ATTEMPT_LIMIT[session["mode"]]:
        raise ApiError(409, "ATTEMPT_LIMIT_EXCEEDED", "이 질문에 더 답할 수 없습니다.")
    return attempt_no


def _previous_attempt(question: dict[str, Any]) -> dict[str, Any] | None:
    """The latest stored attempt of this question, which the practice feedback compares against."""
    done = get_db().table("attempts").select("attempt_no, evaluation, metrics, feedback").eq("question_id", question["id"]).execute().data
    return max(done, key=lambda a: a["attempt_no"], default=None)


def _decode_and_measure(data: bytes, words: list[dict[str, Any]]) -> dict[str, Any]:
    samples, rate = decode_audio(data)
    return compute_metrics(words, parselmouth.Sound(samples, sampling_frequency=rate))


@router.post("/sessions/{session_id}/answers", response_model=AnswerSaved)
async def save_answer(
    session_id: UUID, question_id: UUID = Form(...), audio: UploadFile = File(...), vision: str | None = Form(None),
) -> AnswerSaved:
    # checked first: a malformed summary is a client bug and costs nothing
    vision_summary = parse_vision(vision)
    session = await asyncio.to_thread(_session_in_progress, session_id)
    question = await asyncio.to_thread(_one, "questions", id=str(question_id), session_id=session["id"])
    if question is None:
        raise ApiError(404, "NOT_FOUND", "이 세션의 질문을 찾을 수 없습니다.")
    # The audio is never stored (PRD 9번); it only lives in memory for STT and the voice metrics.
    data = await audio.read()
    if not data:
        raise ApiError(400, "INVALID_AUDIO", "녹음 파일이 비어 있습니다.")
    # Checked before the paid STT/LLM calls. A failed call below saves nothing, so it does not use up an attempt.
    attempt_no = await asyncio.to_thread(_next_attempt_no, session, question)

    log_ids = {"user_id": session["user_id"], "session_id": session["id"]}
    # the attempt does not exist yet, so its stt/answer_evaluation/feedback log rows are linked after the insert below
    with collect_run_ids() as run_ids:
        transcript = await transcribe(data, **log_ids)
        metrics = await asyncio.to_thread(_decode_and_measure, data, transcript["words"])
        evaluation = await evaluate_answer(session["job"], question["competency_id"], question["text"], transcript["text"], **log_ids)
        result = {"star": evaluation["star"], "competency": evaluation["competency"]}
        feedback = None
        if session["mode"] == "practice":   # real mode gets no per-answer feedback, only the session report (PRD 3번)
            previous = await asyncio.to_thread(_previous_attempt, question)
            feedback = await generate_feedback(session["job"], question["competency_id"], question["text"],
                                               transcript["text"], result, metrics, previous, session["persona"], **log_ids)

    db = get_db()
    try:
        attempt = db.table("attempts").insert({
            "user_id": session["user_id"], "job": session["job"], "session_id": session["id"], "mode": session["mode"],
            "question_id": question["id"], "competency_id": question["competency_id"], "attempt_no": attempt_no,
            "rubric_version": session["rubric_version"],
            "transcript_text": transcript["text"], "transcript_words": transcript["words"], "metrics": metrics,
            "evaluation": result, "score": evaluation["competency"]["score"], "feedback": feedback,
            "weakness_tags": evaluation["weakness_tags"],
            "llm_model": evaluation["llm_model"], "stt_model": STT_MODEL, "metrics_module": METRICS_VERSION,
            "prompt_version": evaluation["prompt_version"], "vision": vision_summary,
        }).execute().data[0]
    except APIError as e:
        # Two parallel uploads for one question both pass the count above; unique (question_id, attempt_no) stops the
        # second. That is the same conflict as the limit, while any other DB error stays a 500.
        if e.code != "23505":   # unique_violation
            raise
        raise ApiError(409, "ATTEMPT_LIMIT_EXCEEDED", "이 질문에 더 답할 수 없습니다.") from e
    await link_attempt(run_ids, attempt["id"])
    return AnswerSaved(
        answer_id=attempt["id"], attempt=attempt_no, rubric_version=attempt["rubric_version"],
        attempted_at=attempt["attempted_at"], transcript=transcript, metrics=metrics, evaluation=result, feedback=feedback,
        vision=vision_summary,
    )


def _attempts_of(question: dict[str, Any]) -> list[dict[str, Any]]:
    return get_db().table("attempts").select(
        "attempt_no, attempted_at, score, evaluation, metrics, transcript_text, feedback").eq("question_id", question["id"]).execute().data


def _save_report(session_id: str, question_id: str, stored: dict[str, Any] | None, content: dict[str, Any]) -> None:
    row = {"content": content, "llm_model": llm_model(), "prompt_version": PROMPT_VERSION}
    if stored:   # more attempts since the stored report; one row per question (reports_question_uidx)
        get_db().table("reports").update(row).eq("id", stored["id"]).execute()
        return
    try:
        get_db().table("reports").insert({"session_id": session_id, "type": "question", "question_id": question_id, **row}).execute()
    except APIError as e:
        if e.code != "23505":   # unique_violation: a parallel request saved this report first, and its content is as good
            raise


@router.get("/sessions/{session_id}/questions/{question_id}/report", response_model=QuestionReport)
async def question_report(session_id: UUID, question_id: UUID) -> QuestionReport:
    session = await asyncio.to_thread(_one, "sessions", id=str(session_id))
    question = session and await asyncio.to_thread(_one, "questions", id=str(question_id), session_id=session["id"])
    if not question or session["mode"] != "practice":   # real mode has the session report (4번) instead
        raise ApiError(404, "NOT_FOUND", "이 세션의 연습 질문을 찾을 수 없습니다.")
    attempts = await asyncio.to_thread(_attempts_of, question)
    if not attempts:
        raise ApiError(409, "NO_ATTEMPTS", "이 질문에 답한 기록이 없습니다.")
    # Made once and read from the DB afterwards (reports, [확정: 10.26]); a new attempt makes the stored one stale.
    stored = await asyncio.to_thread(_one, "reports", question_id=question["id"], type="question")
    if stored and stored["content"].get("attempts_count") == len(attempts):
        content = stored["content"]
    else:
        content = await build_report(session["job"], question["competency_id"], question["text"], attempts,
                                     user_id=session["user_id"], session_id=session["id"])
        await asyncio.to_thread(_save_report, session["id"], question["id"], stored, content)
    return QuestionReport(question_id=question["id"], **content)


@router.post("/sessions/{session_id}/end", response_model=SessionEnded)
def end_session(session_id: UUID, end_reason: EndReason = Form(...)) -> SessionEnded:
    session = _session_in_progress(session_id)
    ended = get_db().table("sessions").update({
        "status": "ended", "end_reason": end_reason, "ended_at": datetime.now(timezone.utc).isoformat(),
    }).eq("id", session["id"]).execute().data[0]
    return SessionEnded(session_id=ended["id"], status="ended", end_reason=end_reason, ended_at=ended["ended_at"])
