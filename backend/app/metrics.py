"""Voice metrics (F3-3): 3 from STT word timestamps, 3 from the audio signal.

Input: the `transcript.words` list from API.md ([{"word": str, "start": float, "end": float}, ...] in seconds)
and, for volume / tone / tremor, the answer audio as a parselmouth.Sound (or a path to an audio file).
Output matches the `metrics` fields of API.md.

Phone recordings change the absolute level (automatic gain, mic distance), so volume is relative to the
answer's own level, from its start to its end. Tone and tremor only get a flag when very large. Nothing here
is a score.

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
VOLUME_SEGMENTS = 5   # how many parts the start-to-end loudness curve has
WORD_MARGIN_SEC = 0.05    # volume is measured inside the spoken words, widened by this much on both sides
VOLUME_RANGE_DB = 25.0    # without word times: frames more than this below the loudest frame count as silence
PITCH_FLOOR_HZ, PITCH_CEILING_HZ = 75, 500
# Tone and tremor are shown as numbers; only very large values get a flag that feedback can mention.
# Provisional: about 1.5x the highest value of the test recordings (model-labs/voice-metrics). Tone: 2 recordings.
# Tremor: 5 read-aloud recordings had jitter 2.55-3.2% and shimmer 10.1-13.6%, so 3% / 15% flagged ordinary speech.
TONE_FLAG_SEMITONE = 6.0
TREMOR_FLAG_JITTER_PCT, TREMOR_FLAG_SHIMMER_PCT = 5.0, 20.0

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


def volume(snd: parselmouth.Sound, words: list[dict[str, Any]] | None = None) -> dict[str, Any] | None:
    """Loudness from the start to the end of one answer, in dB relative to the answer's own median level.

    The absolute level depends on the phone (automatic gain, mic distance), so it is not reported.
    Only frames inside the spoken words count (their times come from STT), so background noise between words
    and in a silent answer is left out; with no words, volume is None. Without `words` (a sound alone), frames
    within VOLUME_RANGE_DB of the loudest frame count instead.
    segments_db: VOLUME_SEGMENTS equal parts of those frames, in time order.
    trend_db: last third minus first third (negative: the voice fades out).
    """
    intensity = snd.to_intensity()
    db, times = intensity.values.flatten(), intensity.xs()
    if words is None:
        keep = db >= db.max() - VOLUME_RANGE_DB
    else:
        keep = np.zeros(db.size, dtype=bool)
        for w in words:
            keep |= (times >= w["start"] - WORD_MARGIN_SEC) & (times <= w["end"] + WORD_MARGIN_SEC)
    db = db[keep & np.isfinite(db) & (db > 0)]   # > 0 dB only drops digital silence
    if db.size < VOLUME_SEGMENTS:
        return None
    rel = db - np.median(db)
    third = rel.size // 3
    return {
        "segments_db": [round(float(part.mean()), 1) for part in np.array_split(rel, VOLUME_SEGMENTS)],
        "std_db": round(float(rel.std()), 1),
        "trend_db": round(float(rel[-third:].mean() - rel[:third].mean()), 1),
    }


def tone(snd: parselmouth.Sound) -> dict[str, Any] | None:
    """Pitch variation in semitones around the speaker's median pitch (small: monotone)."""
    f0 = snd.to_pitch(pitch_floor=PITCH_FLOOR_HZ, pitch_ceiling=PITCH_CEILING_HZ).selected_array["frequency"]
    f0 = f0[f0 > 0]
    if f0.size < 3:
        return None
    semitones = 12 * np.log2(f0 / np.median(f0))
    std = float(semitones.std())
    return {
        "f0_median_hz": round(float(np.median(f0)), 1),
        "f0_std_semitone": round(std, 2),
        "flag": "high" if std >= TONE_FLAG_SEMITONE else None,
    }


def tremor(snd: parselmouth.Sound) -> dict[str, Any] | None:
    """Cycle-to-cycle pitch (jitter) and loudness (shimmer) variation, Praat local measures, in percent."""
    points = call(snd, "To PointProcess (periodic, cc)", PITCH_FLOOR_HZ, PITCH_CEILING_HZ)
    jitter = call(points, "Get jitter (local)", 0, 0, 0.0001, 0.02, 1.3)
    shimmer = call([snd, points], "Get shimmer (local)", 0, 0, 0.0001, 0.02, 1.3, 1.6)
    if np.isnan(jitter) or np.isnan(shimmer):
        return None
    jitter_pct, shimmer_pct = jitter * 100, shimmer * 100
    high = jitter_pct >= TREMOR_FLAG_JITTER_PCT or shimmer_pct >= TREMOR_FLAG_SHIMMER_PCT
    return {"jitter_pct": round(jitter_pct, 2), "shimmer_pct": round(shimmer_pct, 2), "flag": "high" if high else None}


def compute_metrics(words: list[dict[str, Any]], audio: parselmouth.Sound | str | Path | None = None) -> dict[str, Any]:
    words = sorted(words, key=lambda w: w["start"])
    snd = parselmouth.Sound(str(audio)) if isinstance(audio, (str, Path)) else audio
    return {
        "speech_rate_wpm": speech_rate_wpm(words),
        "pauses": pauses(words),
        "filler_words": filler_words(words),
        "volume": volume(snd, words) if snd is not None else None,
        "tone": tone(snd) if snd is not None else None,
        "tremor": tremor(snd) if snd is not None else None,
    }
