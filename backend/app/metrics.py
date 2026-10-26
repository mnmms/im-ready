"""Voice metrics (F3-3), computed from STT word timestamps.

Input is the `transcript.words` list from API.md: [{"word": str, "start": float, "end": float}, ...] in seconds.
Output matches the `metrics` fields of API.md. volume, tone and tremor need the audio signal and their
fields are still undecided, so they are None for now.

The numbers here are proposals, not agreed values. Record METRICS_VERSION in attempts.metrics_module and
bump it whenever a rule or constant below changes: MAJOR when old values are no longer comparable,
MINOR when a metric is added, PATCH for fixes that keep the values (docs/VERSIONS.md).
"""
import re
from collections import Counter
from typing import Any

METRICS_VERSION = "v0.1.0"

PAUSE_MIN_SEC = 0.5   # a gap between two words at least this long counts as a pause
FILLER_WORDS = {"음", "어", "아", "으", "엄", "흠"}   # standalone hesitation sounds only; "그", "이제" are often real words

_PUNCT = re.compile(r"[\s.,!?…~\"'()\[\]-]+")
_REPEAT = re.compile(r"(.)\1+")


def _normalize(word: str) -> str:
    """'음...' -> '음', '어어' -> '어'."""
    return _REPEAT.sub(r"\1", _PUNCT.sub("", word))


def speech_rate_wpm(words: list[dict[str, Any]]) -> int | None:
    """Words per minute over the span from the first word's start to the last word's end."""
    if not words:
        return None
    span = words[-1]["end"] - words[0]["start"]
    return round(len(words) / span * 60) if span > 0 else None


def pauses(words: list[dict[str, Any]]) -> dict[str, Any]:
    gaps = [b["start"] - a["end"] for a, b in zip(words, words[1:])]
    long = [g for g in gaps if g >= PAUSE_MIN_SEC]
    return {"count": len(long), "total_sec": round(sum(long, 0.0), 2), "max_sec": round(max(long, default=0.0), 2)}


def filler_words(words: list[dict[str, Any]]) -> dict[str, Any]:
    items = Counter(w for w in (_normalize(x["word"]) for x in words) if w in FILLER_WORDS)
    return {"count": sum(items.values()), "items": dict(items)}


def compute_metrics(words: list[dict[str, Any]]) -> dict[str, Any]:
    words = sorted(words, key=lambda w: w["start"])
    return {
        "speech_rate_wpm": speech_rate_wpm(words),
        "pauses": pauses(words),
        "filler_words": filler_words(words),
        "volume": None,
        "tone": None,
        "tremor": None,
    }
