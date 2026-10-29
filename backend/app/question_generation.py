"""Question generation (F1-4): structured resume + structured posting + the job's competencies -> 5 main questions.

The competencies and their BARS rubric are fixed per job (backend/app/rubric/); the LLM only writes the wording of one
main question per competency, fitted to the resume and the posting (PRD 8번 "질문 설계"). Fixed criteria keep scores
comparable across sessions.

One LLM call makes all 5 questions, so they do not overlap. The schema has one required key per competency id,
which guarantees exactly one question per competency without checking counts afterwards.
Questions about items banned by the Fair Hiring Procedure Act are refused in the prompt and checked again here
(REQ-01, PRD 8번 공정성).
"""
import json
import os
import re
from collections import Counter
from typing import Any

from openai import AsyncOpenAI, OpenAIError

from app import persona as personas
from app import rubric
from app.errors import ApiError
from app.llm_config import llm_model
from app.run_log import log_node, text_summary

QUESTION_PROMPT_VERSION = "v1"   # bump with SYSTEM_PROMPT/schema and add a row to docs/VERSIONS.md 7번
MAX_TRIES = 2                    # a second try only when a banned topic or an overused resume item slipped through
MAX_SAME_BASIS = 2               # one resume item may back at most this many of the 5 questions

SYSTEM_PROMPT = """너는 경험면접(구조화 면접) 면접관이다. 역량마다 메인 질문을 하나씩 만든다. 역량마다 resume_basis, posting_basis를 먼저 정하고 그것으로 text를 쓴다.

resume_basis (이력서 근거)
- 그 역량의 일이 실제로 적힌 경력·프로젝트를 고른다
  - 기술 역량(모델 설계·학습·실험, 데이터 구축·분석, 모델 검증, 서비스 배포·운영)은 그 기술의 일(모델 학습, 데이터 정제, 배포 등)이 그 항목의 description, tasks, achievements에 적혀 있어야 근거가 된다. 같은 항목의 skills에 기술 이름만 있는 것으로는 부족하다
  - 행동 역량(문제 원인 분석, 협업·의사소통, 결과 전달, 비즈니스 성과)은 직무가 달라도 된다 (예: 팀 프로젝트는 협업, 장애·성능 문제 해결은 원인 분석의 근거)
- 이름이 같은 항목이 있으므로 "name: description" 형태로 쓴다 (예: "회사 A: 제조업 수요예측 시스템 고도화")
- 그 행동이 적힌 항목이 없으면 null이다. 관련 없는 항목을 억지로 고르지 않는다 (예: 채팅 서비스 개발 프로젝트를 모델 실험 질문의 근거로 쓰지 않는다)
- 다섯 질문에 항목을 고루 나눈다. 같은 항목은 최대 두 번까지 쓴다

posting_basis (공고 근거)
- 그 역량과 관련된 공고의 주요업무·자격요건·우대사항 항목이나 키워드를 원문 그대로 하나 고른다. 관련 있는 것이 하나라도 있으면 고른다
- 자격요건이 [신입], [경력]으로 나뉘면 이력서의 total_experience_months에 맞는 쪽에서 고른다 (0이면 [신입])
- 관련 항목이 없을 때만 null이다

text (질문)
- 지원자가 과거에 실제로 한 일을 묻는다. 구체적인 상황 하나를 떠올리게 한다. "만약 ~라면 어떻게 하겠습니까" 같은 가정형은 쓰지 않는다
- resume_basis가 있으면 그 항목의 구체적인 일(tasks, achievements의 표현)을 질문에 넣는다. 프로젝트 이름만 넣고 끝내지 않는다
- resume_basis가 null이면 특정 프로젝트를 지목하지 않고 그 역량에 맞는 경험을 묻는다. posting_basis가 있으면 그 업무와 연결해 묻는다
- 이력서·공고에 없는 사실을 지어내지 않는다. 그 항목에 적히지 않은 일을 했다고 가정하지 않는다. 회사명, 수치, 기술은 적힌 그대로만 쓴다
- 역량의 정의와 행동지표에 맞는 경험을 끌어내되, 평가 기준을 질문에 드러내거나 정답을 암시하지 않는다
- 한두 문장, 존댓말로 쓴다. 물음은 하나만 한다. "그리고 ~", "그 이유는 ~"처럼 물음을 덧붙이지 않는다 (이어지는 질문은 답변을 듣고 따로 한다)
- 다음은 묻지 않는다: 신체조건(키, 체중, 외모), 출신 지역, 혼인 여부, 재산, 가족(부모·형제·자녀)의 학력·직업·재산, 나이, 성별, 종교, 건강"""

# Fair Hiring Procedure Act items (PRD 8번) plus age/gender/religion/health, caught only when the question asks the
# applicant about them: a topic word followed by an asking form. A bare word would also catch work sentences
# ("연령대별 고객 분석", "지식재산권", "자매회사", "서비스 건강 상태 모니터링", "결혼정보 서비스").
# The prompt is the first line of defence.
_ASK = (r"\s*(?:의|이|가|은|는|을|를)?\s*"
        r"(?:여부|어떻게|무엇|뭐|어디|어떠|있으|있나|없으|얼마|하셨|하시|하실|이신|이세요|계신|계시|계세요|계획"
        r"|말씀|알려|여쭤|가지고|가지신"
        # "몇 살", "몇 세인가요" ask the applicant; "몇 세인지 분석" / "몇 개" are work sentences
        r"|몇\s*(?:살|이세|이에|이야|입니|인가|세\s*(?:이신|이세|인가|입니|예요|에요)))")
_TOPIC = (r"신장|체중|몸무게|외모|용모|출신\s*지역|출신지|고향|혼인|결혼|미혼|기혼|나이|연세|연령|성별|종교"
          r"|건강\s*상태|건강|병력|재산")
_FAMILY = r"부모님|가족|형제|자매|자녀|배우자"
_BANNED = re.compile(
    rf"(?:{_TOPIC}){_ASK}"
    rf"|(?:{_FAMILY})\s*(?:께서는|께서|의|분들|분|이|가|은|는)?\s*"
    r"(?:직업|학력|재산|하시는|계시|계신|있으|몇|어떻게|무엇|무슨|어떤|관계)"
    # height only when a measurement is asked ("키가 몇 센티"), not "API 키가 몇 개"
    r"|몇\s*살|(?<![가-힣A-Za-z])키(?:가|는)\s*(?:몇\s*(?:인|이세|이에|이야|입|센티|cm|㎝)|어떻게\s*되|얼마)"
)

# Field order matters: the model writes the bases first, then a question built on them.
_QUESTION = {
    "type": "object",
    "properties": {
        "resume_basis": {"type": ["string", "null"]},
        "posting_basis": {"type": ["string", "null"]},
        "text": {"type": "string"},
    },
    "required": ["resume_basis", "posting_basis", "text"],
    "additionalProperties": False,
}


def schema(job: str) -> dict[str, Any]:
    """One required key per competency id, in rubric order."""
    ids = [c["id"] for c in rubric.load(job)["competencies"]]
    return {"type": "object", "properties": {i: _QUESTION for i in ids}, "required": ids, "additionalProperties": False}


def banned_terms(text: str) -> list[str]:
    return _BANNED.findall(text)


def _problems(questions: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    """(banned terms found, resume items used more than MAX_SAME_BASIS times)."""
    banned = sorted({t for q in questions for t in banned_terms(q["text"])})
    counts = Counter(q["resume_basis"] for q in questions if q["resume_basis"])
    return banned, sorted(b for b, n in counts.items() if n > MAX_SAME_BASIS)


def _competencies(job: str) -> list[dict[str, Any]]:
    """What the LLM needs to aim a question; anchors are left out so the question does not hint at the answer."""
    return [{"id": c["id"], "name": c["name"], "definition": c["definition"], "indicators": c["indicators"]}
            for c in rubric.load(job)["competencies"]]


def _user_message(job: str, resume: dict[str, Any], posting: dict[str, Any]) -> str:
    # summary repeats the facts above it; source/posting_id are bookkeeping, not content
    resume = {k: v for k, v in resume.items() if k != "summary"}
    posting = {k: v for k, v in posting.items() if k not in ("source", "posting_id")}
    dump = lambda o: json.dumps(o, ensure_ascii=False)   # noqa: E731
    return f"[역량]\n{dump(_competencies(job))}\n\n[이력서]\n{dump(resume)}\n\n[공고]\n{dump(posting)}"


async def generate_questions(
    job: str,
    resume: dict[str, Any],
    posting: dict[str, Any],
    *,
    llm: AsyncOpenAI | None = None,
    persona: str | None = None,
    user_id: str | None = None,
    session_id: str | None = None,
) -> list[dict[str, Any]]:
    """5 questions in rubric order: [{"competency_id", "text", "resume_basis", "posting_basis"}].

    resume: resume_parser.RESUME_SCHEMA output. posting: job_posting.structure_posting() output.
    persona: `friendly` or `strict` (F6-1). The questions are made neutral first, then a second call rewords only
        their text in the persona's voice, so the competency and both bases never depend on the persona.
        None keeps the neutral wording (one call).
    Raises ApiError 502 LLM_FAILED when a call fails or a banned topic is still there after MAX_TRIES.
    """
    message = _user_message(job, resume, posting)
    ids = [c["id"] for c in rubric.load(job)["competencies"]]
    llm = llm or AsyncOpenAI(api_key=os.getenv("LLM_API_KEY"))
    questions: list[dict[str, Any]] = []
    for _ in range(MAX_TRIES):
        result = await _call(llm, job, message, user_id=user_id, session_id=session_id)
        questions = [{"competency_id": cid, **result[cid]} for cid in ids]
        banned, overused = _problems(questions)
        if not banned and not overused:
            break
        # temperature is 0, so the retry has to be told what went wrong or it repeats the same answer
        if banned:
            message += f"\n\n[주의] 이전 질문에 묻지 않아야 할 내용({', '.join(banned)})이 있었다. 그 내용을 빼고 다시 만든다."
        if overused:
            message += f"\n\n[주의] 이전 질문이 같은 이력서 항목({', '.join(overused)})을 세 번 이상 썼다. 다른 항목으로 나누거나 null로 둔다."
    if _problems(questions)[0]:   # an uneven spread alone is a quality issue, not a reason to fail the session
        raise ApiError(502, "LLM_FAILED", "질문을 만들지 못했습니다. 다시 시도해 주세요.")
    if not persona:
        return questions
    return await _reword(llm, questions, persona, user_id=user_id, session_id=session_id)


REWORD_PROMPT = """너는 면접 질문의 말투만 바꾼다. 각 질문을 아래 페르소나의 말투로 다시 쓴다.
- 질문의 뜻과 구체적인 내용(회사·프로젝트 이름, 한 일, 기술, 공고 업무)은 하나도 빼거나 바꾸지 않는다
- 묻는 내용을 늘리지 않는다. 물음은 질문마다 하나다
- 예시 문장은 말투만 참고하고 그대로 베끼지 않는다. 다섯 질문이 같은 문장으로 끝나지 않게 한다"""


async def _reword(llm: AsyncOpenAI, questions: list[dict[str, Any]], persona: str, *,
                  user_id: str | None, session_id: str | None) -> list[dict[str, Any]]:
    """Persona wording for the neutral questions. Falls back to the neutral text if a banned term appears."""
    neutral = {q["competency_id"]: q["text"] for q in questions}
    reworded_schema = {"type": "object", "properties": {cid: {"type": "string"} for cid in neutral},
                       "required": list(neutral), "additionalProperties": False}
    model = llm_model()
    async with log_node(
        "question_persona", user_id=user_id, session_id=session_id, model=model,
        prompt_version=personas.PERSONA_VERSION, input_summary={"persona": persona, "questions": len(neutral)},
    ) as run:
        try:
            res = await llm.chat.completions.create(
                model=model, temperature=0,
                messages=[{"role": "system", "content": f"{REWORD_PROMPT}\n\n{personas.style(persona, 'question')}"},
                          {"role": "user", "content": json.dumps(neutral, ensure_ascii=False)}],
                response_format={"type": "json_schema",
                                 "json_schema": {"name": "reworded", "strict": True, "schema": reworded_schema}},
            )
            reworded = json.loads(res.choices[0].message.content)
        except (OpenAIError, TypeError, ValueError, IndexError) as e:
            raise ApiError(502, "LLM_FAILED", "질문을 만들지 못했습니다. 다시 시도해 주세요.") from e
        u = getattr(res, "usage", None)
        if u:
            run.tokens = {"prompt_tokens": u.prompt_tokens, "completion_tokens": u.completion_tokens, "total_tokens": u.total_tokens}
        kept_neutral = [cid for cid, text in reworded.items() if banned_terms(text)]
        run.output_summary = {"questions": len(reworded), "kept_neutral": len(kept_neutral)}
    return [{**q, "text": neutral[q["competency_id"]] if q["competency_id"] in kept_neutral else reworded[q["competency_id"]]}
            for q in questions]


async def _call(llm: AsyncOpenAI, job: str, message: str, *, user_id: str | None, session_id: str | None) -> dict:
    model = llm_model()
    async with log_node(
        "question_generation", user_id=user_id, session_id=session_id,
        model=model, prompt_version=QUESTION_PROMPT_VERSION, input_summary={"job": job, **text_summary(message)},
    ) as run:
        try:
            res = await llm.chat.completions.create(
                model=model, temperature=0,
                messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": message}],
                response_format={"type": "json_schema",
                                 "json_schema": {"name": "questions", "strict": True, "schema": schema(job)}},
            )
            result = json.loads(res.choices[0].message.content)
        except (OpenAIError, TypeError, ValueError, IndexError) as e:   # TypeError: content is None on a refusal
            raise ApiError(502, "LLM_FAILED", "질문을 만들지 못했습니다. 다시 시도해 주세요.") from e
        for q in result.values():
            for key in ("resume_basis", "posting_basis"):
                if isinstance(q[key], str) and q[key].strip().lower() in ("", "null"):
                    q[key] = None   # the model sometimes writes the string "null" for "no basis" (F1-6 run)
        u = res.usage
        if u:
            run.tokens = {"prompt_tokens": u.prompt_tokens, "completion_tokens": u.completion_tokens, "total_tokens": u.total_tokens}
        run.output_summary = {
            "questions": len(result),
            "chars": [len(q["text"]) for q in result.values()],
            "with_resume_basis": sum(q["resume_basis"] is not None for q in result.values()),
            "with_posting_basis": sum(q["posting_basis"] is not None for q in result.values()),
            "banned": sum(bool(banned_terms(q["text"])) for q in result.values()),
        }
    return result
