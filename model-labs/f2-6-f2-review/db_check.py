"""F2-6: what the real-mode session of real_mode.py left in the dev DB (sessions, questions, attempts, run_logs).

Usage (repo root, needs SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in .env):
  uv run python -I model-labs/f2-6-f2-review/db_check.py [session_id]
Prints counts, filled columns and versions only, never the resume, transcripts or evaluation text.
"""
import json
import sys
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "backend"))
load_dotenv(ROOT / ".env")

from app.db import get_db  # noqa: E402


def main():
    sid = sys.argv[1] if len(sys.argv) > 1 else json.loads((HERE / "real_mode.json").read_text(encoding="utf-8"))["session_id"]
    db = get_db()
    s = db.table("sessions").select("*").eq("id", sid).execute().data[0]
    print("sessions:", {k: s[k] for k in ("mode", "job", "status", "end_reason", "rubric_version", "posting_source")},
          "structured resume/posting:", bool(s["resume_structured"]), bool(s["posting_structured"]),
          "started/ended:", bool(s["started_at"]), bool(s["ended_at"]))

    qs = db.table("questions").select("*").eq("session_id", sid).order("position").execute().data
    comp = {q["id"]: q["competency_id"] for q in qs}
    pos = {q["id"]: q["position"] for q in qs}
    print("questions:", len(qs), [(q["position"], q["competency_id"]) for q in qs])

    attempts = sorted(db.table("attempts").select("*").eq("session_id", sid).execute().data, key=lambda a: pos[a["question_id"]])
    print("attempts:", len(attempts))
    for a in attempts:
        print("  q", pos[a["question_id"]], "attempt", a["attempt_no"], a["mode"],
              "competency matches question:", a["competency_id"] == comp[a["question_id"]],
              "| chars", len(a["transcript_text"] or ""), "words", len(a["transcript_words"] or []),
              "| metrics", sorted((a["metrics"] or {}).keys()), "| evaluation", sorted((a["evaluation"] or {}).keys()),
              "score", a["score"], "|", a["stt_model"], a["llm_model"], a["metrics_module"], a["prompt_version"], a["rubric_version"],
              "| feedback", a["feedback"], "vision", a["vision"])

    logs = db.table("run_logs").select("node,status,attempt_id").eq("session_id", sid).execute().data
    print("run_logs:", len(logs), dict(Counter((r["node"], r["status"]) for r in logs)),
          "with attempt_id:", sum(1 for r in logs if r["attempt_id"]))


if __name__ == "__main__":
    main()
