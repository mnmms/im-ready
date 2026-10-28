"""Measure tts-1 latency on the 5 mock questions (model-labs/tts-latency/README.md).

  uv run python model-labs/tts-latency/measure.py [--repeat N] [--questions <F1-4 results/questions.json>]

Per question and run: whole-response time (what backend/app/tts.py waits for) and, with a streaming request,
time to the first audio byte and to the last one. Calls alternate between the two ways so neither always goes first.
Without --questions it reads the 5 mock questions; with it, the questions F1-4 model-labs/question-generation/run.py
generated from the fake resumes. Only question texts are sent to OpenAI, and only ids and lengths are printed.
"""
import argparse
import io
import json
import os
import statistics
import sys
import time
from pathlib import Path

import av
from dotenv import load_dotenv
from openai import OpenAI

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
load_dotenv(ROOT / ".env")
from app.sessions import MOCK_QUESTIONS  # noqa: E402
from app.tts import TTS_MODEL, TTS_VOICE  # noqa: E402


def audio_sec(mp3: bytes) -> float:
    with av.open(io.BytesIO(mp3)) as c:
        s = c.streams.audio[0]
        return sum(f.samples for f in c.decode(s)) / s.rate


def whole(client, text):
    t = time.perf_counter()
    mp3 = client.audio.speech.create(model=TTS_MODEL, voice=TTS_VOICE, input=text, response_format="mp3").content
    return {"total": time.perf_counter() - t, "mp3": mp3}


def streamed(client, text):
    t = time.perf_counter()
    first, chunks = None, []
    with client.audio.speech.with_streaming_response.create(
        model=TTS_MODEL, voice=TTS_VOICE, input=text, response_format="mp3",
    ) as res:
        for chunk in res.iter_bytes():
            first = first or time.perf_counter() - t
            chunks.append(chunk)
    return {"first": first, "total": time.perf_counter() - t, "mp3": b"".join(chunks)}


def load_questions(path: str | None) -> list[tuple[str, str]]:
    if not path:
        return [(q.id, q.text) for q in MOCK_QUESTIONS]
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [(f"{name[:9]}:{q['competency_id']}", q["text"]) for name, run in data.items() for q in run["questions"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--questions", help="F1-4 results/questions.json; the mock questions when omitted")
    args = ap.parse_args()
    questions = load_questions(args.questions)
    sys.stdout.reconfigure(encoding="utf-8")
    client = OpenAI(api_key=os.getenv("TTS_API_KEY") or os.getenv("OPENAI_API_KEY"))

    rows = []
    for qid, text in questions:
        for i in range(args.repeat):
            runs = (whole, streamed) if i % 2 == 0 else (streamed, whole)
            r = {f.__name__: f(client, text) for f in runs}
            sec = audio_sec(r["whole"]["mp3"])
            rows.append((qid, len(text), sec, r["whole"]["total"], r["streamed"]["first"], r["streamed"]["total"]))
            print(f"{qid} {len(text)}자 음성 {sec:.2f}s | 전체 {r['whole']['total']:.2f}s | "
                  f"스트리밍 첫 바이트 {r['streamed']['first']:.2f}s, 끝 {r['streamed']['total']:.2f}s")

    print("\n질문 | 글자 | 음성 길이 | 전체 응답 중앙값 (최소~최대) | 스트리밍 첫 바이트 중앙값 (최소~최대)")
    for qid, _ in questions:
        mine = [r for r in rows if r[0] == qid]
        w, f = [r[3] for r in mine], [r[4] for r in mine]
        print(f"{qid} | {mine[0][1]} | {statistics.median(r[2] for r in mine):.2f}s | "
              f"{statistics.median(w):.2f}s ({min(w):.2f}~{max(w):.2f}) | "
              f"{statistics.median(f):.2f}s ({min(f):.2f}~{max(f):.2f})")
    w, f = [r[3] for r in rows], [r[4] for r in rows]
    print(f"전체 {len(rows)}회 | 전체 응답 중앙값 {statistics.median(w):.2f}s, 최대 {max(w):.2f}s | "
          f"첫 바이트 중앙값 {statistics.median(f):.2f}s, 최대 {max(f):.2f}s")


if __name__ == "__main__":
    main()
