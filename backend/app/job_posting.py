"""Job posting (F1-3): Wanted posting ID or pasted text -> one structured JSON (API.md `job_posting`).

A posting ID is looked up with the Wanted OpenAPI v1 detail (docs/research/wanted-postings.md). If that fails and the
user also pasted the text, the text is used instead; both paths go through the same LLM step, so the output has the
same keys. The result feeds question generation (F1-4) and the evaluation's posting keywords.
"""
import json
import os
import re

import httpx
from openai import AsyncOpenAI, OpenAIError

from app.errors import ApiError
from app.llm_config import llm_model
from app.run_log import log_node, text_summary

WANTED_DETAIL_URL = "https://openapi.wanted.jobs/v1/jobs/{id}"
POSTING_PROMPT_VERSION = "v1"   # bump with SYSTEM_PROMPT/SCHEMA and add a row to docs/VERSIONS.md 7번
MAX_POSTING_CHARS = 20_000   # pasted text goes to the LLM as is; a real posting body is a few thousand characters
# A bare ID or a posting URL (query and hash ignored)
POSTING_ID = re.compile(r"(?:https?://(?:www\.)?wanted\.co\.kr/wd/)?(\d+)(?:[/?#].*)?")

SYSTEM_PROMPT = """너는 채용공고를 구조화한다. 공고에 적힌 내용만 쓰고 지어내지 않는다.
- main_tasks, requirements, preferred: 주요업무, 자격요건, 우대사항을 항목 하나씩 짧은 한국어 문장으로 옮긴다. 공고에 없으면 빈 배열. "신입", "경력" 같은 구분 제목은 항목으로 넣지 않고 그 아래 항목 앞에 "[신입] ", "[경력] "을 붙인다
- keywords: 직무에 필요한 기술, 도구, 도메인 용어 (예: PyTorch, RAG, A/B 테스트, 추천 시스템). 중복 없이 최대 15개
- annual_from, annual_to: 요구 경력 연수. 신입 가능이면 annual_from=0, "n년 이상"이면 annual_to=null. 적혀 있지 않으면 둘 다 null
- position, company: 포지션명과 회사명. 없으면 null"""

_STR_LIST = {"type": "array", "items": {"type": "string"}}
SCHEMA = {
    "type": "object",
    "properties": {
        "position": {"type": ["string", "null"]},
        "company": {"type": ["string", "null"]},
        "main_tasks": _STR_LIST,
        "requirements": _STR_LIST,
        "preferred": _STR_LIST,
        "keywords": _STR_LIST,
        "annual_from": {"type": ["integer", "null"]},
        "annual_to": {"type": ["integer", "null"]},
    },
    "required": ["position", "company", "main_tasks", "requirements", "preferred", "keywords", "annual_from", "annual_to"],
    "additionalProperties": False,
}


async def structure_posting(
    posting_id: str | None = None,
    text: str | None = None,
    *,
    llm: AsyncOpenAI | None = None,
    http: httpx.AsyncClient | None = None,
    user_id: str | None = None,
    session_id: str | None = None,
) -> dict:
    """Returns {"source": "wanted"|"text", "posting_id", **SCHEMA fields}. Raises ApiError (API.md 1번)."""
    posting_id, text = (posting_id or "").strip(), (text or "").strip()
    if not posting_id and not text:
        raise ApiError(400, "JOB_POSTING_REQUIRED", "채용공고 ID나 공고 텍스트 중 하나를 입력해 주세요.")
    if len(text) > MAX_POSTING_CHARS:
        raise ApiError(400, "INVALID_REQUEST", "공고 텍스트가 너무 깁니다.")
    if posting_id:
        try:
            job_id, job = await fetch_wanted(posting_id, http)
        except ApiError:
            if not text:
                raise
        else:
            result = await _structure(_wanted_text(job), llm, user_id=user_id, session_id=session_id)
            # The API's own fields beat the LLM's reading of the body (annual_from matched the years filter in 32 of 32)
            result.update(position=job["detail"].get("name") or result["position"],
                          company=(job.get("company") or {}).get("name") or result["company"],
                          annual_from=job.get("annual_from"), annual_to=_years_to(job.get("annual_to")))
            return {"source": "wanted", "posting_id": job_id, **result}
    return {"source": "text", "posting_id": None, **await _structure(text, llm, user_id=user_id, session_id=session_id)}


async def fetch_wanted(posting_id: str, http: httpx.AsyncClient | None = None) -> tuple[str, dict]:
    """Wanted v1 detail for an ID or posting URL -> (id, response JSON). Every failure is JOB_POSTING_FAILED.

    A passed `http` client is closed after the call.
    """
    failed = ApiError(502, "JOB_POSTING_FAILED", "원티드 공고를 가져오지 못했습니다. 공고 내용을 직접 붙여넣어 주세요.")
    m = POSTING_ID.fullmatch(posting_id)
    if not m:
        raise failed
    headers = {"wanted-client-id": os.getenv("WANTED_CLIENT_ID", ""), "wanted-client-secret": os.getenv("WANTED_CLIENT_SECRET", "")}
    try:
        async with http or httpx.AsyncClient(timeout=10) as client:
            res = await client.get(WANTED_DETAIL_URL.format(id=m[1]), headers=headers)
        res.raise_for_status()   # an unknown ID is 400 JobNotExists
        job = res.json()
        job["detail"]["name"]   # the real response uses detail.name, not the spec's detail.position
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
        raise failed from e
    return m[1], job


def _years_to(annual_to: int | None) -> int | None:
    return None if annual_to == 100 else annual_to   # Wanted's 100 means "n년 이상"


def _wanted_text(job: dict) -> str:
    """Only the parts the questions use; benefits, address and company tags are left out (minimal collection)."""
    d = job["detail"]
    parts = [("포지션", d.get("name")), ("회사", (job.get("company") or {}).get("name")), ("주요업무", d.get("main_tasks")),
             ("자격요건", d.get("requirements")), ("우대사항", d.get("preferred_points"))]
    return "\n\n".join(f"[{title}]\n{body.strip()}" for title, body in parts if body and body.strip())


async def _structure(text: str, llm: AsyncOpenAI | None, *, user_id: str | None, session_id: str | None) -> dict:
    model = llm_model()
    async with log_node(
        "posting_structuring", user_id=user_id, session_id=session_id,
        model=model, prompt_version=POSTING_PROMPT_VERSION, input_summary=text_summary(text),
    ) as run:
        try:
            llm = llm or AsyncOpenAI(api_key=os.getenv("LLM_API_KEY"))
            res = await llm.chat.completions.create(
                model=model, temperature=0,
                messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": text}],
                response_format={"type": "json_schema", "json_schema": {"name": "job_posting", "strict": True, "schema": SCHEMA}},
            )
            result = json.loads(res.choices[0].message.content)
        except (OpenAIError, TypeError, ValueError) as e:   # TypeError: content is None on a refusal
            raise ApiError(502, "LLM_FAILED", "공고를 분석하지 못했습니다. 다시 시도해 주세요.") from e
        u = res.usage
        if u:
            run.tokens = {"prompt_tokens": u.prompt_tokens, "completion_tokens": u.completion_tokens, "total_tokens": u.total_tokens}
        run.output_summary = {k: len(result[k]) for k in ("main_tasks", "requirements", "preferred", "keywords")}
    return result
