"""F2-6: one real-mode session over HTTP against a running backend, with the error paths of the answer API.

Start the backend first (repo root, OPENAI_API_KEY also serves as LLM/STT/TTS key until the MVP):
  uv run uvicorn app.main:app --app-dir backend --env-file .env --port 8000
then:
  uv run python -I model-labs/f2-6-f2-review/real_mode.py [base_url]

Unlike F2-5 (FastAPI TestClient inside one process) this goes through a real HTTP server, so each answer time covers
the multipart upload as the browser sends it after the recording stops. The browser recording and network to a
deployed server are still not included.
Steps: real-mode session -> 5 question audios -> answers to questions 1-4 -> a silent recording to question 5
(expects 422 EMPTY_SPEECH and no attempt used) -> a real answer to question 5 -> a second answer to question 1
(expects 409 ATTEMPT_LIMIT_EXCEEDED, real mode allows one) -> end -> an answer after the end (expects 409 SESSION_ENDED).
External calls: about 4 LLM (session), 5 tts-1, 6 whisper-1, 5 evaluation. Leaves 1 session and 5 attempts in the dev DB.
Writes real_mode.json (times, statuses and counts; no transcripts).
"""
import io
import json
import statistics
import sys
import time
from fractions import Fraction
from pathlib import Path

import av
import httpx

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
AUDIO_DIR = ROOT / "data/samples/score-delivery-samples/audio"
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
H = {"Authorization": "Bearer dev"}
# one recording per question, different delivery styles (virtual answers, data/samples/score-delivery-samples)
ANSWERS = ["tts-ps-normal.webm", "tts-cm-normal.webm", "tts-ps-pause.webm", "tts-cm-slow.webm", "tts-ps-filler.webm"]
RESUME = ("가상 이력서 (F2-6 검수). 가상회사 AI 엔지니어 2022.03-현재. RAG 기반 사내 검색 구축: 문서 수집부터 임베딩, "
          "검색 API까지 담당했고 응답 지연을 절반으로 줄였다. 추천 API 지연 개선: 요청마다 모델을 다시 불러오던 코드를 고쳤다.")
POSTING = "가상 공고 (F2-6 검수). [주요업무] LLM 기반 추천 기능 개발, RAG 파이프라인 구축 [자격요건] Python, PyTorch 경험 2년 이상"


def silent_webm(seconds=6.0, rate=48000) -> bytes:
    """An opus/webm recording of digital silence, like a mic that picked up nothing."""
    buf = io.BytesIO()
    with av.open(buf, "w", format="webm") as out:
        stream = out.add_stream("libopus", rate=rate)
        stream.layout = "mono"
        frame_len = 960
        for i in range(int(seconds * rate / frame_len)):
            frame = av.AudioFrame(format="s16", layout="mono", samples=frame_len)
            frame.planes[0].update(bytes(frame_len * 2))
            frame.sample_rate = rate
            frame.pts = i * frame_len
            frame.time_base = Fraction(1, rate)
            for packet in stream.encode(frame):
                out.mux(packet)
        for packet in stream.encode(None):
            out.mux(packet)
    return buf.getvalue()


def timed(fn, *args, **kwargs):
    t = time.perf_counter()
    r = fn(*args, **kwargs)
    return r, round(time.perf_counter() - t, 2)


def answer(c, sid, qid, name, data):
    r, sec = timed(c.post, f"/sessions/{sid}/answers", headers=H, data={"question_id": qid},
                   files={"audio": (name, data, "audio/webm")})
    body = r.json()
    return {
        "file": name, "status": r.status_code, "sec": sec, "upload_bytes": len(data),
        "attempt": body.get("attempt"), "error": (body.get("error") or {}).get("code"),
        "words": len((body.get("transcript") or {}).get("words") or []),
        "has_metrics": body.get("metrics") is not None, "has_evaluation": body.get("evaluation") is not None,
        "feedback_is_null": body.get("feedback") is None,   # real mode gives no instant feedback (API.md 3번)
    }


def main():
    out = {"base": BASE, "steps": []}
    step = lambda name, **kw: (out["steps"].append({"step": name, **kw}), print(name, kw))
    with httpx.Client(base_url=BASE, timeout=120) as c:
        r, sec = timed(c.post, "/sessions", headers=H, data={
            "resume_text": RESUME, "job": "ai_engineer", "persona": "friendly", "mode": "real", "job_posting_text": POSTING})
        assert r.status_code == 201, r.text
        s = r.json()
        sid, qs = s["session_id"], s["questions"]
        out["session_id"] = sid
        step("create_session", status=r.status_code, sec=sec, questions=len(qs), mode=s.get("mode"))

        for i, q in enumerate(qs, 1):
            r, sec = timed(c.get, f"/sessions/{sid}/questions/{q['id']}/audio", headers=H)
            step("question_audio", position=i, status=r.status_code, sec=sec, bytes=len(r.content),
                 content_type=r.headers.get("content-type"))

        turns = []
        for i, (q, name) in enumerate(zip(qs[:4], ANSWERS[:4]), 1):
            turns.append(answer(c, sid, q["id"], name, (AUDIO_DIR / name).read_bytes()))
            step("answer", position=i, **turns[-1])

        silent = answer(c, sid, qs[4]["id"], "silent.webm", silent_webm())
        step("silent_answer", position=5, **silent)

        turns.append(answer(c, sid, qs[4]["id"], ANSWERS[4], (AUDIO_DIR / ANSWERS[4]).read_bytes()))
        step("answer", position=5, **turns[-1])

        again = answer(c, sid, qs[0]["id"], ANSWERS[0], (AUDIO_DIR / ANSWERS[0]).read_bytes())
        step("second_answer_same_question", position=1, **again)

        r, sec = timed(c.post, f"/sessions/{sid}/end", headers=H, data={"end_reason": "user_stop"})
        step("end", status=r.status_code, sec=sec, session_status=r.json().get("status"))

        after = answer(c, sid, qs[1]["id"], ANSWERS[1], (AUDIO_DIR / ANSWERS[1]).read_bytes())
        step("answer_after_end", position=2, **after)

    ok = [t for t in turns if t["status"] == 200]
    out["answer_sec"] = {"median": statistics.median(t["sec"] for t in ok), "min": min(t["sec"] for t in ok),
                         "max": max(t["sec"] for t in ok), "n": len(ok)} if ok else None
    out["checks"] = {
        "five_answers_saved": len(ok) == 5 and [t["attempt"] for t in ok] == [1] * 5,
        "all_within_10s": bool(ok) and max(t["sec"] for t in ok) <= 10,
        "word_times_in_every_answer": all(t["words"] > 0 for t in ok),
        "real_mode_feedback_null": all(t["feedback_is_null"] for t in ok),
        "silent_is_422_empty_speech": (silent["status"], silent["error"]) == (422, "EMPTY_SPEECH"),
        "silent_did_not_use_the_attempt": turns[-1]["status"] == 200 and turns[-1]["attempt"] == 1,
        "second_answer_is_409_limit": (again["status"], again["error"]) == (409, "ATTEMPT_LIMIT_EXCEEDED"),
        "after_end_is_409_session_ended": (after["status"], after["error"]) == (409, "SESSION_ENDED"),
    }
    (HERE / "real_mode.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out["checks"], indent=2), "\nanswer_sec", out["answer_sec"])


if __name__ == "__main__":
    main()
