"""Compare whisper-1 filler prompts on fake-answer recordings (model-labs/stt-filler-prompt/README.md).

  uv run python model-labs/stt-filler-prompt/compare.py "<label>=<audio file>=<fillers spoken>" ... [--repeat N]

Prints, per recording and prompt: fillers left in the transcript, words outside the script, and segment scores
(no_speech_prob, avg_logprob) used for the invented-text filter. The recordings are sent to OpenAI: fake scripts only.
"""
import argparse
import io
import os
import re
import sys
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
load_dotenv(ROOT / ".env")
from app.stt import FILLER_PROMPT, STT_MODEL  # noqa: E402

PROMPTS = {
    "P0": None,
    "P1": "음... 어, 음, 어... 음.",
    "P2": FILLER_PROMPT,
    "P3": "음, 그러니까 어... 제가 음, 말씀드리면 어, 그렇습니다.",
    "P4": "음, 그러니까 어... 아, 제가 음, 말씀드리면 어, 그렇습니다.",
}
FILLERS = {"음", "어", "아", "으", "엄", "흠"}
SCRIPT = set("저는 지난 프로젝트에서 데이터 파이프라인을 맡았습니다 처음에는 장애가 자주 났는데요 그래서 로그를 하나씩 "
             "분석해서 원인을 찾았습니다 결과적으로 절반으로 줄었습니다".split())


def norm(word: str) -> str:
    """'음...' -> '음', '어어' -> '어' (same rule as the voice metrics)."""
    return re.sub(r"(.)\1+", r"\1", re.sub(r"[\s.,!?…~\"'()\[\]-]+", "", word))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("recordings", nargs="+", help='"<label>=<audio file>=<fillers spoken>"')
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--prompts", default=",".join(PROMPTS))
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    client = OpenAI(api_key=os.getenv("STT_API_KEY") or os.getenv("OPENAI_API_KEY"))

    for spec in args.recordings:
        label, path, truth = spec.rsplit("=", 2)
        audio = Path(path).read_bytes()
        print(f"\n===== {label} (습관어 정답 {truth}개) =====")
        for name in args.prompts.split(","):
            for _ in range(args.repeat):
                buf = io.BytesIO(audio)
                buf.name = Path(path).name
                extra = {"prompt": PROMPTS[name]} if PROMPTS[name] else {}
                tr = client.audio.transcriptions.create(
                    model=STT_MODEL, file=buf, language="ko", response_format="verbose_json",
                    timestamp_granularities=["word", "segment"], **extra)
                words = [norm(w.word) for w in tr.words or []]
                found = Counter(w for w in words if w in FILLERS)
                extra_words = [w for w in words if w not in FILLERS and w not in SCRIPT]
                scores = ", ".join(f"{s.no_speech_prob:.2f}/{s.avg_logprob:.2f}" for s in tr.segments or [])
                print(f"[{name}] 습관어 {sum(found.values())} {dict(found)}  대본 밖 {extra_words or '-'}  "
                      f"구간 no_speech/logprob {scores or '-'}")
                print(f"     {tr.text}")


if __name__ == "__main__":
    main()
