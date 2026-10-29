"""Character error rate (CER) of the answer API's transcripts against the scripts of the synthetic recordings (F2-6).

Usage (repo root): uv run python -I model-labs/f2-6-f2-review/cer.py
No API calls: transcripts come from the F2-5 end-to-end run (model-labs/f2-5-session-e2e/db-rows.json), which sent
the 10 TTS recordings of data/samples/score-delivery-samples through POST /sessions/{id}/answers.
Writes cer.json next to this file.
"""
import json
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
SAMPLES = ROOT / "data/samples/score-delivery-samples"
E2E = ROOT / "model-labs/f2-5-session-e2e"
FILLERS = ("음", "어")


def normalize(text):
    """Keep only Hangul, letters and digits, so spacing and punctuation differences do not count as errors."""
    return re.sub(r"[^0-9A-Za-z가-힣]", "", text).lower()


def edit_distance(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def cer(ref, hyp):
    r, h = normalize(ref), normalize(hyp)
    return edit_distance(r, h) / len(r)


def drop_fillers(text):
    return " ".join(w for w in text.split() if normalize(w) not in FILLERS)


def main():
    answers = {a["id"]: a for a in json.loads((SAMPLES / "answers.json").read_text(encoding="utf-8"))}
    plan = {d["id"]: d for d in json.loads((SAMPLES / "delivery.json").read_text(encoding="utf-8"))}
    turns = json.loads((E2E / "results.json").read_text(encoding="utf-8"))["turns"]
    attempts = json.loads((E2E / "db-rows.json").read_text(encoding="utf-8"))["attempts"]
    attempts.sort(key=lambda a: a["attempted_at"])
    assert len(turns) == len(attempts), (len(turns), len(attempts))

    rows = []
    for turn, att in zip(turns, attempts):   # both in the order the answers were sent
        rid = Path(turn["file"]).stem
        d = plan[rid]
        script = d.get("text") or answers[d["base"]]["transcript"]   # filler recordings read a script with "음", "어"
        hyp = att["transcript_text"] or ""
        words = att["transcript_words"] or []
        rows.append({
            "recording": rid, "style": d["style"], "audio_sec": turn["audio_sec"],
            "cer": round(cer(script, hyp), 4),
            # same comparison with the fillers taken out of both sides: how well the content words came through
            "cer_without_fillers": round(cer(drop_fillers(script), drop_fillers(hyp)), 4),
            "script_chars": len(normalize(script)), "words": len(words),
            "words_timed": sum(1 for w in words if w.get("end", -1) >= w.get("start", -1) >= 0),
            # whisper sometimes gives a word start == end (seen right after a sentence end); it still has a time
            "zero_length_words": sum(1 for w in words if w.get("end") == w.get("start")),
        })

    out = {
        "source": "model-labs/f2-5-session-e2e (session 235af709, whisper-1 via POST /answers)",
        "recordings": len(rows),
        "cer_mean": round(statistics.mean(r["cer"] for r in rows), 4),
        "cer_max": max(r["cer"] for r in rows),
        "cer_without_fillers_mean": round(statistics.mean(r["cer_without_fillers"] for r in rows), 4),
        "all_have_word_times": all(r["words"] > 0 and r["words_timed"] == r["words"] for r in rows),
        "rows": rows,
    }
    (HERE / "cer.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("| 녹음 | 연출 | 길이(초) | CER | CER(습관어 제외) | 단어 | 시각 있는 단어 | 길이 0 단어 |")
    print("|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['recording']} | {r['style']} | {r['audio_sec']} | {r['cer']:.1%} | {r['cer_without_fillers']:.1%} "
              f"| {r['words']} | {r['words_timed']} | {r['zero_length_words']} |")
    print(f"\n평균 CER {out['cer_mean']:.1%} (최대 {out['cer_max']:.1%}), 습관어 제외 평균 {out['cer_without_fillers_mean']:.1%}, "
          f"단어 시각 모두 있음: {out['all_have_word_times']}")


if __name__ == "__main__":
    main()
