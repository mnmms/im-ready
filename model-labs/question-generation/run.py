"""Question generation (F1-4) on the fake resumes: one real LLM run per resume, printed and saved to results/.

Run from the repo root (needs OPENAI_API_KEY, WANTED_CLIENT_ID and WANTED_CLIENT_SECRET in .env):

    uv run python model-labs/question-generation/run.py

Inputs: the structured fake resumes in model-labs/resume-parsing/results/ (F1-2), Wanted posting 394235 for the AI
engineer resumes and a fake pasted posting for the data scientist. run_logs writes are turned off so the shared DB
only holds service calls. results/ is git-ignored because it quotes a real Wanted posting (terms of use [미정]).
"""
import asyncio
import json
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from dotenv import load_dotenv  # noqa: E402
from openai import AsyncOpenAI  # noqa: E402

from app import run_log  # noqa: E402
from app.job_posting import structure_posting  # noqa: E402
from app.question_generation import banned_terms, generate_questions  # noqa: E402

load_dotenv(ROOT / ".env")
HERE = Path(__file__).parent
RESUMES = ROOT / "model-labs" / "resume-parsing" / "results"
WANTED_AI_POSTING = "394235"
DS_POSTING_TEXT = """[가상 공고] 데이터 사이언티스트 (경력 3년 이상)
주요업무: 수요예측 모델 개발 및 운영, A/B 테스트 설계와 분석, 사업부 대상 분석 결과 보고
자격요건: Python, SQL 능숙, 시계열·통계 모델링 경험, 실험 설계 경험
우대사항: 제조·유통 도메인 경험, MLOps 경험"""
CASES = [("resume_01_junior_backend", "ai_engineer", "ai"), ("resume_02_si_developer", "ai_engineer", "ai"),
         ("resume_03_data_scientist", "data_scientist", "ds")]


def _no_db(row):
    raise RuntimeError("run_logs is off in experiments")


async def main() -> None:
    run_log._insert = _no_db   # log_node swallows the failure and the call goes on
    logging.getLogger("app.run_log").setLevel(logging.ERROR)   # hide the warning it prints for each skipped row
    llm = AsyncOpenAI()
    postings = {"ai": await structure_posting(WANTED_AI_POSTING, llm=llm),
                "ds": await structure_posting(text=DS_POSTING_TEXT, llm=llm)}
    out = {}
    for name, job, posting in CASES:
        resume = json.loads((RESUMES / f"{name}.json").read_text(encoding="utf-8"))["result"]
        start = time.perf_counter()
        questions = await generate_questions(job, resume, postings[posting], llm=llm)
        out[name] = {"job": job, "posting": posting, "ms": round((time.perf_counter() - start) * 1000), "questions": questions}
        print(f"\n=== {name} ({job}, {out[name]['ms']} ms)")
        for q in questions:
            print(f"- [{q['competency_id']}] {q['text']}\n    resume: {q['resume_basis']} | posting: {q['posting_basis']}"
                  f" | banned: {banned_terms(q['text'])}")
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "questions.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
