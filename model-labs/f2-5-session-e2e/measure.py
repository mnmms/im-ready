"""F2-5 end-to-end: one practice session, 10 answer turns with the F3-2 fake recordings, real STT/LLM/dev Supabase.

Run from the repo root:
  uv run python model-labs/f2-5-session-e2e/measure.py

Needs OPENAI_API_KEY (stands in for LLM_API_KEY / STT_API_KEY / TTS_API_KEY until the MVP), SUPABASE_URL and
SUPABASE_SERVICE_ROLE_KEY in the repo root .env. Leaves 1 session, 10 attempts and their run_logs in the dev DB
(there is no session delete, API.md 6번). External calls: 1 resume + 1 posting + 1-2 question + 1 persona LLM calls,
then 10 whisper-1 and 10 evaluation calls. Writes results.json (sizes and times only) and db-rows.json (the session's attempts and run_logs rows) next to this file.
"""
import json
import os
import statistics
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "backend"))
load_dotenv(ROOT / ".env")
for name in ("LLM_API_KEY", "STT_API_KEY", "TTS_API_KEY"):
    os.environ.setdefault(name, os.environ["OPENAI_API_KEY"])

from fastapi.testclient import TestClient  # noqa: E402

from app import sessions  # noqa: E402
from app.audio import decode_audio  # noqa: E402
from app.db import get_db  # noqa: E402
from app.main import app  # noqa: E402

H = {"Authorization": "Bearer dev"}
AUDIO_DIR = ROOT / "data/samples/score-delivery-samples/audio"
TEXT = "가상 공고 (F2-5 측정). [주요업무] LLM 기반 추천 기능 개발, RAG 파이프라인 구축 [자격요건] Python, PyTorch 경험 2년 이상"
RESUME = "가상 이력서 (F2-5 측정). 가상회사 AI 엔지니어 2022.03-현재, RAG 기반 사내 검색 구축, 추천 API 지연 개선, Python, PyTorch"

metrics_ms: list[float] = []
_real = sessions._decode_and_measure


def timed(data, words):
    t = time.perf_counter()
    try:
        return _real(data, words)
    finally:
        metrics_ms.append((time.perf_counter() - t) * 1000)


sessions._decode_and_measure = timed


def spread(values):
    return {"median": round(statistics.median(values), 1), "min": round(min(values), 1), "max": round(max(values), 1), "n": len(values)}


def export_rows(session_id):
    """Keeps the stored rows next to the summary, so the result can be checked without the dev DB (fake data only)."""
    db = get_db()
    rows = {
        "attempts": db.table("attempts").select("*").eq("session_id", session_id).execute().data,
        "run_logs": db.table("run_logs").select("*").eq("session_id", session_id).execute().data,
    }
    for table in rows.values():
        table.sort(key=lambda r: r.get("attempted_at") or r["started_at"])
    (HERE / "db-rows.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    c = TestClient(app)
    t = time.perf_counter()
    r = c.post("/sessions", headers=H, data={
        "resume_text": RESUME, "job": "ai_engineer", "persona": "friendly", "mode": "practice", "job_posting_text": TEXT})
    create_sec = time.perf_counter() - t
    assert r.status_code == 201, r.text
    s = r.json()
    print("session", s["session_id"], f"{create_sec:.1f}s")

    files = sorted(AUDIO_DIR.glob("*.webm"))
    turns = []
    for i, f in enumerate(files):
        q = s["questions"][i % len(s["questions"])]   # 5 questions x 2 answers each
        data = f.read_bytes()
        samples, rate = decode_audio(data)
        t = time.perf_counter()
        r = c.post(f"/sessions/{s['session_id']}/answers", headers=H, data={"question_id": q["id"]}, files={"audio": (f.name, data, "audio/webm")})
        sec = time.perf_counter() - t
        body = r.json()
        turn = {"file": f.name, "audio_sec": round(len(samples) / rate, 1), "status": r.status_code, "turn_sec": round(sec, 2),
                "attempt": body.get("attempt"), "words": len((body.get("transcript") or {}).get("words", [])),
                "score": ((body.get("evaluation") or {}).get("competency") or {}).get("score"),
                "error": (body.get("error") or {}).get("code")}
        turns.append(turn)
        print(turn)
    c.post(f"/sessions/{s['session_id']}/end", headers=H, data={"end_reason": "user_stop"})

    logs = get_db().table("run_logs").select("*").eq("session_id", s["session_id"]).execute().data
    logs.sort(key=lambda x: x["started_at"])
    by_node = {}
    for row in logs:
        by_node.setdefault(row["node"], []).append(row)
    ok = [x for x in turns if x["status"] == 200]
    result = {
        "session_id": s["session_id"], "create_sec": round(create_sec, 1), "turns": turns,
        "turn_sec": spread([x["turn_sec"] for x in ok]) if ok else None,
        "metrics_ms": spread(metrics_ms) if metrics_ms else None,
        "stt_ms": spread([r_["duration_ms"] for r_ in by_node.get("stt", []) if r_["status"] == "success"]) if by_node.get("stt") else None,
        "evaluation_ms": spread([r_["duration_ms"] for r_ in by_node.get("answer_evaluation", []) if r_["status"] == "success"]) if by_node.get("answer_evaluation") else None,
        "audio_sec_total": round(sum(x["audio_sec"] for x in turns), 1),
        "tokens_by_node": {n: {"calls": len(rows), **{k: sum((r_.get("tokens") or {}).get(k, 0) for r_ in rows) for k in ("prompt_tokens", "completion_tokens")}}
                           for n, rows in by_node.items() if any(r_.get("tokens") for r_ in rows)},
        "nodes": {n: {"calls": len(rows), "failed": sum(r_["status"] != "success" for r_ in rows)} for n, rows in by_node.items()},
    }
    export_rows(s["session_id"])
    (HERE / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "turns"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
