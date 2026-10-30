"""F4-1: one practice-mode session over HTTP against a running backend, then what it left in the dev DB.

Start the backend first (repo root):
  uv run uvicorn app.main:app --app-dir backend --env-file .env --port 8000
then:
  uv run --env-file .env python -I model-labs/practice-feedback/e2e.py [base_url]

Steps: practice session (friendly) -> question 1 answered with the 3-point recording (tts-ps-normal) -> report ->
question 1 again with the 5-point answer of the same question (ai-ps-5, read by tts-1 here) -> report (remade, 2
attempts) -> report again (read from the DB) -> question 2 once (tts-cm-normal) -> report of an unanswered question
(expects 409 NO_ATTEMPTS) -> end -> report after the end (expects 200 from the DB).
Like F2-6 each answer time covers the multipart upload through the real HTTP server; the browser recording and the
network to a deployed server are not included.
External calls: about 4 LLM (session), 1 tts-1 (the 5-point recording), 3 whisper-1, 3 evaluation, 3 feedback + 3
persona, 2 report. Leaves 1 session, 3 attempts and 1 question report in the dev DB.
Writes results/e2e.json (statuses, times, the feedback and report of these fake answers; no resume text).
"""
import json
import os
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

import httpx
from openai import OpenAI

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.db import get_db  # noqa: E402

AUDIO_DIR = ROOT / "data/samples/score-delivery-samples/audio"
ANSWERS = {a["id"]: a for a in json.loads((ROOT / "data/samples/score-delivery-samples/answers.json").read_text(encoding="utf-8"))}
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
H = {"Authorization": "Bearer dev"}
RESUME = ("가상 이력서 (F4-1 실측). 가상회사 AI 엔지니어 2022.03-현재. 추천 API 지연 개선: 요청마다 모델을 다시 불러오던 코드를 "
          "고쳐 p95 지연을 줄였다. 고객 문의 분류 모델: KoELECTRA로 macro F1을 올렸다. 분석 결과를 기획팀에 전달했다.")
POSTING = "가상 공고 (F4-1 실측). [주요업무] 추천 모델 서빙과 성능 개선, 기획팀과 협업 [자격요건] Python, PyTorch 경험 2년 이상"


def timed(fn, *args, **kwargs):
    t = time.perf_counter()
    r = fn(*args, **kwargs)
    return r, round(time.perf_counter() - t, 2)


def answer(c, sid, qid, name, data, mime):
    r, sec = timed(c.post, f"/sessions/{sid}/answers", headers=H, data={"question_id": qid}, files={"audio": (name, data, mime)})
    body = r.json()
    ev = (body.get("evaluation") or {}).get("competency") or {}
    return {"file": name, "status": r.status_code, "sec": sec, "attempt": body.get("attempt"),
            "error": (body.get("error") or {}).get("code"), "score": ev.get("score"),
            "star": (body.get("evaluation") or {}).get("star"), "feedback": body.get("feedback"),
            "evaluation": body.get("evaluation")}


def report(c, sid, qid):
    r, sec = timed(c.get, f"/sessions/{sid}/questions/{qid}/report", headers=H)
    body = r.json()
    return {"status": r.status_code, "sec": sec, "error": (body.get("error") or {}).get("code"),
            "body": body if r.status_code == 200 else None}


def db_check(sid):
    """Counts and filled fields only; never the resume or transcripts."""
    db = get_db()
    attempts = db.table("attempts").select("id,question_id,attempt_no,mode,score,feedback,weakness_tags").eq("session_id", sid).execute().data
    reports = db.table("reports").select("type,question_id,llm_model,prompt_version,content").eq("session_id", sid).execute().data
    logs = db.table("run_logs").select("node,status,attempt_id,prompt_version").eq("session_id", sid).execute().data
    return {
        "attempts": [{"attempt_no": a["attempt_no"], "mode": a["mode"], "score": a["score"],
                      "feedback_keys": sorted((a["feedback"] or {}).keys()),
                      "weakness_tags": a["weakness_tags"]} for a in attempts],
        "reports": [{"type": r["type"], "llm_model": r["llm_model"], "prompt_version": r["prompt_version"],
                     "attempts_count": r["content"].get("attempts_count")} for r in reports],
        "run_logs": {f"{n}/{s}": k for (n, s), k in Counter((r["node"], r["status"]) for r in logs).items()},
        "run_logs_prompt_versions": sorted({f"{r['node']}={r['prompt_version']}" for r in logs if r["prompt_version"]}),
        "feedback_logs_linked": all(r["attempt_id"] for r in logs if r["node"] in ("answer_feedback", "feedback_persona")),
    }


def main():
    out = {"base": BASE, "steps": []}
    step = lambda name, **kw: (out["steps"].append({"step": name, **kw}), print(name, {k: v for k, v in kw.items() if k not in ("feedback", "body")}))  # noqa: E731
    five = OpenAI(api_key=os.getenv("OPENAI_API_KEY")).audio.speech.create(
        model="tts-1", voice="alloy", input=ANSWERS["ai-ps-5"]["transcript"]).content
    with httpx.Client(base_url=BASE, timeout=180) as c:
        r, sec = timed(c.post, "/sessions", headers=H, data={
            "resume_text": RESUME, "job": "ai_engineer", "persona": "friendly", "mode": "practice", "job_posting_text": POSTING})
        assert r.status_code == 201, r.text
        s = r.json()
        sid, qs = s["session_id"], s["questions"]
        out["session_id"] = sid
        step("create_session", status=r.status_code, sec=sec, questions=len(qs), first_competency=qs[0]["competency_id"])

        turns = [answer(c, sid, qs[0]["id"], "tts-ps-normal.webm", (AUDIO_DIR / "tts-ps-normal.webm").read_bytes(), "audio/webm")]
        step("answer_q1_attempt1", **turns[-1])
        step("report_after_1", **report(c, sid, qs[0]["id"]))
        turns.append(answer(c, sid, qs[0]["id"], "ai-ps-5.mp3", five, "audio/mpeg"))
        step("answer_q1_attempt2", **turns[-1])
        step("report_after_2", **report(c, sid, qs[0]["id"]))
        step("report_again", **report(c, sid, qs[0]["id"]))
        turns.append(answer(c, sid, qs[1]["id"], "tts-cm-normal.webm", (AUDIO_DIR / "tts-cm-normal.webm").read_bytes(), "audio/webm"))
        step("answer_q2_attempt1", **turns[-1])
        step("report_unanswered_q3", **report(c, sid, qs[2]["id"]))
        r, sec = timed(c.post, f"/sessions/{sid}/end", headers=H, data={"end_reason": "user_stop"})
        step("end", status=r.status_code, sec=sec)
        step("report_after_end", **report(c, sid, qs[0]["id"]))

    by = {s["step"]: s for s in out["steps"]}
    ok = [t for t in turns if t["status"] == 200]
    out["answer_sec"] = {"median": statistics.median(t["sec"] for t in ok), "min": min(t["sec"] for t in ok),
                         "max": max(t["sec"] for t in ok), "n": len(ok)}
    out["db"] = db_check(sid)
    rep2 = by["report_after_2"]["body"] or {}
    out["checks"] = {
        "three_answers_200": len(ok) == 3,
        "feedback_in_every_practice_answer": all(t["feedback"] and t["feedback"]["guide"] for t in ok),
        "first_attempt_has_no_previous": ok[0]["feedback"]["previous_attempt"] is None,
        "retry_has_previous_attempt_1": (ok[1]["feedback"]["previous_attempt"] or {}).get("attempt") == 1,
        "retry_previous_score_is_stored_first_score": (ok[1]["feedback"]["previous_attempt"] or {}).get("score") == ok[0]["score"],
        "report_made_with_1_then_2_attempts": ((by["report_after_1"]["body"] or {}).get("attempts_count"), rep2.get("attempts_count")) == (1, 2),
        "report_again_same_content": by["report_again"]["body"] == by["report_after_2"]["body"],
        "unanswered_report_409": (by["report_unanswered_q3"]["status"], by["report_unanswered_q3"]["error"]) == (409, "NO_ATTEMPTS"),
        "report_after_end_200": by["report_after_end"]["status"] == 200,
        "one_report_row_with_2_attempts": [r["attempts_count"] for r in out["db"]["reports"]] == [2],
        "feedback_stored_in_attempts": all(a["feedback_keys"] for a in out["db"]["attempts"]),
        "feedback_logs_linked_to_attempts": out["db"]["feedback_logs_linked"],
        "answers_within_15s": max(t["sec"] for t in ok) <= 15,
        "weakness_tagging_ran_for_every_answer": out["db"]["run_logs"].get("weakness_tagging/success") == 3,
        "tags_not_in_the_answer_response": all("weakness_tags" not in (t.get("evaluation") or {}) for t in turns),
    }
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "e2e.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out["checks"], indent=1), "\nanswer_sec", out["answer_sec"], "\ndb", json.dumps(out["db"], ensure_ascii=False))


if __name__ == "__main__":
    main()
