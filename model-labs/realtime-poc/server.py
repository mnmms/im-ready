"""Throwaway PoC: practice-mode loop (TTS question -> record -> STT -> LLM feedback) over one WebSocket.

Measures per-stage latency. Not part of backend/. Run with run.ps1 / see README.md.
"""
import io
import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from openai import AsyncOpenAI

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# Any of the per-stage keys may be empty for a quick test; fall back to one shared key.
KEY = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")
llm = AsyncOpenAI(api_key=os.getenv("LLM_API_KEY") or KEY)
stt = AsyncOpenAI(api_key=os.getenv("STT_API_KEY") or KEY)
tts = AsyncOpenAI(api_key=os.getenv("TTS_API_KEY") or KEY)

LLM_MODEL = os.getenv("LLM_MODEL") or "gpt-4o-mini"
STT_MODEL = os.getenv("POC_STT_MODEL", "whisper-1")
TTS_MODEL = os.getenv("POC_TTS_MODEL", "tts-1")
TTS_VOICE = os.getenv("POC_TTS_VOICE", "alloy")

# Fake data only.
QUESTIONS = [
    "가상 프로젝트에서 장애 원인을 찾아 해결했던 경험을 말씀해 주세요.",
    "팀원과 의견이 달랐을 때 어떻게 조율했는지 경험을 말씀해 주세요.",
]

SYSTEM_PROMPT = (
    "너는 경험면접 코치다. 답변을 STAR(상황·과제·행동·결과) 관점으로 평가한다. "
    "강점 1~2개, 보완점 1~2개, 다시 말하기 가이드 1문장을 한국어로 간결하게 쓴다."
)

app = FastAPI()
app.mount("/static", StaticFiles(directory=Path(__file__).parent), name="static")  # serves vision.js
HTML = (Path(__file__).parent / "index.html").read_text(encoding="utf-8")


@app.get("/")
async def index():
    return HTMLResponse(HTML)


@app.get("/vision")
async def vision():
    # Webcam gaze / head movement check; runs fully in the browser, no server work.
    return HTMLResponse((Path(__file__).parent / "vision.html").read_text(encoding="utf-8"))


def ms(start: float) -> int:
    return round((time.perf_counter() - start) * 1000)


# One JSON file (+ the answer audio) per answer, all in one folder, so runs accumulate for later model comparison.
# Log JSON is committed after personal info is checked; the answer audio stays local (gitignored), as the service keeps no raw audio.
LOG_DIR = Path(__file__).parent / "logs"


def save_record(rec: dict):
    LOG_DIR.mkdir(exist_ok=True)
    (LOG_DIR / f"{rec['id']}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")


async def send_question(ws: WebSocket, idx: int) -> dict:
    t = time.perf_counter()
    audio = await tts.audio.speech.create(model=TTS_MODEL, voice=TTS_VOICE, input=QUESTIONS[idx], response_format="mp3")
    data = audio.content
    info = {"ms": ms(t), "chars": len(QUESTIONS[idx]), "audio_bytes": len(data)}
    await ws.send_json({"type": "question", "index": idx, "text": QUESTIONS[idx], "tts_ms": info["ms"]})
    await ws.send_bytes(data)
    return info


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    idx = 0
    records = {}   # answer id -> record, so later client messages (client metrics, rating) update the same file
    try:
        tts_info = await send_question(ws, idx)
        while True:
            msg = await ws.receive()
            if msg.get("bytes") is not None:
                audio_bytes = msg["bytes"]
                t_all = time.perf_counter()
                rec_id = time.strftime("%Y%m%d-%H%M%S") + f"_q{idx + 1}"
                LOG_DIR.mkdir(exist_ok=True)
                (LOG_DIR / f"{rec_id}.webm").write_bytes(audio_bytes)

                t = time.perf_counter()
                buf = io.BytesIO(audio_bytes)
                buf.name = "answer.webm"
                tr = await stt.audio.transcriptions.create(
                    model=STT_MODEL, file=buf, language="ko",
                    response_format="verbose_json", timestamp_granularities=["word"],
                )
                stt_ms = ms(t)
                text = tr.text
                words = getattr(tr, "words", None) or []
                dur = (words[-1].end - words[0].start) if words else 0
                wpm = round(len(words) / dur * 60) if dur > 0 else None
                await ws.send_json({"type": "transcript", "text": text, "stt_ms": stt_ms, "speech_rate_wpm": wpm})

                t = time.perf_counter()
                first_token_ms = None
                feedback = ""
                usage = None
                stream = await llm.chat.completions.create(
                    model=LLM_MODEL, stream=True,
                    stream_options={"include_usage": True},   # without this, streamed responses carry no token usage
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": f"질문: {QUESTIONS[idx]}\n답변: {text}"},
                    ],
                )
                async for chunk in stream:
                    if chunk.usage:   # arrives on the final chunk, which has empty choices
                        details = chunk.usage.prompt_tokens_details
                        usage = {
                            "prompt_tokens": chunk.usage.prompt_tokens,
                            "completion_tokens": chunk.usage.completion_tokens,
                            "total_tokens": chunk.usage.total_tokens,
                            "cached_tokens": getattr(details, "cached_tokens", None),
                        }
                    delta = chunk.choices[0].delta.content if chunk.choices else None
                    if delta:
                        if first_token_ms is None:
                            first_token_ms = ms(t)
                        feedback += delta
                        await ws.send_json({"type": "feedback_delta", "text": delta})
                llm_total_ms, pipeline_ms = ms(t), ms(t_all)  # pipeline: upload received -> feedback finished
                records[rec_id] = {
                    "id": rec_id,
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "question": {"index": idx + 1, "text": QUESTIONS[idx]},
                    "models": {"llm": LLM_MODEL, "stt": STT_MODEL, "tts": TTS_MODEL, "tts_voice": TTS_VOICE},
                    "tts": tts_info,
                    "audio": {"file": f"{rec_id}.webm", "bytes": len(audio_bytes)},
                    # whisper-1 is billed by audio minutes, not tokens, so audio_seconds is the usage figure for STT
                    "stt": {"ms": stt_ms, "text": text, "word_count": len(words), "speech_rate_wpm": wpm,
                            "audio_seconds": getattr(tr, "duration", None)},
                    "llm": {"first_token_ms": first_token_ms, "total_ms": llm_total_ms, "usage": usage,
                            "system_prompt": SYSTEM_PROMPT, "feedback": feedback},
                    "server_pipeline_ms": pipeline_ms,
                    "client": None,   # filled by the browser after feedback_done (client_metrics)
                    "rating": None,   # filled by the user (rating)
                }
                save_record(records[rec_id])
                await ws.send_json({
                    "type": "feedback_done", "id": rec_id,
                    "llm_first_token_ms": first_token_ms, "llm_total_ms": llm_total_ms,
                    "pipeline_ms": pipeline_ms,
                })
            elif msg.get("text") is not None:
                data = json.loads(msg["text"])
                if data["type"] == "ping":  # websocket round-trip check
                    await ws.send_json({"type": "pong", "t": data["t"]})
                elif data["type"] == "next":
                    idx = (idx + 1) % len(QUESTIONS)
                    tts_info = await send_question(ws, idx)
                elif data["type"] in ("client_metrics", "rating") and data.get("id") in records:
                    rec = records[data["id"]]
                    rec["client" if data["type"] == "client_metrics" else "rating"] = data["payload"]
                    save_record(rec)
            elif msg["type"] == "websocket.disconnect":
                break
    except WebSocketDisconnect:
        pass
    except Exception as e:  # surface provider errors in the page
        await ws.send_json({"type": "error", "message": f"{type(e).__name__}: {e}"})
