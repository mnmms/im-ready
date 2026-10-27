"""Resume parsing (F1-2) in two steps, so the user sees what leaves the server before any AI call:

1. extract_text + redact: text PDF -> plain text with personal details replaced by labels like [이메일].
   No AI call. The user checks (and may edit) this text.
2. structure_resume: the confirmed text -> structured JSON by the LLM. The text is redacted again here, so
   details the user typed back in are still removed.

Only text PDFs are supported (PRD REQ-01); a scanned PDF has no text layer and raises NO_TEXT_EXTRACTED.
Redaction is rule based and can miss unusual formats, which is why the user confirms the result.
Names are NOT redacted: resume layouts vary too much to find them reliably (the name rules below are
disabled). The name reaches the LLM, but the schema has no field for name or contact details, so it is not stored.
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
_URL = re.compile(r"(?:https?://|www\.)\S+|\b[\w-]+\.github\.io\S*|\b(?:github\.com|gitlab\.com|linkedin\.com|velog\.io|"
                  r"[\w-]+\.tistory\.com|blog\.naver\.com|medium\.com|notion\.site)/\S*")
_RRN = re.compile(r"(?<!\d)\d{6}[-\s]?[1-4]\d{6}(?!\d)")
_BIRTH = re.compile(r"(생년월일|생일|출생)\s*[:：]?\s*\d{2,4}\s*[.\-/년]\s*\d{1,2}\s*[.\-/월]\s*\d{1,2}\s*일?")
_AGE = re.compile(r"만\s*\d{1,2}\s*세|\d{4}\s*년생")
_ADDRESS_LABELED = re.compile(r"(주소|거주지)\s*[:：]?\s*[^\n|·]+")
_ADDRESS = re.compile(r"[가-힣]+(?:특별시|광역시|특별자치시|도)\s+[가-힣]+(?:시|군|구)(?:\s+[가-힣]+(?:구|읍|면))?\s+[가-힣0-9]+(?:로|길|동|리)(?:\s*\d+(?:-\d+)?(?:번?길)?)?")
_NAME_LABELED = re.compile(r"(이름|성명)\s*[:：]\s*([가-힣]{2,4})")
# A name on the first line, followed by a separator or the end of the line: "김서연 | 신입", "한서준".
_NAME_HEADER = re.compile(r"^\s*([가-힣]{2,4})(?=\s*(?:[|·,/(]|$))")
_SURNAMES = set("김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민진지엄채원천방공현함변염여추도소석선설마길연위표명기반라왕금옥육인맹제모탁국어은편용예경봉사부") | {
    "남궁", "황보", "제갈", "선우", "독고", "사공", "서문"}
_NOT_NAMES = {"이력서", "경력기술서", "자기소개서", "포트폴리오", "지원서"}

SYSTEM_PROMPT = (
    "너는 채용 면접 준비를 돕는 도우미다. 이력서 텍스트를 주어진 JSON 스키마로 구조화한다.\n"
    "- 이력서에 적힌 내용만 쓴다. 없는 정보는 추측하지 말고 빈 배열이나 null로 둔다.\n"
    "- 이름, 연락처, 주소, 나이, 성별 같은 개인 식별 정보는 어디에도 쓰지 않는다.\n"
    "- summary는 비우지 않는다. 주력 분야와 핵심 기술·경험을 1~2문장으로 쓴다. 신입·경력 같은 경력 수준과 연차는 쓰지 않는다 (total_experience_months가 맡는다).\n"
    "- 이력서에 총 경력이 적혀 있으면(예: 총 경력 6년) total_experience_months에 그 값을 개월로 쓴다.\n"
    "- '현재', '재직 중'인 기간은 메시지 첫 줄의 기준일까지로 계산한다.\n"
    "- experiences에는 회사·기관에 재직하거나 인턴으로 일한 경력만 넣는다. name은 회사·기관명이다 (예: (주)SI솔루션, 회사 A, 가상커머스).\n"
    "- '팀 프로젝트', '개인 프로젝트', '석사 프로젝트', 부트캠프 과제처럼 회사·기관명이 없는 항목은 experiences가 아니라 projects다.\n"
    "- 한 회사에서 한 과제·프로젝트가 여러 개면 과제마다 experiences 항목을 하나씩 만든다 (name은 회사명, description은 그 과제). 한 줄로 합치지 않는다.\n"
    "- projects에는 회사 밖에서 한 프로젝트(팀·개인·학습·부트캠프·대학원)만 넣는다.\n"
    "- [이름], [이메일] 같은 대괄호 표시는 개인정보를 지운 자리다. 무시한다.\n"
    "- total_experience_months는 재직·인턴 기간의 합계(개월)다. 같은 회사의 겹치는 기간은 한 번만 센다. 부트캠프, 교육, 학습 프로젝트 기간은 넣지 않는다. experiences가 비어 있으면 0, 기간을 알 수 없으면 null.\n"
    "- education에는 학교와 부트캠프·교육과정을 넣는다. 부트캠프는 degree를 '수료'로 쓴다. 학교명이 없으면 school에 이력서 표현을 그대로 쓴다.\n"
    "- description은 과제·프로젝트가 무엇인지 한 줄로 쓴다.\n"
    "- tasks에는 '담당' 등 그 사람이 한 일을 원문 표현 그대로 하나씩 옮긴다. 쉼표로 이어진 일은 나눈다. 생략하거나 요약하지 않는다.\n"
    "- achievements에는 tasks 가운데 결과가 드러난 부분을 다시 옮긴다. '단축', '개선', '향상', '유지', '절감', '일치율', 숫자·%가 있는 결과가 해당한다. "
    "예: '병렬화로 배치 수행 시간 단축' → achievements에 '배치 수행 시간 단축'. 결과가 없으면 빈 배열이다.\n"
    "- 기술(skills)은 이력서에 나온 이름 그대로 쓴다. 각 경력·프로젝트의 skills에는 그 설명에 나온 기술을 넣는다. 중복은 하나로 합친다.\n"
    "- 기간은 이력서 표기를 그대로 옮긴다 (예: 2023.10 - 2023.11)."
)

_str = {"type": "string"}
_nstr = {"type": ["string", "null"]}
_list = {"type": "array", "items": _str}


def _obj(props: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


# description: what the work was (one line). tasks: what the person did there. achievements: results with outcomes.
_ACTIVITY = _obj({"name": _str, "role": _nstr, "period": _nstr, "description": _str, "tasks": _list,
                  "achievements": _list, "skills": _list})

# Field order matters: the model writes fields in this order, so the facts come first and the summary last.
RESUME_SCHEMA = _obj({
    "education": {"type": "array", "items": _obj({"school": _str, "major": _nstr, "degree": _nstr, "period": _nstr})},
    "experiences": {"type": "array", "items": _ACTIVITY},           # 회사·기관 재직·인턴. 회사 안 과제마다 한 항목 (name = 회사명)
    "projects": {"type": "array", "items": _ACTIVITY},              # 회사 밖 프로젝트 (팀·개인·학습·부트캠프·대학원)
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


def _names(text: str) -> set[str]:
    found = {m.group(2) for m in _NAME_LABELED.finditer(text)}
    first = next((line for line in text.splitlines() if line.strip()), "")
    m = _NAME_HEADER.match(first)
    if m and m.group(1) not in _NOT_NAMES and (m.group(1)[0] in _SURNAMES or m.group(1)[:2] in _SURNAMES):
        found.add(m.group(1))
    return found


def redact(text: str) -> tuple[str, list[dict[str, str]]]:
    """Replace personal details with labels. Returns the text and what was removed ({"type", "value"}, once each)."""
    removed: list[dict[str, str]] = []

    def sub(pattern: re.Pattern, label: str, s: str, keep_label_group: bool = False) -> str:
        def repl(m: re.Match) -> str:
            value = m.group(0)
            if {"type": label, "value": value} not in removed:
                removed.append({"type": label, "value": value})
            return f"{m.group(1)}: [{label}]" if keep_label_group else f"[{label}]"
        return pattern.sub(repl, s)

    # for name in sorted(_names(text), key=len, reverse=True):
    #     removed.append({"type": "이름", "value": name})
    #     text = text.replace(name, "[이름]")
    text = sub(_URL, "링크", text)
    text = sub(_EMAIL, "이메일", text)
    text = sub(_RRN, "주민번호", text)
    text = sub(_PHONE, "전화번호", text)
    text = sub(_BIRTH, "생년월일", text, keep_label_group=True)
    text = sub(_AGE, "나이", text)
    text = sub(_ADDRESS_LABELED, "주소", text, keep_label_group=True)
    text = sub(_ADDRESS, "주소", text)
    return text, removed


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
                {"role": "user", "content": f"기준일: {(today or date.today()).isoformat()}\n\n{redact(text)[0][:MAX_TEXT_CHARS]}"},
            ],
            response_format={"type": "json_schema",
                             "json_schema": {"name": "resume", "strict": True, "schema": RESUME_SCHEMA}},
        )
        return json.loads(res.choices[0].message.content)
    except (OpenAIError, json.JSONDecodeError, IndexError, TypeError) as e:
        raise ApiError(502, "LLM_FAILED", "이력서를 분석하지 못했습니다. 잠시 후 다시 시도해 주세요.") from e

