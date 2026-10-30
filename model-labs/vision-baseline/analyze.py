"""Propose vision thresholds from calibration recordings (record.html -> recordings/*.json).

Usage (repo root): uv run python -I model-labs/vision-baseline/analyze.py [recordings dir]
Prints the result and writes results/thresholds.json (thresholds and per-segment tables, no frames).
analysis.ipynb imports this module to show the same tables as pandas DataFrames.

Judgement mirrors features.js: each recording's front_still segment is that person's baseline, and a frame is
away when head yaw, head pitch or an eye score moves past its threshold from the baseline (any one of them).
The thresholds are searched together to best separate the facing segments from the looking-away ones.

v2 posture (README 6번 "v2 자세 항목") is searched the same way: a frame is tilted when the shoulder line or the
head tilt (roll from the baseline) is past its threshold, searched to separate the tilt segment from the segments
where the person sits up straight. The answer-level guide cuts (head tilt median, tilted share) are then picked on
the segment summaries. posture_eval() scores any thresholds you want to try (analysis.ipynb 7번).
"""
import itertools
import json
import statistics
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
FRONT = ("front_still", "front_talk")
AWAY = ("look_down", "look_side", "look_up", "eyes_only")
LABELS = (*FRONT, *AWAY, "tilt")   # older recordings also have "sway"; it was dropped and is not analysed
EYES = ("eye_l", "eye_r", "eye_u", "eye_d")
BLINK = 0.5   # eye judgement is skipped above this; recordings before 10.29 afternoon have no blink value
GRID = {"yaw": range(4, 41, 2), "pitch": range(4, 31, 1), "eye": [round(0.05 * i, 2) for i in range(1, 13)]}
MIN_RUNS_MS = (0, 300, 500, 800, 1000, 1500)
# v2 posture: the person sits up straight in the gaze segments; "tilt" leans the body (record.html, posture.html) and
# "head_tilt" tilts only the head (posture.html recordings in recordings/posture/)
UPRIGHT = (*FRONT, *AWAY)
TILTED = ("tilt", "head_tilt")
POSTURE_LABELS = (*UPRIGHT, *TILTED)
POSTURE_GRID = {"shoulder": [x / 2 for x in range(2, 21)], "head_frame": range(2, 31)}
SHARE_GRID = [round(0.05 * i, 2) for i in range(1, 20)]


def load(src=None):
    """Recordings as dicts with their file name and note (notes.json)."""
    src = Path(src) if src else HERE / "recordings"
    notes = json.loads((HERE / "notes.json").read_text(encoding="utf-8"))
    recs = []
    for p in sorted(src.glob("*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        r["name"] = p.name
        r["note"] = notes.get(p.name, {})
        recs.append(r)
    return recs


def baseline(frames):
    """Medians of the facing-the-screen frames (same as features.js baseline())."""
    faced = [f for f in frames if f["face"]]
    b = {k: statistics.median(f[k] for f in faced) for k in ("yaw", "pitch", *EYES)}
    # roll is only used by the v2 posture, which takes the median the way features.js/features.ts do
    b["roll"] = upper_median([f["roll"] for f in faced])
    return b


def deviations(f, b):
    """How far a frame is from the baseline: |yaw|, |pitch|, largest eye score rise (None during a blink)."""
    eye = None if f.get("blink", 0) > BLINK else max(f[k] - b[k] for k in EYES)
    return abs(f["yaw"] - b["yaw"]), abs(f["pitch"] - b["pitch"]), eye


def is_away(f, t, b):
    if not f["face"]:
        return True
    y, p, e = deviations(f, b)
    return y > t["yaw"] or p > t["pitch"] or (e is not None and e > t["eye"])


def segment_frames(r, label):
    return [f for f in r["frames"] if f["label"] == label]


def rows(recs):
    """Arrays over all facing/away frames: away label, yaw dev, pitch dev, eye dev (-inf during blinks), recording index."""
    out = []
    for i, r in enumerate(recs):
        b = r["baseline_used"]
        for f in r["frames"]:
            if f["label"] not in FRONT + AWAY:
                continue
            if not f["face"]:
                out.append((f["label"] in AWAY, np.inf, np.inf, np.inf, i))
                continue
            y, p, e = deviations(f, b)
            out.append((f["label"] in AWAY, y, p, -np.inf if e is None else e, i))
    a = np.array(out, dtype=float)
    return a[:, 0].astype(bool), a[:, 1], a[:, 2], a[:, 3], a[:, 4].astype(int)


def scores(away, y, p, e, t):
    """(balanced accuracy, facing frames kept as facing, away frames caught)."""
    pred = (y > t["yaw"]) | (p > t["pitch"]) | (e > t["eye"])
    kept = float((~pred[~away]).mean())
    caught = float(pred[away].mean())
    return (kept + caught) / 2, kept, caught


def search(away, y, p, e):
    """Thresholds with the best balanced accuracy over the grid."""
    best = None
    for ty, tp, te in itertools.product(GRID["yaw"], GRID["pitch"], GRID["eye"]):
        t = {"yaw": ty, "pitch": tp, "eye": te}
        s = scores(away, y, p, e, t)
        if best is None or s[0] > best[1][0]:
            best = (t, s)
    return best


def tilt_cut(recs):
    """Shoulder tilt threshold separating front_still from the tilt segment (|tilt|, balanced accuracy)."""
    neg = [abs(f["tilt"]) for r in recs for f in segment_frames(r, "front_still") if f["pose"]]
    pos = [abs(f["tilt"]) for r in recs for f in segment_frames(r, "tilt") if f["pose"]]
    best = None
    for t in np.arange(1, 20.01, 0.5):
        acc = (np.mean([x <= t for x in neg]) + np.mean([x > t for x in pos])) / 2
        if best is None or acc > best[1]:
            best = (round(float(t), 1), round(float(acc), 3))
    return best


def posture_devs(f, b):
    """v2: |shoulder line tilt| and head tilt from the baseline roll (None without a face). Only frames with a pose."""
    return abs(f["tilt"]), abs(f["roll"] - b["roll"]) if f["face"] else None


def is_tilted(f, t, b):
    s, h = posture_devs(f, b)
    return s > t["shoulder"] or (h is not None and h > t["head_frame"])


def posture_rows(recs):
    """Arrays over the posed frames of the upright and tilt segments: tilted label, shoulder, head (-inf without a face), recording."""
    out = []
    for i, r in enumerate(recs):
        b = r["baseline_used"]
        for f in r["frames"]:
            if f["label"] in UPRIGHT + TILTED and f["pose"]:
                s, h = posture_devs(f, b)
                out.append((f["label"] in TILTED, s, -np.inf if h is None else h, i))
    a = np.array(out, dtype=float)
    return a[:, 0].astype(bool), a[:, 1], a[:, 2], a[:, 3].astype(int)


def posture_scores(tilted, s, h, t):
    """(balanced accuracy, upright frames kept as upright, tilted frames caught)."""
    pred = (s > t["shoulder"]) | (h > t["head_frame"])
    kept = float((~pred[~tilted]).mean())
    caught = float(pred[tilted].mean())
    return (kept + caught) / 2, kept, caught


def posture_search(tilted, s, h):
    """Best balanced accuracy over the grid; among ties the smallest shoulder, then the smallest head threshold."""
    best = None
    for ts, th in itertools.product(POSTURE_GRID["shoulder"], POSTURE_GRID["head_frame"]):
        t = {"shoulder": ts, "head_frame": th}
        sc = posture_scores(tilted, s, h, t)
        if best is None or sc[0] > best[1][0] + 1e-12:
            best = (t, sc)
    return best


def upper_median(xs):
    """The median as features.js/features.ts take it: the upper middle value when the count is even."""
    s = sorted(xs)
    return s[len(s) // 2]


def posture_segments(recs, t):
    """One row per recording x segment with the answer-level posture values (what summarize() would send)."""
    out = []
    for r in recs:
        b = r["baseline_used"]
        for lb in POSTURE_LABELS:
            posed = [f for f in segment_frames(r, lb) if f["pose"]]
            if not posed:
                continue
            heads = [posture_devs(f, b)[1] for f in posed if f["face"]]
            out.append({
                "recording": r["name"], "segment": lb, "upright": lb in UPRIGHT,
                "shoulder_tilt_deg": round(upper_median([abs(f["tilt"]) for f in posed]), 2),
                "head_tilt_deg": round(upper_median(heads), 2) if heads else None,
                "tilted_ratio": round(sum(is_tilted(f, t, b) for f in posed) / len(posed), 3),
            })
    return out


def cut(segs, key, grid):
    """Answer-level cut on one value: best balanced accuracy at separating the tilt segments from the upright ones.
    Ties are a range of equally good cuts; the middle of the range is taken so neither side sits on the edge."""
    neg = [x[key] for x in segs if x["upright"] and x[key] is not None]
    pos = [x[key] for x in segs if not x["upright"] and x[key] is not None]
    acc = [((np.mean([v <= c for v in neg]) + np.mean([v > c for v in pos])) / 2, c) for c in grid]
    top = max(a for a, _ in acc)
    best = [c for a, c in acc if a >= top - 1e-12]
    return {"cut": best[len(best) // 2], "balanced": round(float(top), 3), "tied_from": best[0], "tied_to": best[-1],
            "upright_max": max(neg), "tilt_min": min(pos)}


def posture_eval(recs, t):
    """Try any posture thresholds on the recordings. t = {shoulder, head_frame (per frame), shoulder_deg,
    tilted_share (answer guide: shoulder median, tilted share)}.
    Returns frame accuracy per recording, the segment table and which segments would get a posture guide."""
    for r in recs:
        r.setdefault("baseline_used", baseline(segment_frames(r, "front_still")))
    tilted, s, h, idx = posture_rows(recs)
    per_rec = []
    for i, r in enumerate(recs):
        m = idx == i
        sc = posture_scores(tilted[m], s[m], h[m], t)
        per_rec.append({"recording": r["name"], "balanced": round(sc[0], 3), "upright_kept": round(sc[1], 3), "tilt_caught": round(sc[2], 3)})
    sc = posture_scores(tilted, s, h, t)
    segs = posture_segments(recs, t)
    for x in segs:
        # the same order as guide.ts: the shoulder median, then the tilted share
        x["guide"] = ("어깨" if x["shoulder_tilt_deg"] > t["shoulder_deg"]
                      else "기운 시간" if x["tilted_ratio"] > t["tilted_share"] else "")
    return {"accuracy": {"balanced": round(sc[0], 3), "upright_kept": round(sc[1], 3), "tilt_caught": round(sc[2], 3)},
            "by_recording": per_rec, "segments": segs}


def analyse_posture(recs):
    """v2 posture thresholds from the recordings, the same way as the gaze ones (baseline_used must be set)."""
    tilted, s, h, idx = posture_rows(recs)
    t, (acc, kept, caught) = posture_search(tilted, s, h)
    loo = []
    for i, r in enumerate(recs):
        m = idx != i
        ti, _ = posture_search(tilted[m], s[m], h[m])
        sc = posture_scores(tilted[~m], s[~m], h[~m], ti)
        loo.append({"recording": r["name"], "t_shoulder": ti["shoulder"], "t_head_frame": ti["head_frame"],
                    "balanced": round(sc[0], 3), "upright_kept": round(sc[1], 3), "tilt_caught": round(sc[2], 3)})
    segs = posture_segments(recs, t)
    # no answer rule on the head tilt median: looking aside tilts the head too, and its medians overlapped those of
    # the tilted segments (README 6번); the head still counts through the tilted share
    cuts = {"tilted_share": cut(segs, "tilted_ratio", SHARE_GRID)}
    return {
        # shoulder_deg: the v1 answer rule on the shoulder median (front_still vs tilt, tilt_cut), kept in v2
        "thresholds": {**t, "shoulder_deg": tilt_cut(recs)[0], "tilted_share": cuts["tilted_share"]["cut"]},
        "accuracy": {"balanced": round(acc, 3), "upright_kept": round(kept, 3), "tilt_caught": round(caught, 3)},
        "leave_one_out": loo, "cuts": cuts, "segments": segs,
    }


def away_runs(frames, t, b):
    runs, start = [], None
    for f in frames:
        if is_away(f, t, b):
            start = f["t"] if start is None else start
        elif start is not None:
            runs.append(f["t"] - start)
            start = None
    if start is not None:
        runs.append(frames[-1]["t"] - start)
    return runs


def posture_recordings(recs, posture=None):
    """The gaze recordings plus the posture.html ones (recordings/posture/), each with its front_still baseline."""
    posture = load(HERE / "recordings" / "posture") if posture is None else posture
    both = [*recs, *posture]
    for r in both:
        r.setdefault("baseline_used", baseline(segment_frames(r, "front_still")))
    return both


def analyse(recs, posture=None):
    """Everything the README and the notebook show, as plain lists and dicts. The gaze part uses recs (record.html);
    the v2 posture part also the posture.html recordings (posture: list, or None to read recordings/posture/)."""
    for r in recs:
        r["baseline_used"] = baseline(segment_frames(r, "front_still"))
    away, y, p, e, idx = rows(recs)
    t, (acc, kept, caught) = search(away, y, p, e)
    t["blink"] = BLINK

    # leave one recording out: thresholds from the others, scored on the one left out
    loo = []
    for i, r in enumerate(recs):
        m = idx != i
        ti, _ = search(away[m], y[m], p[m], e[m])
        s = scores(away[~m], y[~m], p[~m], e[~m], ti)
        loo.append({"recording": r["name"], **{f"t_{k}": v for k, v in ti.items()},
                    "balanced": round(s[0], 3), "front_kept": round(s[1], 3), "away_caught": round(s[2], 3)})

    tilt_t, tilt_acc = tilt_cut(recs)

    away_min = []
    for ms in MIN_RUNS_MS:
        row = {"min_ms": ms}
        for lb in LABELS:
            counts = [sum(x >= ms for x in away_runs(segment_frames(r, lb), t, r["baseline_used"]))
                      for r in recs if segment_frames(r, lb)]
            row[lb] = round(statistics.mean(counts), 2) if counts else None
        away_min.append(row)
    # shortest duration at which the facing segments average at most one away run
    t["away_min_ms"] = next((row["min_ms"] for row in away_min
                             if max(row[lb] for lb in FRONT if row[lb] is not None) <= 1), MIN_RUNS_MS[-1])

    segments = []
    for r in recs:
        b = r["baseline_used"]
        for lb in LABELS:
            fr = segment_frames(r, lb)
            if not fr:
                continue
            faced = [f for f in fr if f["face"]]
            devs = [deviations(f, b) for f in faced]
            tilts = [abs(f["tilt"]) for f in fr if f["pose"]]
            segments.append({
                "recording": r["name"], "segment": lb, "frames": len(fr),
                "face_ratio": round(len(faced) / len(fr), 3),
                "front_ratio": round(sum(not is_away(f, t, b) for f in fr) / len(fr), 3),
                "away_count": sum(x >= t["away_min_ms"] for x in away_runs(fr, t, b)),
                "yaw_dev_med": round(statistics.median(d[0] for d in devs), 2) if devs else None,
                "pitch_dev_med": round(statistics.median(d[1] for d in devs), 2) if devs else None,
                "eye_dev_med": round(statistics.median(d[2] for d in devs if d[2] is not None), 3) if devs else None,
                "tilt_med": round(statistics.median(tilts), 2) if tilts else None,
            })

    speed = []
    for r in recs:
        fr = r["frames"]
        tot = [f["face_ms"] + f["pose_ms"] for f in fr if "face_ms" in f]
        rec_sec = sum(s["end"] - s["start"] for s in r["segments"]) / 1000
        perf = r.get("perf") or {}
        speed.append({
            "recording": r["name"], "experiment": r.get("experiment"),
            "frame_ms_avg": round(statistics.mean(tot), 1) if tot else None,
            "frame_ms_p95": round(float(np.percentile(tot, 95)), 1) if tot else None,
            "fps": round(len(fr) / rec_sec, 1) if rec_sec else None,
            "face_load_ms": perf.get("Face 모델 로딩"), "pose_load_ms": perf.get("Pose 모델 로딩"),
            "camera_ms": perf.get("카메라 시작"), "ready_ms": perf.get("페이지 열기→측정 준비"),
            "exclude_speed": bool(r["note"].get("exclude_speed")), "note": r["note"].get("note"),
        })
    usual = [s for s in speed if not s["exclude_speed"] and s["frame_ms_avg"] is not None]

    posture_recs = posture_recordings(recs, posture)
    return {
        "posture_v2": {"recordings": [r["name"] for r in posture_recs], **analyse_posture(posture_recs)},
        "recordings": [r["name"] for r in recs],
        "blink_recorded": [r["name"] for r in recs if any("blink" in f for f in r["frames"])],
        "thresholds": t,
        "accuracy": {"balanced": round(acc, 3), "front_kept": round(kept, 3), "away_caught": round(caught, 3)},
        "leave_one_out": loo,
        "tilt": {"threshold_deg": tilt_t, "balanced": tilt_acc},
        "away_count_by_min_ms": away_min,
        "segments": segments,
        "speed": speed,
        "speed_usual": {
            "frame_ms_avg": round(statistics.mean(s["frame_ms_avg"] for s in usual), 1) if usual else None,
            "fps": round(statistics.mean(s["fps"] for s in usual), 1) if usual else None,
        },
    }


def table(rows_, cols):
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join("-" if r.get(c) is None else str(r.get(c)) for c in cols) + " |" for r in rows_]
    return "\n".join(lines)


def main():
    recs = load(sys.argv[1] if len(sys.argv) > 1 else None)
    if not recs:
        sys.exit("recordings/*.json 없음. record.html로 녹화한 파일을 넣는다.")
    out = analyse(recs)
    t = out["thresholds"]
    print(f"녹화 {len(recs)}개: " + ", ".join(out["recordings"]))
    print(f"깜빡임 값이 있는 녹화: {len(out['blink_recorded'])}개 (없으면 눈 판정에서 깜빡임을 거르지 못한다)")
    print("\n## 제안 기준값 (front_still 대비, 셋 중 하나라도 넘으면 이탈)\n")
    print(f"- 고개 좌우 {t['yaw']}° · 위아래 {t['pitch']}° · 눈 점수 +{t['eye']} · 깜빡임 {t['blink']} 넘으면 눈 판정 제외 · 이탈 최소 {t['away_min_ms']}ms")
    a = out["accuracy"]
    print(f"- 균형 정확도 {a['balanced']} (정면 유지 {a['front_kept']}, 이탈 검출 {a['away_caught']})")
    print(f"- 어깨 기울기 {out['tilt']['threshold_deg']}° (정확도 {out['tilt']['balanced']})")
    print("\n## 녹화 하나씩 빼고 시험 (나머지로 기준을 정해 뺀 녹화에 적용)\n")
    print(table(out["leave_one_out"], ["recording", "t_yaw", "t_pitch", "t_eye", "balanced", "front_kept", "away_caught"]))
    print("\n## 이탈 최소 지속시간별 이탈 횟수 (녹화 평균)\n")
    print(table(out["away_count_by_min_ms"], ["min_ms", *LABELS]))
    print("\n## 구간별 결과 (제안 기준값)\n")
    print(table(out["segments"], ["recording", "segment", "frames", "front_ratio", "away_count", "yaw_dev_med", "pitch_dev_med", "eye_dev_med", "tilt_med"]))
    print("\n## 속도\n")
    print(table(out["speed"], ["recording", "frame_ms_avg", "frame_ms_p95", "fps", "exclude_speed", "note"]))
    pv = out["posture_v2"]
    pt, pa = pv["thresholds"], pv["accuracy"]
    print(f"\n## v2 자세 제안 기준값 (기운 구간 tilt·head_tilt 대 바로 앉은 구간, 녹화 {len(pv['recordings'])}개)\n")
    print(f"- 프레임: 어깨선 {pt['shoulder']}° 또는 머리 기울기 {pt['head_frame']}° 넘으면 기운 프레임")
    print(f"- 답변 안내: 어깨선 중앙값 {pt['shoulder_deg']}° 또는 기운 시간 비율 {pt['tilted_share']} 넘으면 (머리 기울기 중앙값은 안내에 쓰지 않음)")
    print(f"- 균형 정확도 {pa['balanced']} (바른 자세 유지 {pa['upright_kept']}, 기운 자세 검출 {pa['tilt_caught']})")
    for k, c in pv["cuts"].items():
        print(f"- 답변 안내 {k}: {c['cut']} (정확도 {c['balanced']}, 같은 정확도 범위 {c['tied_from']}~{c['tied_to']}, 바른 구간 최대 {c['upright_max']}, tilt 구간 최소 {c['tilt_min']})")
    print("\n## v2 자세: 녹화 하나씩 빼고 시험\n")
    print(table(pv["leave_one_out"], ["recording", "t_shoulder", "t_head_frame", "balanced", "upright_kept", "tilt_caught"]))
    print(f"\n평소 속도(제외 표시 녹화 빼고): 프레임당 {out['speed_usual']['frame_ms_avg']}ms, {out['speed_usual']['fps']} fps")
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "thresholds.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\nresults/thresholds.json 저장")


if __name__ == "__main__":
    main()
