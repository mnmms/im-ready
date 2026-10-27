from typing import Any

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel, Field

from app import resume_parser
from app.auth import require_token
from app.errors import ApiError


class Removed(BaseModel):
    type: str    # 이메일, 전화번호, 링크, 주민번호, 생년월일, 나이, 주소
    value: str   # the original text, shown back to the user only (never sent to the LLM or logged)


class ResumeRedacted(BaseModel):
    text: str                # resume text with personal details replaced by labels like [이메일]
    removed: list[Removed]
    truncated: bool          # true when the text was cut to MAX_TEXT_CHARS, the limit /resumes/structure and /sessions accept


class ResumeConfirmed(BaseModel):
    text: str = Field(min_length=resume_parser.MIN_TEXT_CHARS, max_length=resume_parser.MAX_TEXT_CHARS)


class ResumeStructured(BaseModel):
    prompt_version: str
    resume: dict[str, Any]   # resume_parser.RESUME_SCHEMA


router = APIRouter(dependencies=[Depends(require_token)])


# Step 1 (no AI call): show the user what would be sent, with personal details removed.
@router.post("/resumes/redact", response_model=ResumeRedacted)
async def redact_resume(file: UploadFile = File(...)) -> ResumeRedacted:
    pdf = await file.read()
    if not pdf.startswith(b"%PDF-"):
        raise ApiError(400, "INVALID_FILE", "PDF 파일만 올릴 수 있습니다.")
    text, removed = resume_parser.redact(resume_parser.extract_text(pdf))
    # Cut here so the user confirms exactly what the next steps accept, instead of being rejected after confirming.
    truncated = len(text) > resume_parser.MAX_TEXT_CHARS
    return ResumeRedacted(text=text[:resume_parser.MAX_TEXT_CHARS], removed=removed, truncated=truncated)


# Step 2: only the text the user confirmed goes to the LLM (redacted once more on the way).
@router.post("/resumes/structure", response_model=ResumeStructured)
async def structure_resume(body: ResumeConfirmed) -> ResumeStructured:
    return ResumeStructured(prompt_version=resume_parser.PROMPT_VERSION, resume=await resume_parser.structure_resume(body.text))
