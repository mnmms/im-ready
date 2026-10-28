"""Persona wording (F6-1): the same questions and the same feedback content in both personas, printed side by side.

Run from the repo root (needs OPENAI_API_KEY in .env, and the structured fake resumes from F1-2):

    uv run python model-labs/persona/run.py

1. Questions: resume 03 (data scientist) + a fake pasted posting. The neutral questions are made once with the
   service code, then reworded in each persona, to see that only the wording changes.
2. Feedback: answer feedback (F4-1) is not built yet, so a fixed neutral feedback content is reworded with
   persona.style(..., "feedback") by an experiment-only prompt. This shows the wording difference a blind reader
   should notice (F6 check: 9 of 10); it is not the F4-1 design.
run_logs writes are turned off so the shared DB only holds service calls.
"""
import asyncio
import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from dotenv import load_dotenv  # noqa: E402
from openai import AsyncOpenAI  # noqa: E402

from app import persona, run_log  # noqa: E402
from app.job_posting import structure_posting  # noqa: E402
from app.question_generation import _reword, generate_questions  # noqa: E402

load_dotenv(ROOT / ".env")
HERE = Path(__file__).parent
RESUME = ROOT / "model-labs" / "resume-parsing" / "results" / "resume_03_data_scientist.json"
POSTING_TEXT = """[가상 공고] 데이터 사이언티스트 (경력 3년 이상)
주요업무: 수요예측 모델 개발 및 운영, A/B 테스트 설계와 분석, 사업부 대상 분석 결과 보고
자격요건: Python, SQL 능숙, 시계열·통계 모델링 경험, 실험 설계 경험
우대사항: 제조·유통 도메인 경험, MLOps 경험"""

# Fake neutral feedback for one fake answer: what F4-1 would decide, before any persona wording
FEEDBACK_CONTENT = {
    "competency": "modeling_validation",
    "score": 3,
    "strengths": ["시계열 교차검증으로 검증 기간을 나눈 점", "기존 모델과 비교 기준을 둔 점"],
    "improvements": ["개선 전후 정확도 수치가 없음", "모델 선택에서 본인 판단과 팀 결정이 구분되지 않음"],
    "guide": "개선 효과를 MAPE 같은 지표로 전후 비교하고, 본인이 결정한 부분을 따로 말한다",
}
RENDER_PROMPT = """너는 면접 코치다. 주어진 피드백 내용을 지원자에게 하는 말 3~4문장으로 바꾼다.
- 내용(강점, 보완점, 가이드, 점수)은 더하거나 빼지 않는다. 점수 숫자는 말하지 않는다
- 아래 페르소나의 말투 규칙을 따른다"""


def _no_db(row):
    raise RuntimeError("run_logs is off in experiments")


async def main() -> None:
    run_log._insert = _no_db
    logging.getLogger("app.run_log").setLevel(logging.ERROR)
    llm = AsyncOpenAI()
    resume = json.loads(RESUME.read_text(encoding="utf-8"))["result"]
    posting = await structure_posting(text=POSTING_TEXT, llm=llm)
    out: dict = {"questions": {}, "feedback": {}}

    # A session has one persona, so the neutral questions are made once and only the wording step runs per persona
    neutral = await generate_questions("data_scientist", resume, posting, llm=llm)
    out["questions"]["neutral"] = neutral
    for name in ("friendly", "strict"):
        out["questions"][name] = await _reword(llm, neutral, name, user_id=None, session_id=None)

    print("=== 질문 (같은 중립 질문의 말투만 바꿈)")
    for n, f, s in zip(neutral, out["questions"]["friendly"], out["questions"]["strict"]):
        print(f"\n[{n['competency_id']}] 이력서: {n['resume_basis']} | 공고: {n['posting_basis']}"
              f"\n  neutral:  {n['text']}\n  friendly: {f['text']}\n  strict:   {s['text']}")

    print("\n=== 피드백 (같은 내용)")
    for name in ("friendly", "strict"):
        res = await llm.chat.completions.create(
            model="gpt-4o-mini", temperature=0,
            messages=[{"role": "system", "content": f"{RENDER_PROMPT}\n\n{persona.style(name, 'feedback')}"},
                      {"role": "user", "content": json.dumps(FEEDBACK_CONTENT, ensure_ascii=False)}],
        )
        out["feedback"][name] = res.choices[0].message.content
        print(f"\n{name}:\n{out['feedback'][name]}")

    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "persona.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
