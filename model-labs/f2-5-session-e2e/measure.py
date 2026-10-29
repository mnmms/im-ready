"""F2-5 end-to-end on the server side: resume PDF upload -> session -> question audio -> 10 answers -> end.

Run from the repo root:
  uv run python model-labs/f2-5-session-e2e/measure.py

Needs OPENAI_API_KEY (stands in for LLM_API_KEY / STT_API_KEY / TTS_API_KEY until the MVP), SUPABASE_URL and
SUPABASE_SERVICE_ROLE_KEY in the repo root .env, and the Malgun Gothic font (Windows; RESUME_FONT=<.ttf> for another).
Leaves 1 session, 10 attempts and their run_logs in the dev DB (there is no session delete, API.md 6번).
External calls: 1 resume + 1 posting + 1-2 question + 1 persona LLM calls, 5 tts-1 (one per question), then 10 whisper-1
and 10 evaluation calls. Writes results.json (sizes and times only) and db-rows.json (the session's attempts and run_logs
rows) next to this file. The browser side (recording, upload over the network) is not measured here.
"""
import io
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
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

from app import sessions  # noqa: E402
from app.audio import decode_audio  # noqa: E402
from app.db import get_db  # noqa: E402
from app.main import app  # noqa: E402

H = {"Authorization": "Bearer dev"}
AUDIO_DIR = ROOT / "data/samples/score-delivery-samples/audio"
TEXT = "가상 공고 (F2-5 측정). [주요업무] LLM 기반 추천 기능 개발, RAG 파이프라인 구축 [자격요건] Python, PyTorch 경험 2년 이상"
# Made-up contact details, so the redaction step has something to remove (same idea as model-labs/f1-5-setup-screen-check)
RESUME_LINES = [
    "연락처: 010-1234-5678 | 이메일: dohyun.test@example.com", "생년월일: 1995.03.14 (만 31세)",
    "주소: 서울특별시 가상구 가상로 123", "포트폴리오: https://github.com/fake-user-0000", "",
    "가상 이력서 (F2-5 측정)", "가상회사 AI 엔지니어 2022.03-현재",
    "- RAG 기반 사내 검색 구축: 문서 수집부터 임베딩, 검색 API까지 담당했고 응답 지연을 절반으로 줄였다",
    "- 추천 API 지연 개선: 요청마다 모델을 다시 불러오던 코드를 찾아 한 번만 불러오도록 고쳤다",
    "- 기술: Python, PyTorch, FastAPI, Docker",
]

metrics_ms: list[float] = []
_real = sessions._decode_and_measure


def timed(data, words):
    t = time.perf_counter()
    try:
        return _real(data, words)
    finally:
        metrics_ms.append((time.perf_counter() - t) * 1000)


sessions._decode_and_measure = timed


def make_pdf() -> bytes:
    pdfmetrics.registerFont(TTFont("KR", os.getenv("RESUME_FONT", r"C:\Windows\Fonts\malgun.ttf")))
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = A4[1] - 60
    for line in RESUME_LINES:
        c.setFont("KR", 10)
        c.drawString(50, y, line)
        y -= 15
    c.save()
    return buf.getvalue()


def spread(values):
    return {"median": round(statistics.median(values), 2), "min": round(min(values), 2), "max": round(max(values), 2), "n": len(values)}


def timed_call(fn, *args, **kwargs):
    t = time.perf_counter()
    r = fn(*args, **kwargs)
    return r, time.perf_counter() - t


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

    pdf = make_pdf()
    r, redact_sec = timed_call(c.post, "/resumes/redact", headers=H, files={"file": ("resume.pdf", pdf, "application/pdf")})
    assert r.status_code == 200, r.text
    redacted = r.json()
    print("redact", f"{redact_sec:.2f}s", "removed", sorted(x["type"] for x in redacted["removed"]))

    r, create_sec = timed_call(c.post, "/sessions", headers=H, data={
        "resume_text": redacted["text"], "job": "ai_engineer", "persona": "friendly", "mode": "practice", "job_posting_text": TEXT})
    assert r.status_code == 201, r.text
    s = r.json()
    print("session", s["session_id"], f"{create_sec:.1f}s")

    tts = []
    for q in s["questions"]:
        r, sec = timed_call(c.get, f"/sessions/{s['session_id']}/questions/{q['id']}/audio", headers=H)
        tts.append({"status": r.status_code, "sec": round(sec, 2), "bytes": len(r.content), "chars": len(q["text"])})
        print("tts", tts[-1])

    files = sorted(AUDIO_DIR.glob("*.webm"))
    turns = []
    for i, f in enumerate(files):
        q = s["questions"][i % len(s["questions"])]   # 5 questions x 2 answers each
        data = f.read_bytes()
        samples, rate = decode_audio(data)
        r, sec = timed_call(c.post, f"/sessions/{s['session_id']}/answers", headers=H, data={"question_id": q["id"]},
                            files={"audio": (f.name, data, "audio/webm")})
        body = r.json()
        turn = {"file": f.name, "audio_sec": round(len(samples) / rate, 1), "status": r.status_code, "turn_sec": round(sec, 2),
                "attempt": body.get("attempt"), "words": len((body.get("transcript") or {}).get("words", [])),
                "score": ((body.get("evaluation") or {}).get("competency") or {}).get("score"),
                "error": (body.get("error") or {}).get("code")}
        turns.append(turn)
        print(turn)
    r, end_sec = timed_call(c.post, f"/sessions/{s['session_id']}/end", headers=H, data={"end_reason": "user_stop"})
    print("end", r.status_code, f"{end_sec:.2f}s")

    logs = get_db().table("run_logs").select("*").eq("session_id", s["session_id"]).execute().data
    logs.sort(key=lambda x: x["started_at"])
    by_node = {}
    for row in logs:
        by_node.setdefault(row["node"], []).append(row)

    def ms(node):
        return spread([x["duration_ms"] for x in by_node.get(node, []) if x["status"] == "success"]) if by_node.get(node) else None

    ok = [x for x in turns if x["status"] == 200]
    result = {
        "session_id": s["session_id"], "removed_types": sorted(x["type"] for x in redacted["removed"]),
        "redact_sec": round(redact_sec, 2), "create_sec": round(create_sec, 1), "end_sec": round(end_sec, 2),
        "tts": tts, "tts_sec": spread([x["sec"] for x in tts if x["status"] == 200]) if tts else None,
        "tts_chars_total": sum(x["chars"] for x in tts),
        "turns": turns,
        "turn_sec": spread([x["turn_sec"] for x in ok]) if ok else None,
        "metrics_ms": spread(metrics_ms) if metrics_ms else None,
        "stt_ms": ms("stt"), "evaluation_ms": ms("answer_evaluation"),
        "audio_sec_total": round(sum(x["audio_sec"] for x in turns), 1),
        "tokens_by_node": {n: {"calls": len(rows), **{k: sum((r_.get("tokens") or {}).get(k, 0) for r_ in rows) for k in ("prompt_tokens", "completion_tokens")}}
                           for n, rows in by_node.items() if any(r_.get("tokens") for r_ in rows)},
        "nodes": {n: {"calls": len(rows), "failed": sum(r_["status"] != "success" for r_ in rows)} for n, rows in by_node.items()},
    }
    export_rows(s["session_id"])
    (HERE / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("turns", "tts")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
