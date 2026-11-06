"""Score the raw transcripts of run.py and print the comparison tables (README.md). No API calls.

  uv run python -I model-labs/stt-model-compare/report.py --refs <folder with problem.txt, modeling.txt, performance.txt>
"""
import argparse
import importlib.util
import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
sys.path.insert(0, str(ROOT / "backend"))
from app.metrics import filler_words  # noqa: E402
from app.stt import FILLER_PROMPT  # noqa: E402

spec = importlib.util.spec_from_file_location("cer", ROOT / "model-labs/f2-6-f2-review/cer.py")
cer_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cer_module)
cer, drop_fillers = cer_module.cer, cer_module.drop_fillers

PER_MINUTE = {"whisper-1": 0.006, "gpt-4o-mini-transcribe": 0.003}   # USD, openai pricing page 26.11.01
ORDER = ["whisper-1", "gpt-4o-mini-transcribe", "faster-whisper-large-v3", "faster-whisper-large-v3-turbo", "qwen3-asr-1.7b",
         "qwen3-asr-0.6b", "nemotron-3.5-asr-streaming-0.6b", "cohere-transcribe-03-2026"]
GROUPS = {"보통·빠르게": ["a_normal", "a_fast_trim", "b_normal"], "습관어": ["a_filler", "b_filler", "b_filler_soft"],
          "기술 용어·숫자": ["problem", "modeling", "performance"]}
# a_fast starts with 20 s of near silence. The service stops such a recording after 10 s, so it is shown per recording
# but left out of the summary; a_fast_trim is the same take from the first word.
NOT_IN_SUMMARY = "a_fast"
# A Hangul spelling of an English term is correct speech recognition, a wrong number is not
TERMS = {"problem": [("78%",), ("85%",)], "modeling": [("baseline", "베이스라인"), ("LSTM",), ("22%",)],
         "performance": [("Python", "파이썬"), ("Spark", "스파크"), ("6시간",), ("1시간30분",), ("30%",)]}
INVENTED = ("감사합니다", "영상", "시청")   # whisper's habitual sign-offs, none of them in any script
STALL_SEC = 60   # two whisper-1 calls (62.51 s, 303.61 s), every other call of any model took under 7 s


def references(refs_dir):
    plan = {d["id"]: d for d in json.loads((ROOT / "data/samples/score-delivery-samples/delivery.json").read_text(encoding="utf-8"))}
    a, b = plan["tts-ps-filler"]["text"], plan["tts-cm-filler"]["text"]
    refs = {"a_filler": a, "b_filler": b, "b_filler_soft": b, "a_normal": drop_fillers(a), "a_fast": drop_fillers(a),
            "a_fast_trim": drop_fillers(a), "b_normal": drop_fillers(b)}
    for name in TERMS:
        refs[name] = (refs_dir / f"{name}.txt").read_text(encoding="utf-8").strip()
    return refs


def fillers(text):
    return filler_words([{"word": w} for w in text.split()])["count"]


def terms_found(name, text):
    squeezed = text.replace(" ", "").lower()
    return sum(any(t.lower() in squeezed for t in term) for term in TERMS.get(name, []))


def percentile95(values):
    """Nearest rank: the value at or above 95% of the calls."""
    return sorted(values)[math.ceil(0.95 * len(values)) - 1]


def stats(values):
    return {"n": len(values), "mean": round(statistics.mean(values), 3), "median": round(statistics.median(values), 3),
            "p95": round(percentile95(values), 3), "max": max(values)}


def latency():
    """Every recording called 10 times per model (raw_latency/). The first call of a model is a warm-up, not recorded.

    Stalled calls stay in raw_latency/ and are listed under `stalled`, but are left out of the statistics.
    """
    out = {}
    for path in sorted((HERE / "raw_latency").glob("*.json"), key=lambda p: ORDER.index(p.stem)):
        all_runs = json.loads(path.read_text(encoding="utf-8"))["runs"]
        runs = [r for r in all_runs if r["sec"] <= STALL_SEC]
        by_recording = {}
        for r in runs:
            by_recording.setdefault(r["recording"], []).append(r["sec"])
        out[path.stem] = {"stalled": [r for r in all_runs if r["sec"] > STALL_SEC], "all": stats([r["sec"] for r in runs]),
                          "without_a_fast": stats([r["sec"] for r in runs if r["recording"] != NOT_IN_SUMMARY]),
                          "by_recording": {k: stats(v) for k, v in by_recording.items()}}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refs", type=Path, required=True)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    refs = references(args.refs)
    durations = json.loads((HERE / "durations.json").read_text(encoding="utf-8"))
    audio_min = sum(v for k, v in durations.items() if k != NOT_IN_SUMMARY) / 60

    summary = []
    per_recording = {}
    for path in sorted((HERE / "raw").glob("*.json"), key=lambda p: ORDER.index(p.stem)):
        raw = json.loads(path.read_text(encoding="utf-8"))
        assert raw["prompt"] in (FILLER_PROMPT, None), path   # None: the model was run without the prompt
        rows = []
        for r in raw["runs"]:
            rows.append({**{k: r[k] for k in ("recording", "repeat", "sec")}, "cer": cer(refs[r["recording"]], r["text"]),
                         "cer_nf": cer(drop_fillers(refs[r["recording"]]), drop_fillers(r["text"])),
                         "fillers": fillers(r["text"]), "terms": terms_found(r["recording"], r["text"]),
                         "words": len(r["words"]), "same": r["text"], "invented": any(t in r["text"] for t in INVENTED)})
        for name in refs:
            own = [x for x in rows if x["recording"] == name]
            per_recording.setdefault(name, {})[raw["model"]] = {
                "cer": statistics.mean(x["cer"] for x in own), "cer_nf": statistics.mean(x["cer_nf"] for x in own),
                "fillers": statistics.median(x["fillers"] for x in own), "terms": statistics.median(x["terms"] for x in own),
                "sec": statistics.median(x["sec"] for x in own), "identical": len({x["same"] for x in own}) == 1}
        mine = {n: v[raw["model"]] for n, v in per_recording.items() if n != NOT_IN_SUMMARY}
        rows = [x for x in rows if x["recording"] != NOT_IN_SUMMARY]
        summary.append({
            "model": raw["model"], "load_sec": raw["load_sec"],
            "cer_mean": statistics.mean(v["cer"] for v in mine.values()), "cer_max": max(v["cer"] for v in mine.values()),
            "cer_nf_mean": statistics.mean(v["cer_nf"] for v in mine.values()),
            "cer_by_group": {g: statistics.mean(mine[n]["cer_nf"] for n in names) for g, names in GROUPS.items()},
            "sec_median": statistics.median(x["sec"] for x in rows), "sec_min": min(x["sec"] for x in rows), "sec_max": max(x["sec"] for x in rows),
            "sec_per_audio_sec": statistics.median(x["sec"] / durations[x["recording"]] for x in rows),
            "fillers_kept": sum(mine[n]["fillers"] for n in GROUPS["습관어"]),
            "terms_found": sum(mine[n]["terms"] for n in TERMS),
            "words_per_run": statistics.median(x["words"] for x in rows),
            "invented_runs": sum(x["invented"] for x in rows), "runs": len(rows),
            "recordings_identical": sum(v["identical"] for v in mine.values()),
            "usd_per_min": PER_MINUTE.get(raw["model"]),
            "usd_all_recordings": round(PER_MINUTE[raw["model"]] * audio_min, 4) if raw["model"] in PER_MINUTE else None,
        })

    truth = {n: fillers(refs[n]) for n in refs}
    out = {"audio_min": round(audio_min, 2), "filler_truth": truth, "terms_total": sum(map(len, TERMS.values())),
           "summary": summary, "per_recording": per_recording, "latency": latency()}
    (HERE / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print("| 모델 | CER 평균 (최대) | 습관어 제외 CER | 처리 시간 중앙값 (최소~최대) | 실시간 대비 | 습관어 | 용어 | 단어 시각 | 분당 |")
    print("|---|---|---|---|---|---|---|---|---|")
    filler_total = sum(truth[n] for n in GROUPS["습관어"])
    for s in summary:
        print(f"| {s['model']} | {s['cer_mean']:.1%} ({s['cer_max']:.1%}) | {s['cer_nf_mean']:.1%} | {s['sec_median']:.2f}초 ({s['sec_min']:.2f}~{s['sec_max']:.2f}) "
              f"| {s['sec_per_audio_sec']:.3f} | {s['fillers_kept']:g}/{filler_total} | {s['terms_found']:g}/{out['terms_total']} "
              f"| {'있음' if s['words_per_run'] else '없음'} | {s['usd_per_min'] or 'API 없음'} |")
    print("\n| 녹음 | 습관어 정답 | " + " | ".join(s["model"] for s in summary) + " |")
    print("|---|---|" + "---|" * len(summary))
    for name, by_model in per_recording.items():
        cells = " | ".join(f"{by_model[s['model']]['cer']:.1%} / {by_model[s['model']]['fillers']:g}" for s in summary)
        print(f"| {name} | {truth[name]} | {cells} |")
    print("\n| 모델 | 호출 | 평균 | P95 | 최대 | a_fast 제외 평균 | a_fast 제외 P95 |\n|---|---|---|---|---|---|---|")
    for model, s in out["latency"].items():
        a, w = s["all"], s["without_a_fast"]
        print(f"| {model} | {a['n']} | {a['mean']:.2f}초 | {a['p95']:.2f}초 | {a['max']:.2f}초 | {w['mean']:.2f}초 | {w['p95']:.2f}초 |")
    print("\n지어낸 문장 (실행 수), 3회 전사가 같은 녹음 수:", json.dumps({s["model"]: [f"{s['invented_runs']}/{s['runs']}", s["recordings_identical"]] for s in summary}, ensure_ascii=False))
    print("\n그룹별 습관어 제외 CER:",json.dumps({s["model"]: {k: round(v, 4) for k, v in s["cer_by_group"].items()} for s in summary}, ensure_ascii=False))


if __name__ == "__main__":
    main()
