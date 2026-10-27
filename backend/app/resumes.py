from typing import Any

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel

from app import resume
from app.auth import require_token
from app.errors import ApiError


class ResumeParsed(BaseModel):
    prompt_version: str
    resume: dict[str, Any]   # resume.RESUME_SCHEMA


router = APIRouter(dependencies=[Depends(require_token)])


# Lets the resume step (F1-2) run on its own from /docs before it is wired into POST /sessions (F2-1, F1-4).
@router.post("/resumes/parse", response_model=ResumeParsed)
async def parse_resume(file: UploadFile = File(...)) -> ResumeParsed:
    pdf = await file.read()
    if not pdf.startswith(b"%PDF-"):
        raise ApiError(400, "INVALID_FILE", "PDF 파일만 올릴 수 있습니다.")
    return ResumeParsed(prompt_version=resume.PROMPT_VERSION, resume=await resume.parse_resume(pdf))
