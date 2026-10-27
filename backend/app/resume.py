"""Resume parsing (F1-2): text PDF -> plain text -> structured JSON by the LLM.

Only text PDFs are supported (PRD REQ-01); a scanned PDF has no text layer and raises NO_TEXT_EXTRACTED.
Before the text leaves the server for the LLM, e-mail addresses and phone numbers are masked, and the
schema has no field for name or contact details, so the stored JSON carries none of them.
"""
import io
import json
import os
import re
from datetime import date
from typing import Any

from openai import AsyncOpenAI, OpenAIError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.errors import ApiError

PROMPT_VERSION = "v1"       # bump when SYSTEM_PROMPT or RESUME_SCHEMA changes (docs/VERSIONS.md)
MIN_TEXT_CHARS = 20         # less than this is treated as "no text layer"
MAX_TEXT_CHARS = 20000      # longer resumes are cut before the LLM call

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
_PHONE = re.compile(r"(?<!\d)(?:(?:\+?82[-\s]?)?0?1[016789][-\s.]?\d{3,4}[-\s.]?\d{4}|0\d{1,2}[-\s.]\d{3,4}[-\s.]\d{4})(?!\d)")

SYSTEM_PROMPT = (
    "너는 채용 면접 준비를 돕는 도우미다. 이력서 텍스트를 주어진 JSON 스키마로 구조화한다.\n"
    "- 이력서에 적힌 내용만 쓴다. 없는 정보는 추측하지 말고 빈 배열이나 null로 둔다.\n"
    "- 이름, 연락처, 주소, 나이, 성별 같은 개인 식별 정보는 어디에도 쓰지 않는다.\n"
    "- summary는 비우지 않는다. 주력 분야와 핵심 기술·경험을 1~2문장으로 쓴다. 신입·경력 같은 경력 수준과 연차는 쓰지 않는다 (total_experience_months가 맡는다).\n"
    "- 이력서에 총 경력이 적혀 있으면(예: 총 경력 6년) total_experience_months에 그 값을 개월로 쓴다.\n"
    "- '현재', '재직 중'인 기간은 메시지 첫 줄의 기준일까지로 계산한다.\n"
    "- experiences에는 회사·기관에 재직하거나 인턴으로 일한 경력만 넣는다 (name은 회사·기관명).\n"
    "- 팀·개인·학습·부트캠프·대학원 프로젝트는 projects에 넣는다. 회사 경력 안의 개별 과제도 projects에 넣고 description에 회사명을 적는다.\n"
    "- total_experience_months는 재직·인턴 기간의 합계(개월)다. 부트캠프, 교육, 학습 프로젝트 기간은 넣지 않는다. experiences가 비어 있으면 0, 기간을 알 수 없으면 null.\n"
    "- education에는 학교와 부트캠프·교육과정을 넣는다. 부트캠프는 degree를 '수료'로 쓴다. 학교명이 없으면 school에 이력서 표현을 그대로 쓴다.\n"
    "- 성과(achievements)는 수치나 결과가 드러난 문장을 원문 표현 그대로 짧게 옮긴다.\n"
    "- 기술(skills)은 이력서에 나온 이름 그대로 쓴다. 각 경력·프로젝트의 skills에는 그 설명에 나온 기술을 넣는다. 중복은 하나로 합친다.\n"
    "- 기간은 이력서 표기를 그대로 옮긴다 (예: 2023.10 - 2023.11)."
)

_str = {"type": "string"}
_nstr = {"type": ["string", "null"]}
_list = {"type": "array", "items": _str}


def _obj(props: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


_ACTIVITY = _obj({"name": _str, "role": _nstr, "period": _nstr, "description": _str, "achievements": _list, "skills": _list})

# Field order matters: the model writes fields in this order, so the facts come first and the summary last.
RESUME_SCHEMA = _obj({
    "education": {"type": "array", "items": _obj({"school": _str, "major": _nstr, "degree": _nstr, "period": _nstr})},
    "experiences": {"type": "array", "items": _ACTIVITY},           # 회사·기관 재직·인턴 경력 (name = 회사·기관명)
    "projects": {"type": "array", "items": _ACTIVITY},              # 프로젝트 (팀·개인·학습·회사 안 과제)
    "skills": _list,
    "certifications": _list,                                         # 자격증, 수상
    "total_experience_months": {"type": ["integer", "null"]},        # 재직·인턴 개월 수. 신입이면 0, 알 수 없으면 null
    "summary": _str,                                                 # 지원자를 1~2문장으로 (경력 수준, 주력 분야)
})


def extract_text(pdf: bytes) -> str:
    """Text of every page, joined. Raises NO_TEXT_EXTRACTED for a scanned or broken PDF."""
    try:
        reader = PdfReader(io.BytesIO(pdf))
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    except (PdfReadError, ValueError, KeyError) as e:
        raise ApiError(422, "NO_TEXT_EXTRACTED", "이력서에서 텍스트를 추출하지 못했습니다. 텍스트가 있는 PDF를 올려 주세요.") from e
    text = re.sub(r"[ \t]+\n", "\n", text).strip()
    if len(re.sub(r"\s", "", text)) < MIN_TEXT_CHARS:
        raise ApiError(422, "NO_TEXT_EXTRACTED", "이력서에서 텍스트를 추출하지 못했습니다. 스캔한 PDF가 아니라 텍스트가 있는 PDF를 올려 주세요.")
    return text


def mask_contacts(text: str) -> str:
    return _PHONE.sub("[전화번호]", _EMAIL.sub("[이메일]", text))


async def structure_resume(text: str, client: AsyncOpenAI | None = None, today: date | None = None) -> dict[str, Any]:
    """Structured resume JSON (RESUME_SCHEMA). Raises LLM_FAILED when the model call or its output fails.

    today: the reference date for periods written as '현재' (the model does not know the date).
    """
    client = client or AsyncOpenAI(api_key=os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY"))
    try:
        res = await client.chat.completions.create(
            model=os.getenv("LLM_MODEL") or "gpt-4o-mini",
            temperature=0,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"기준일: {(today or date.today()).isoformat()}\n\n{mask_contacts(text)[:MAX_TEXT_CHARS]}"},
            ],
            response_format={"type": "json_schema",
                             "json_schema": {"name": "resume", "strict": True, "schema": RESUME_SCHEMA}},
        )
        return json.loads(res.choices[0].message.content)
    except (OpenAIError, json.JSONDecodeError, IndexError, TypeError) as e:
        raise ApiError(502, "LLM_FAILED", "이력서를 분석하지 못했습니다. 잠시 후 다시 시도해 주세요.") from e


async def parse_resume(pdf: bytes, client: AsyncOpenAI | None = None) -> dict[str, Any]:
    return await structure_resume(extract_text(pdf), client)
