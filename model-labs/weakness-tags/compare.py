"""Compare run*.json against reference-labels.json (tag accuracy, run-to-run stability, latency) and scores against
earlier evaluation runs in model-labs/rubric/llm-scoring/results/. Ambiguous (answer, tag) pairs are left out.

    python model-labs/weakness-tags/compare.py run2.json run3.json
"""
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
SCORING = HERE.parent / "rubric" / "llm-scoring" / "results"
THRESHOLDS = (0.5, 0.7, 0.9)


def load(path: Path):
    return {o["id"]: o for o in json.loads(path.read_text(encoding="utf-8"))}


def key(tag: str) -> str:
    return tag.split(".", 1)[1]


def picked(o: dict, method: str) -> set[str]:
    if method == "mini":
        return {key(t) for t in o["mini"]["tags"]}
    cut = float(method.split("@")[1])
    return {key(t) for t, p in o["decisions"]["probabilities"].items() if p is not None and p >= cut}


def accuracy(run: dict, method: str, ref: dict) -> dict:
    tp = fp = fn = 0
    fp5 = 0
    for i, o in run.items():
        skip = set(ref["ambiguous"].get(i, []))
        got, want = picked(o, method) - skip, set(ref["labels"][i])
        tp, fp, fn = tp + len(got & want), fp + len(got - want), fn + len(want - got)
        fp5 += len(got - want) if o["expected"] == 5 else 0
    p, r = tp / ((tp + fp) or 1), tp / ((tp + fn) or 1)
    return {"precision": p, "recall": r, "f1": 2 * p * r / ((p + r) or 1), "fp": fp, "fn": fn, "fp_on_5": fp5}


def agreement(a: dict, b: dict, method: str) -> float:
    """Share of (answer, tag) decisions that are the same in two runs."""
    same = total = 0
    for i, o in a.items():
        tags = {key(t) for t in o["decisions"]["probabilities"]}
        x, y = picked(o, method), picked(b[i], method)
        same += sum((t in x) == (t in y) for t in tags)
        total += len(tags)
    return same / total


def main(names: list[str]) -> None:
    ref = json.loads((HERE / "reference-labels.json").read_text(encoding="utf-8"))
    runs = [load(HERE / "results" / n) for n in names]
    methods = ["mini", *(f"decisions@{t}" for t in THRESHOLDS)]

    print("## 태그 정확도 (참고 라벨 대비, 실행별)")
    for m in methods:
        for n, run in zip(names, runs):
            a = accuracy(run, m, ref)
            print(f"{m:<15} {n:<10} 정밀도 {a['precision']:.2f}  재현율 {a['recall']:.2f}  F1 {a['f1']:.2f}  "
                  f"오탐 {a['fp']} (5점 답변 {a['fp_on_5']})  누락 {a['fn']}")
    if len(runs) > 1:
        print("\n## 실행 간 일치율 (답변×태그 판단이 두 실행에서 같은 비율)")
        for m in methods:
            print(f"{m:<15} {agreement(runs[0], runs[1], m):.3f}")
    print("\n## 지연 (태그 호출 한 번, ms)")
    for m in ("mini", "decisions"):
        ms = [o[m]["ms"] for run in runs for o in run.values()]
        print(f"{m:<10} 중앙값 {statistics.median(ms):.0f}  최대 {max(ms)}")

    print("\n## 점수 (평가 호출)")
    expected = {i: o["expected"] for i, o in runs[0].items()}
    base = {i: o["scores"][0] for i, o in load(SCORING / "base-v1.json").items()}
    rows = [("samples30 (v1, 3회 최빈)", {i: Counter(o["scores"]).most_common(1)[0][0]
                                        for i, o in load(SCORING / "samples30.json").items()}),
            ("base-v1 (v1, 대조군)", base),
            ("v2 (스키마에 태그 1차)", {i: o["scores"][0] for i, o in load(SCORING / "weakness-tags-v2.json").items()}),
            ("v2b (스키마에 태그 2차)", {i: o["scores"][0] for i, o in load(SCORING / "weakness-tags-v2b.json").items()}),
            *((f"{n} (v1, 태그 분리)", {i: o["score"] for i, o in run.items()}) for n, run in zip(names, runs))]
    for name, s in rows:
        print(f"{name:<26} 기대와 일치 {sum(s[i] == expected[i] for i in s):>2}/30  "
              f"대조군과 다름 {sum(s[i] != base[i] for i in s):>2}  5점 기대 중 5점 {sum(s[i] == 5 for i in s if expected[i] == 5)}/10")


if __name__ == "__main__":
    main(sys.argv[1:] or ["run2.json", "run3.json"])
