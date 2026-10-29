"""F1 acceptance check (F1-6): fake resumes + Wanted/pasted postings -> structured JSON -> questions, with the machine checks.

Run from the repo root (needs OPENAI_API_KEY, WANTED_CLIENT_ID and WANTED_CLIENT_SECRET in .env):

    uv run --group model-labs python model-labs/resume-parsing/run.py      # resume PDFs + structured resumes (F1-2)
    uv run --group model-labs python model-labs/f1-6-f1-acceptance/run.py

The second script reads model-labs/resume-parsing/results/, structures 3 postings, generates questions and checks:
schema 6/6, one question per competency, banned topics 0, basis present (a human still judges the keywords),
scan PDF and Wanted failure messages. results/ is git-ignored because it quotes real Wanted postings (terms of use [미정]).
"""
import asyncio
import io
import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from dotenv import load_dotenv  # noqa: E402
from openai import AsyncOpenAI  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

from app import resume_parser, run_log  # noqa: E402
from app.errors import ApiError  # noqa: E402
from app.job_posting import SCHEMA as POSTING_SCHEMA, structure_posting  # noqa: E402
from app.question_generation import banned_terms, generate_questions, schema as question_schema  # noqa: E402

load_dotenv(ROOT / ".env")
HERE = Path(__file__).parent
RESUMES = ROOT / "model-labs" / "resume-parsing" / "results"
PASTED_POSTING = """[가상 공고] 데이터 사이언티스트 (경력 3년 이상)
주요업무: 수요예측 모델 개발 및 운영, A/B 테스트 설계와 분석, 사업부 대상 분석 결과 보고
자격요건: Python, SQL 능숙, 시계열·통계 모델링 경험, 실험 설계 경험
우대사항: 제조·유통 도메인 경험, MLOps 경험"""
# Backend/SI careers moving to AI engineer is a job change on purpose (the posting asks for what the resume lacks).
CASES = [("resume_01_junior_backend", "ai_engineer", {"posting_id": "394235"}),
         ("resume_02_si_developer", "ai_engineer", {"posting_id": "380872"}),
         ("resume_03_data_scientist", "data_scientist", {"text": PASTED_POSTING})]


def check_schema(value, schema, path="$") -> list[str]:
    """Subset of JSON Schema that the strict OpenAI schemas use. Returns the problems found."""
    kinds = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
    py = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float), "boolean": bool, "null": type(None)}
    if not any(isinstance(value, py[k]) and not (k == "integer" and isinstance(value, bool)) for k in kinds):
        return [f"{path}: expected {kinds}, got {type(value).__name__}"]
    problems = []
    if isinstance(value, dict):
        props = schema.get("properties", {})
        problems += [f"{path}.{k}: missing" for k in schema.get("required", []) if k not in value]
        problems += [f"{path}.{k}: unexpected key" for k in value if k not in props]
        for k, v in value.items():
            if k in props:
                problems += check_schema(v, props[k], f"{path}.{k}")
    if isinstance(value, list) and "items" in schema:
        for i, v in enumerate(value):
            problems += check_schema(v, schema["items"], f"{path}[{i}]")
    return problems


def has_basis(q) -> bool:
    # the model sometimes writes the string "null" instead of JSON null (seen in the F1-6 run), so it does not count
    return any(isinstance(b, str) and b.strip() and b.strip().lower() != "null" for b in (q["resume_basis"], q["posting_basis"]))


def _no_db(row):
    raise RuntimeError("run_logs is off in experiments")


async def main() -> None:
    run_log._insert = _no_db   # log_node swallows the failure; the shared DB only holds service calls
    logging.getLogger("app.run_log").setLevel(logging.ERROR)
    llm = AsyncOpenAI()
    report = {"cases": [], "failures": {}}
    for name, job, posting_in in CASES:
        resume = json.loads((RESUMES / f"{name}.json").read_text(encoding="utf-8"))["result"]
        posting = await structure_posting(**posting_in, llm=llm)
        questions = await generate_questions(job, resume, posting, llm=llm)
        by_id = {q["competency_id"]: q for q in questions}
        report["cases"].append({
            "resume": name, "job": job, "posting": posting_in.get("posting_id", "pasted"),
            "resume_schema_problems": check_schema(resume, resume_parser.RESUME_SCHEMA),
            "posting_schema_problems": check_schema({k: v for k, v in posting.items() if k in POSTING_SCHEMA["properties"]}, POSTING_SCHEMA),
            "competency_ids_ok": sorted(by_id) == sorted(question_schema(job)["required"]) and len(questions) == len(by_id),
            "banned": {q["competency_id"]: banned_terms(q["text"]) for q in questions if banned_terms(q["text"])},
            "questions": [{"competency_id": q["competency_id"], "text": q["text"], "resume_basis": q["resume_basis"],
                           "posting_basis": q["posting_basis"], "has_basis": has_basis(q)}
                          for q in questions],
        })
        print(name, "done")
    scan = io.BytesIO()   # a PDF with a drawn box and no text layer stands in for a scan
    c = canvas.Canvas(scan)
    c.rect(50, 50, 200, 200)
    c.save()
    for label, call in (("scan_pdf", lambda: resume_parser.extract_text(scan.getvalue())),
                        ("wanted_missing", lambda: structure_posting("99999999", llm=llm))):
        try:
            result = call()
            report["failures"][label] = {"error": None}
            if asyncio.iscoroutine(result):
                await result
        except ApiError as e:
            report["failures"][label] = {"status": e.status_code, "code": e.code, "message": e.message}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"schema_ok": sum(not c["resume_schema_problems"] for c in report["cases"]) + sum(not c["posting_schema_problems"] for c in report["cases"]),
                      "competency_ids_ok": [c["competency_ids_ok"] for c in report["cases"]],
                      "has_basis": [sum(q["has_basis"] for q in c["questions"]) for c in report["cases"]],
                      "string_null": sum(q[k] == "null" for c in report["cases"] for q in c["questions"] for k in ("resume_basis", "posting_basis")),
                      "banned": [c["banned"] for c in report["cases"]], "failures": report["failures"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
