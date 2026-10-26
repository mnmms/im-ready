"""Voice metrics (F3-3): 3 from STT word timestamps, 3 from the audio signal.

Input: the `transcript.words` list from API.md ([{"word": str, "start": float, "end": float}, ...] in seconds)
and, for volume / tone / tremor, the answer audio as a parselmouth.Sound (or a path to an audio file).
Output matches the `metrics` fields of API.md.

Audio metrics are read against the speaker's own earlier answers, not fixed cut-offs: phone recordings
change the absolute level (automatic gain, mic distance), and jitter / shimmer of running speech sit above
the sustained-vowel norms. So volume reports the change inside one answer, and nothing here is scored.

The numbers here are proposals, not agreed values. Record METRICS_VERSION in attempts.metrics_module and
bump it (v1 -> v2) whenever a rule or constant below changes (docs/VERSIONS.md).
"""
import re
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import parselmouth
from parselmouth.praat import call

METRICS_VERSION = "v1"

PAUSE_MIN_SEC = 0.5   # a gap between two words at least this long counts as a pause
FILLER_WORDS = {"음", "어", "아", "으", "엄", "흠"}   # standalone hesitation sounds only; "그", "이제" are often real words
SILENCE_DB = 40.0     # intensity frames below this are treated as silence for volume
PITCH_FLOOR_HZ, PITCH_CEILING_HZ = 75, 500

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


def volume(snd: parselmouth.Sound) -> dict[str, Any] | None:
    """Loudness change inside one answer. mean_db is only for reference: the absolute level depends on the phone.

    trend_db is the last third minus the first third of the voiced frames (negative: the voice fades out).
    """
    db = snd.to_intensity().values.flatten()
    db = db[db >= SILENCE_DB]
    if db.size < 3:
        return None
    third = db.size // 3
    return {
        "mean_db": round(float(db.mean()), 1),
        "std_db": round(float(db.std()), 1),
        "trend_db": round(float(db[-third:].mean() - db[:third].mean()), 1),
    }


def tone(snd: parselmouth.Sound) -> dict[str, Any] | None:
    """Pitch variation in semitones around the speaker's median pitch (small: monotone)."""
    f0 = snd.to_pitch(pitch_floor=PITCH_FLOOR_HZ, pitch_ceiling=PITCH_CEILING_HZ).selected_array["frequency"]
    f0 = f0[f0 > 0]
    if f0.size < 3:
        return None
    semitones = 12 * np.log2(f0 / np.median(f0))
    return {"f0_median_hz": round(float(np.median(f0)), 1), "f0_std_semitone": round(float(semitones.std()), 2)}


def tremor(snd: parselmouth.Sound) -> dict[str, Any] | None:
    """Cycle-to-cycle pitch (jitter) and loudness (shimmer) variation, Praat local measures, in percent."""
    points = call(snd, "To PointProcess (periodic, cc)", PITCH_FLOOR_HZ, PITCH_CEILING_HZ)
    jitter = call(points, "Get jitter (local)", 0, 0, 0.0001, 0.02, 1.3)
    shimmer = call([snd, points], "Get shimmer (local)", 0, 0, 0.0001, 0.02, 1.3, 1.6)
    if np.isnan(jitter) or np.isnan(shimmer):
        return None
    return {"jitter_pct": round(jitter * 100, 2), "shimmer_pct": round(shimmer * 100, 2)}


def compute_metrics(words: list[dict[str, Any]], audio: parselmouth.Sound | str | Path | None = None) -> dict[str, Any]:
    words = sorted(words, key=lambda w: w["start"])
    snd = parselmouth.Sound(str(audio)) if isinstance(audio, (str, Path)) else audio
    return {
        "speech_rate_wpm": speech_rate_wpm(words),
        "pauses": pauses(words),
        "filler_words": filler_words(words),
        "volume": volume(snd) if snd is not None else None,
        "tone": tone(snd) if snd is not None else None,
        "tremor": tremor(snd) if snd is not None else None,
    }
