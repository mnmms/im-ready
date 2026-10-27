"""Analyze one recording uploaded on the recording test page (model-labs/voice-metrics/README.md).

Converts the upload to 16 kHz mono WAV, transcribes it with whisper-1 (word timestamps), computes the 6 voice
metrics with backend/app/metrics.py, and writes the JSON to fill into the page's `recordings` document.

  uv run --with openai python model-labs/voice-metrics/recording-test/analyze.py <upload> <doc.json> <out.json> [--filler-prompt]

<upload>: the downloaded asset. A `wav-base64` upload is base64 text, a `raw` upload is the original file
(converted with ffmpeg). <doc.json>: the recordings document (pauseMinSec, fillers, format).
Needs an OpenAI key in the repo root .env. The recording is sent to OpenAI; use fake answers only.
"""
import argparse
import base64
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
load_dotenv(ROOT / ".env")
from app import metrics  # noqa: E402

FILLER_PROMPT = "음, 어... 그러니까 음, 저는 어, 그 프로젝트에서 음... 리더를 맡았습니다."   # keeps fillers in whisper output


def to_wav(upload: Path, fmt: str, out: Path) -> None:
    if fmt == "wav-base64":
        out.write_bytes(base64.b64decode(upload.read_text(encoding="utf-8").strip()))
    else:
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(upload),
                        "-vn", "-ac", "1", "-ar", "16000", str(out)], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("upload")
    ap.add_argument("doc")
    ap.add_argument("out")
    ap.add_argument("--filler-prompt", action="store_true", help="ask whisper to keep fillers (음, 어)")
    args = ap.parse_args()

    doc = json.loads(Path(args.doc).read_text(encoding="utf-8"))
    doc = doc.get("data", doc)
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "answer.wav"
        to_wav(Path(args.upload), doc.get("format", "raw"), wav)

        key = os.getenv("STT_API_KEY") or os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")
        buf = io.BytesIO(wav.read_bytes())
        buf.name = "answer.wav"
        extra = {"prompt": FILLER_PROMPT} if args.filler_prompt else {}
        tr = OpenAI(api_key=key).audio.transcriptions.create(
            model="whisper-1", file=buf, language="ko", response_format="verbose_json",
            timestamp_granularities=["word"], **extra)
        words = [{"word": w.word, "start": w.start, "end": w.end} for w in (tr.words or [])]

        metrics.PAUSE_MIN_SEC = float(doc.get("pauseMinSec") or metrics.PAUSE_MIN_SEC)
        metrics.FILLER_WORDS = set(doc.get("fillers") or metrics.FILLER_WORDS)
        result = metrics.compute_metrics(words, audio=wav)
        if words and words[-1]["end"] > words[0]["start"]:
            syllables = sum(len(w["word"].strip()) for w in words)
            result["syllables_per_min"] = round(syllables / (words[-1]["end"] - words[0]["start"]) * 60)

    out = {"status": "done", "result": result, "transcript": tr.text, "metricsVersion": metrics.METRICS_VERSION,
           "sttPrompt": bool(args.filler_prompt)}
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
