"""Runs the session API against the dev Supabase with real Wanted and LLM calls (F2-1). Only fake data is written.

Run from the repo root, then look at the rows with q.py (queries in model-labs/f2-1-session-smoke/README.md):
  uv run python backend/db/check_sessions.py

Needs SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, LLM_API_KEY, WANTED_CLIENT_ID and WANTED_CLIENT_SECRET in the repo root .env.
There is no session delete (API.md 6번), so every run leaves 4 sessions in the DB.
"""
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
load_dotenv(ROOT / ".env")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

H = {"Authorization": "Bearer dev"}
RESUME = {"resume_text": "가상 이력서 (F2-1 스모크). 가상회사 AI 엔지니어 2022.03-현재, RAG 기반 사내 검색 구축, Python, PyTorch"}
AUDIO = {"audio": ("a.webm", b"x", "audio/webm")}
TEXT = "가상 공고 (F2-1 스모크). [주요업무] LLM 기반 추천 기능 개발, RAG 파이프라인 구축 [자격요건] Python, PyTorch 경험 2년 이상"
WANTED_ID = "394235"   # a real open posting at 26.10.27; replace it if it closes


def main():
    c = TestClient(app)

    print("== 1. posting cases (expect 201 wanted / 201 text / 201 text / 502 JOB_POSTING_FAILED)")
    sessions = {}
    for name, posting in {
        "wanted_id": {"job_posting_id": WANTED_ID},
        "text_only": {"job_posting_text": TEXT},
        "bad_id_with_text": {"job_posting_id": "1", "job_posting_text": TEXT},
        "bad_id_only": {"job_posting_id": "1"},
    }.items():
        t = time.perf_counter()
        r = c.post("/sessions", headers=H, data=RESUME | {"job": "ai_engineer", "persona": "friendly", "mode": "real"} | posting)
        body = r.json()
        sessions[name] = body
        print(name, r.status_code, f"{time.perf_counter() - t:.1f}s", body.get("session_id") or body.get("error"))

    print("== 2. answer flow on a practice session (expect attempt 1 x5, then 2 / end 200 / 409 SESSION_ENDED)")
    r = c.post("/sessions", headers=H,
               data=RESUME | {"job": "data_scientist", "persona": "strict", "mode": "practice", "job_posting_text": TEXT})
    s = r.json()
    print("create", r.status_code, s["session_id"])
    for q in s["questions"]:
        print(" ", q["competency_id"], q["text"])
    q = s["questions"][0]["id"]
    for question in s["questions"] + [s["questions"][0]]:   # every question once, then a retry of the first
        r = c.post(f"/sessions/{s['session_id']}/answers", headers=H, data={"question_id": question["id"]}, files=AUDIO)
        print("answer", question["competency_id"], r.status_code, r.json().get("attempt"))
    r = c.post(f"/sessions/{s['session_id']}/end", headers=H, data={"end_reason": "user_stop"})
    print("end", r.status_code, r.json().get("status"))
    r = c.post(f"/sessions/{s['session_id']}/answers", headers=H, data={"question_id": q}, files=AUDIO)
    print("after end", r.status_code, r.json()["error"]["code"])


if __name__ == "__main__":
    main()
