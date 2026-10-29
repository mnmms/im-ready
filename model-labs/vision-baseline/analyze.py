"""Propose vision thresholds from calibration recordings (record.html -> recordings/*.json).

Usage (repo root): uv run python model-labs/vision-baseline/analyze.py [recordings dir]
Prints per-segment stats and writes results/thresholds.json (aggregate numbers only, no frames).
Each threshold is the value that best separates the facing segments from the one segment meant to trip it
(balanced accuracy), so it reads as "beyond this, it is no longer facing the interviewer".
"""
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).parent
FRONT = ("front_still", "front_talk")
AWAY = ("look_down", "look_side", "look_up", "eyes_only")
MIN_RUNS_MS = (0, 300, 500, 800, 1000, 1500)


def pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def best_cut(neg, pos, grid):
    """Threshold in grid with the best balanced accuracy: neg should be <= t, pos > t.
    When several values tie, the middle one keeps the most margin on both sides."""
    if not neg or not pos:
        return None, None
    accs = [(sum(x <= t for x in neg) / len(neg) + sum(x > t for x in pos) / len(pos)) / 2 for t in grid]
    top = max(accs)
    ties = [t for t, a in zip(grid, accs) if a == top]
    return round(ties[len(ties) // 2], 3), round(top, 3)


def frange(a, b, step):
    n = int(round((b - a) / step))
    return [a + i * step for i in range(n + 1)]


def eye_max(f):
    return max(f["eye_l"], f["eye_r"], f["eye_u"], f["eye_d"])


def is_away(f, t):
    if not f["face"]:
        return True
    return abs(f["yaw"]) > t["yaw"] or abs(f["pitch"] - t["pitch0"]) > t["pitch"] or eye_max(f) > t["eye"]


def away_runs(frames, t):
    """Lengths (ms) of consecutive away runs."""
    runs, start = [], None
    for f in frames:
        if is_away(f, t):
            start = f["t"] if start is None else start
        elif start is not None:
            runs.append(f["t"] - start)
            start = None
    if start is not None:
        runs.append(frames[-1]["t"] - start)
    return runs


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "recordings"
    files = sorted(src.glob("*.json"))
    if not files:
        sys.exit("recordings/*.json 없음. record.html로 녹화한 파일을 넣는다.")
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in files]
    by = {}   # label -> frames from every recording
    seg_sway = {}   # label -> per-recording std of mid_x
    pitch0s = []
    for r in recs:
        fr = r["frames"]
        still = [f["pitch"] for f in fr if f["label"] == "front_still" and f["face"]]
        p0 = statistics.median(still) if still else 0.0
        pitch0s.append(p0)
        for f in fr:
            f["pitch_rel"] = abs(f["pitch"] - p0) if f["face"] else None
            by.setdefault(f["label"], []).append(f)
        for label in {f["label"] for f in fr}:
            xs = [f["mid_x"] for f in fr if f["label"] == label and f["pose"]]
            if len(xs) > 1:
                seg_sway.setdefault(label, []).append(statistics.pstdev(xs))

    def vals(labels, key):
        out = []
        for lb in labels:
            for f in by.get(lb, []):
                if key == "eye" and f["face"]:
                    out.append(eye_max(f))
                elif key == "yaw" and f["face"]:
                    out.append(abs(f["yaw"]))
                elif key == "pitch" and f["face"]:
                    out.append(f["pitch_rel"])
                elif key == "tilt" and f["pose"]:
                    out.append(abs(f["tilt"]))
        return out

    front = FRONT
    cuts = {
        "yaw": best_cut(vals(front, "yaw"), vals(["look_side"], "yaw"), frange(3, 45, 1)),
        "pitch": best_cut(vals(front, "pitch"), vals(["look_down", "look_up"], "pitch"), frange(3, 40, 1)),
        "eye": best_cut(vals(front, "eye"), vals(["eyes_only"], "eye"), frange(0.1, 0.9, 0.05)),
        "tilt": best_cut(vals(["front_still"], "tilt"), vals(["tilt"], "tilt"), frange(1, 20, 0.5)),
    }
    # a missing segment leaves no cut; fall back to record.html's preview values
    fallback = {"yaw": 20, "pitch": 15, "eye": 0.35}
    t = {k: cuts[k][0] if cuts[k][0] is not None else v for k, v in fallback.items()}
    t["pitch0"] = round(statistics.median(pitch0s), 2)

    print(f"녹화 {len(recs)}개: " + ", ".join(p.name for p in files))
    print("\n## 구간별 분포 (p5 / 중앙값 / p95)\n")
    print("| 구간 | 프레임 | 얼굴 감지 | |yaw|° | |pitch-기준|° | 눈 점수 | |어깨 기울기|° |")
    print("|---|---|---|---|---|---|---|")
    labels = [lb for lb in (*FRONT, *AWAY, "tilt", "sway") if lb in by]
    for lb in labels:
        fr = by[lb]
        cells = []
        for key in ("yaw", "pitch", "eye", "tilt"):
            v = vals([lb], key)
            cells.append("-" if not v else f"{pct(v, 5):.2f} / {pct(v, 50):.2f} / {pct(v, 95):.2f}")
        face = sum(f["face"] for f in fr) / len(fr)
        print(f"| {lb} | {len(fr)} | {face:.2f} | " + " | ".join(cells) + " |")

    print("\n## 제안 기준값 (정면 구간 vs 대상 구간, 균형 정확도)\n")
    for k, (v, acc) in cuts.items():
        print(f"- {k}: {v} (정확도 {acc})")
    print(f"- pitch 기준(카메라 높이 보정, front_still 중앙값): {t['pitch0']}")

    print("\n## 이탈 최소 지속시간별 이탈 횟수 (녹화 평균)\n")
    print("| 최소 ms | " + " | ".join(labels) + " |")
    print("|---|" + "---|" * len(labels))
    away_min = {}
    for ms in MIN_RUNS_MS:
        row = []
        for lb in labels:
            counts = [sum(x >= ms for x in away_runs([f for f in r["frames"] if f["label"] == lb], t))
                      for r in recs if any(f["label"] == lb for f in r["frames"])]
            avg = statistics.mean(counts) if counts else 0
            away_min.setdefault(ms, {})[lb] = round(avg, 2)
            row.append(f"{avg:.1f}")
        print(f"| {ms} | " + " | ".join(row) + " |")

    print("\n## 구간별 정면 비율 (제안 기준값)\n")
    front_ratio = {}
    for lb in labels:
        fr = by[lb]
        front_ratio[lb] = round(sum(not is_away(f, t) for f in fr) / len(fr), 3)
        print(f"- {lb}: {front_ratio[lb]}")

    print("\n## 상체 흔들림 (구간 전체 mid_x 표준편차, 어깨너비 단위)\n")
    sway = {lb: [round(x, 4) for x in xs] for lb, xs in seg_sway.items()}
    for lb in labels:
        if lb in sway:
            print(f"- {lb}: {sway[lb]}")

    print("\n## 속도 (녹화별)\n")
    speed = []
    for p, r in zip(files, recs):
        fr = r["frames"]
        tot = [f["face_ms"] + f["pose_ms"] for f in fr if "face_ms" in f]
        rec_sec = sum(s["end"] - s["start"] for s in r["segments"]) / 1000
        row = {
            "experiment": r.get("experiment"),
            "frame_ms_avg": round(statistics.mean(tot), 1) if tot else None,
            "frame_ms_p95": round(pct(tot, 95), 1) if tot else None,
            "fps": round(len(fr) / rec_sec, 1) if rec_sec else None,
            "load": {k: v for k, v in (r.get("perf") or {}).items() if "로딩" in k or "시작" in k or "준비" in k},
        }
        speed.append(row)
        print(f"- {p.name} ({row['experiment']}): 프레임당 {row['frame_ms_avg']}ms (p95 {row['frame_ms_p95']}), "
              f"{row['fps']} fps, 로딩 {row['load']}")

    out = {
        "recordings": len(recs),
        "thresholds": t,
        "accuracy": {k: acc for k, (_, acc) in cuts.items()},
        "tilt_deg": cuts["tilt"][0],
        "away_count_by_min_ms": away_min,
        "front_ratio_by_segment": front_ratio,
        "sway_by_segment": sway,
        "speed": speed,
    }
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "thresholds.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\nresults/thresholds.json 저장")


if __name__ == "__main__":
    main()
