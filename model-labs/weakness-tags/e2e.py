"""Weakness tags end-to-end against the real APIs and the dev Supabase: session -> answers -> end, then every stored row
is checked against what the API returned. Only fake data is written.

Run from the repo root:
  uv run --env-file <path to .env> python model-labs/weakness-tags/e2e.py

Needs OPENAI_API_KEY, SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY. Leaves 3 sessions, 9 attempts and their run_logs in the
dev DB (there is no session delete, API.md 6번). Scenarios: practice (5 questions, 1 retry), a failing tag call (bad
model name, the attempt must still be saved), real mode (1 answer), data_scientist (1 answer). Prints counts and ids,
never transcripts.
Writes e2e-rows.json (the stored rows) next to this file; exit code 1 if any check failed.
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "backend"))
for name in ("LLM_API_KEY", "STT_API_KEY", "TTS_API_KEY"):
    os.environ.setdefault(name, os.environ["OPENAI_API_KEY"])

from fastapi.testclient import TestClient  # noqa: E402

from app import evaluation, rubric  # noqa: E402
from app.db import get_db  # noqa: E402
from app.llm_config import PROMPT_VERSION  # noqa: E402
from app.main import app  # noqa: E402

H = {"Authorization": "Bearer dev"}
AUDIO = sorted((ROOT / "data/samples/score-delivery-samples/audio").glob("*.webm"))
RESUME = "가상 이력서 (F3-1 후속 e2e). 가상회사 AI 엔지니어 2022.03-현재, 추천 API 지연 개선, RAG 기반 사내 검색 구축, Python, PyTorch"
POSTING = "가상 공고 (F3-1 후속 e2e). [주요업무] LLM 기반 추천 기능 개발 [자격요건] Python, PyTorch 경험 2년 이상"

failures: list[str] = []


def check(name: str, ok: bool, detail: object = "") -> None:
    print(f"{'PASS' if ok else 'FAIL'}  {name} {detail if not ok else ''}")
    if not ok:
        failures.append(name)


def start(c: TestClient, mode: str, job: str = "ai_engineer") -> dict:
    r = c.post("/sessions", headers=H, data={"resume_text": RESUME, "job": job, "persona": "friendly", "mode": mode,
                                             "job_posting_text": POSTING})
    assert r.status_code == 201, r.text
    return r.json()


def answer(c: TestClient, s: dict, q: dict, f: Path) -> dict:
    r = c.post(f"/sessions/{s['session_id']}/answers", headers=H, data={"question_id": q["id"]},
               files={"audio": (f.name, f.read_bytes(), "audio/webm")})
    assert r.status_code == 200, r.text
    return r.json()


def end(c: TestClient, s: dict) -> None:
    r = c.post(f"/sessions/{s['session_id']}/end", headers=H, data={"end_reason": "user_stop"})
    assert r.status_code == 200, r.text


def verify(sid: str, responses: list[dict], tagging_status: str, checked_elsewhere: int = 0) -> dict:
    """checked_elsewhere: attempts of this session that are not in responses (the failing tag call has its own checks)."""
    db = get_db()
    attempts = db.table("attempts").select("*").eq("session_id", sid).execute().data
    logs = db.table("run_logs").select("*").eq("session_id", sid).execute().data
    known = {t["id"]: t["competency_id"] for t in db.table("weakness_tags").select("id,competency_id").execute().data}
    check("attempts 행 수 = 응답 수", len(attempts) == len(responses) + checked_elsewhere, (len(attempts), len(responses)))
    for res in responses:
        a = next(x for x in attempts if x["id"] == res["answer_id"])
        n = f"answer {res['answer_id'][:8]}"
        check(f"{n} 전사·지표·평가·점수가 응답과 같다",
              (a["transcript_text"], a["metrics"], a["evaluation"], a["score"]) ==
              (res["transcript"]["text"], res["metrics"], res["evaluation"], res["evaluation"]["competency"]["score"]))
        check(f"{n} 버전 기록", (a["prompt_version"], a["rubric_version"], a["llm_model"]) ==
              (PROMPT_VERSION, rubric.version("ai_engineer"), evaluation.llm_model()),
              (a["prompt_version"], a["rubric_version"], a["llm_model"]))
        check(f"{n} 태그가 표준 목록의 그 역량 id다", all(known.get(t) == a["competency_id"] for t in a["weakness_tags"]),
              a["weakness_tags"])
        linked = [x for x in logs if x["attempt_id"] == a["id"]]
        check(f"{n} run_logs 3노드가 attempt에 연결됐다", sorted(x["node"] for x in linked) ==
              ["answer_evaluation", "stt", "weakness_tagging"], [x["node"] for x in linked])
        tag = next((x for x in linked if x["node"] == "weakness_tagging"), None)
        if tag:
            check(f"{n} 태그 노드 상태·모델·버전", (tag["status"], tag["model"], tag["prompt_version"]) ==
                  (tagging_status, evaluation.WEAKNESS_MODEL, PROMPT_VERSION),
                  (tag["status"], tag["model"], tag["prompt_version"]))
            if tagging_status == "success":
                check(f"{n} 로그의 태그 = attempts의 태그", tag["output_summary"]["weakness_tags"] == a["weakness_tags"])
                check(f"{n} 토큰 기록", bool((tag["tokens"] or {}).get("input_tokens")), tag["tokens"])
            else:
                check(f"{n} 실패 사유 기록, 태그 빈 배열", bool(tag["error"]) and a["weakness_tags"] == [], tag["error"])
            check(f"{n} 로그에 전사가 없다", a["transcript_text"] not in json.dumps(tag, ensure_ascii=False))
    return {"attempts": attempts, "run_logs": logs}


def main() -> None:
    c = TestClient(app)
    out = {}

    print("\n# 연습 모드: 질문 5개 + 다시 말하기 1회")
    s = start(c, "practice")
    qs = s["questions"]
    responses = [answer(c, s, q, AUDIO[i]) for i, q in enumerate(qs)]
    responses.append(answer(c, s, qs[0], AUDIO[5]))
    check("다시 말하기가 attempt 2", responses[-1]["attempt"] == 2, responses[-1]["attempt"])
    check("API 응답에 태그가 없다 (API.md 그대로)", all("weakness_tags" not in r["evaluation"] and "weakness_tags" not in r
                                                       for r in responses))

    print("\n# 태그 호출 실패: 잘못된 모델 이름")
    real_model = evaluation.WEAKNESS_MODEL
    evaluation.WEAKNESS_MODEL = "gpt-not-a-model"
    failed = answer(c, s, qs[1], AUDIO[6])
    evaluation.WEAKNESS_MODEL = real_model
    db = get_db()
    row = db.table("attempts").select("weakness_tags,score").eq("id", failed["answer_id"]).execute().data[0]
    logs = db.table("run_logs").select("status,error,model").eq("attempt_id", failed["answer_id"]).eq("node", "weakness_tagging").execute().data
    check("실패해도 답변이 저장된다", row["score"] == failed["evaluation"]["competency"]["score"] and row["weakness_tags"] == [], row)
    check("실패가 run_logs에 남는다", len(logs) == 1 and logs[0]["status"] == "failed" and bool(logs[0]["error"]), logs)
    end(c, s)
    out["practice"] = verify(s["session_id"], responses, "success", checked_elsewhere=1)

    print("\n# 실전 모드: 답변 1개")
    real = start(c, "real")
    real_res = [answer(c, real, real["questions"][0], AUDIO[7])]
    end(c, real)
    out["real"] = verify(real["session_id"], real_res, "success")
    check("실전 attempt의 mode", out["real"]["attempts"][0]["mode"] == "real")

    print("\n# 데이터 사이언티스트: 답변 1개")
    ds = start(c, "practice", "data_scientist")
    ds_res = [answer(c, ds, ds["questions"][0], AUDIO[8])]
    end(c, ds)
    out["data_scientist"] = verify(ds["session_id"], ds_res, "success")

    print("\n# 표준 목록과 추이 조회")
    tags = db.table("weakness_tags").select("*").execute().data
    want = {w["id"]: (c_["id"], w["label"]) for job in rubric.JOBS for c_ in rubric.load(job)["competencies"] for w in c_["weaknesses"]}
    check("weakness_tags에 두 직무 40개가 라벨과 함께 있다",
          all((t["competency_id"], t["label"]) == want[t["id"]] for t in tags if t["id"] in want)
          and want.keys() <= {t["id"] for t in tags}, len(tags))
    tagged = next((a for a in out["practice"]["attempts"] if a["weakness_tags"]), None)
    check("태그가 붙은 attempt가 있다", tagged is not None)
    if tagged:
        hits = db.table("attempts").select("id").eq("user_id", tagged["user_id"]).contains(
            "weakness_tags", [tagged["weakness_tags"][0]]).execute().data
        check("태그로 attempts를 찾을 수 있다 (반복 약점 조회)", tagged["id"] in {h["id"] for h in hits}, len(hits))

    (HERE / "e2e-rows.json").write_text(json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"\n세션 {s['session_id']} {real['session_id']} {ds['session_id']}  실패 {len(failures)}개 {failures}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
