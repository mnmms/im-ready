from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Form, Response
from pydantic import BaseModel

from app.auth import require_token
from app.errors import ApiError
from app.resume_parser import MAX_TEXT_CHARS, MIN_TEXT_CHARS
from app.tts import synthesize

Job = Literal["ai_engineer", "data_scientist"]
Persona = Literal["friendly", "strict"]
Mode = Literal["practice", "real"]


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


# shortcut: fixed mock questions, replaced by LLM generation in F1-4 / session storage in F2-1
MOCK_QUESTIONS = [
    Question(id="q1", competency_id="problem_solving", text="가상 프로젝트에서 장애 원인을 찾아 해결했던 경험을 말씀해 주세요."),
    Question(id="q2", competency_id="collaboration", text="팀원과 의견이 달랐을 때 어떻게 합의했는지 말씀해 주세요."),
    Question(id="q3", competency_id="technical_depth", text="가장 자신 있는 모델이나 기술을 깊이 다뤄 본 경험을 말씀해 주세요."),
    Question(id="q4", competency_id="data_handling", text="데이터 품질 문제를 발견하고 개선했던 경험을 말씀해 주세요."),
    Question(id="q5", competency_id="learning_agility", text="새로운 기술을 짧은 기간에 익혀 적용했던 경험을 말씀해 주세요."),
]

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
    # resume_text is what the user confirmed after POST /resumes/redact. Structuring it (resume_parser.structure_resume)
    # and saving it in sessions.resume_structured come with session storage (F2-1) and question generation (F1-4).
    return SessionCreated(
        session_id="s_" + uuid4().hex[:12], job=job, persona=persona, mode=mode, questions=MOCK_QUESTIONS
    )


@router.get("/sessions/{session_id}/questions/{question_id}/audio")
async def question_audio(session_id: str, question_id: str) -> Response:
    # shortcut: any session_id reads the mock questions and is not logged (run_logs.session_id is a uuid FK);
    # look up the stored session and pass its id in F2-1
    question = next((q for q in MOCK_QUESTIONS if q.id == question_id), None)
    if question is None:
        raise ApiError(404, "NOT_FOUND", "질문을 찾을 수 없습니다.")
    return Response(await synthesize(question.text), media_type="audio/mpeg")
