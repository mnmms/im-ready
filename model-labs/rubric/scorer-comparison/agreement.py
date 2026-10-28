"""Agreement between raters, the intended scores and the AI (F8-1, REQ-13).

Run from the repo root after the ratings are saved under results/ratings/:

    uv run python model-labs/rubric/scorer-comparison/agreement.py

results/ratings/<rater>.json is one rater's document from tools/scoring-page ({"scores": {"S01": {"score": 3}}}),
saved under a label (human-a, agent-claude, ...), never under the viewer id. key.json maps S01 ... back to
the answer ids; the intended scores come from answers.json and the AI scores from the most common of the 3
gpt-4o-mini runs in model-labs/rubric/llm-scoring/results/samples30.json. Writes results/agreement.json.
"""
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).parent
ANSWERS = ROOT / "data" / "samples" / "score-delivery-samples" / "answers.json"
AI = ROOT / "model-labs" / "rubric" / "llm-scoring" / "results" / "samples30.json"


def qwk(a: list[int], b: list[int]) -> float | None:
    """Quadratic weighted kappa on the 1-5 scale (1 = same, 0 = chance)."""
    n = len(a)
    if n == 0:
        return None
    obs = [[0] * 5 for _ in range(5)]
    for x, y in zip(a, b):
        obs[x - 1][y - 1] += 1
    ha, hb = Counter(a), Counter(b)
    num = sum((i - j) ** 2 * obs[i][j] for i in range(5) for j in range(5))
    den = sum((i - j) ** 2 * ha[i + 1] * hb[j + 1] / n for i in range(5) for j in range(5))
    return round(1 - num / den, 3) if den else None


def compare(a: dict[str, int], b: dict[str, int]) -> dict:
    ids = sorted(set(a) & set(b))
    x, y = [a[i] for i in ids], [b[i] for i in ids]
    return {"n": len(ids),
            "exact": sum(p == q for p, q in zip(x, y)),
            "within1": sum(abs(p - q) <= 1 for p, q in zip(x, y)),
            "mean_diff": round(sum(p - q for p, q in zip(x, y)) / len(ids), 2) if ids else None,
            "qwk": qwk(x, y)}


def main() -> None:
    key = json.loads((HERE / "key.json").read_text(encoding="utf-8"))["key"]
    sid_of = {aid: sid for sid, aid in key.items()}
    expected = {sid_of[a["id"]]: a["expected"] for a in json.loads(ANSWERS.read_text(encoding="utf-8"))}
    ai = {sid_of[o["id"]]: Counter(o["scores"]).most_common(1)[0][0]
          for o in json.loads(AI.read_text(encoding="utf-8"))}
    raters = {}
    for f in sorted((HERE / "results" / "ratings").glob("*.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        doc = doc.get("data", doc)
        raters[f.stem] = {sid: int(v["score"]) for sid, v in doc["scores"].items() if v.get("score")}

    out = {"answers": len(key), "raters": {}, "pairs": {}, "ai_vs_expected": compare(ai, expected)}
    for name, s in raters.items():
        bands = {}
        for band in (1, 3, 5):
            ids = [i for i in s if expected[i] == band]
            bands[band] = {"n": len(ids), "exact": sum(s[i] == band for i in ids),
                           "scores": dict(sorted(Counter(s[i] for i in ids).items()))}
        out["raters"][name] = {"scored": len(s), "vs_expected": compare(s, expected), "vs_ai": compare(s, ai),
                               "by_expected_band": bands,
                               "off_by_2_from_ai": [{"sid": i, "answer": key[i], "rater": s[i], "ai": ai[i],
                                                     "expected": expected[i]} for i in sorted(s)
                                                    if abs(s[i] - ai[i]) >= 2]}
    for a, b in combinations(raters, 2):
        out["pairs"][f"{a} vs {b}"] = compare(raters[a], raters[b])

    (HERE / "results" / "agreement.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                                                    encoding="utf-8")
    a = out["ai_vs_expected"]
    print(f"AI(gpt-4o-mini 최빈) vs 의도: 일치 {a['exact']}/{a['n']}, ±1 {a['within1']}/{a['n']}, QWK {a['qwk']}")
    for name, r in out["raters"].items():
        e, v = r["vs_expected"], r["vs_ai"]
        print(f"{name} ({r['scored']}개): 의도와 일치 {e['exact']}, ±1 {e['within1']}, QWK {e['qwk']} | "
              f"AI와 일치 {v['exact']}, ±1 {v['within1']}, QWK {v['qwk']}, 평균 차(채점자-AI) {v['mean_diff']}")
        for band, b in r["by_expected_band"].items():
            print(f"  의도 {band}점: {b['exact']}/{b['n']} 일치, 준 점수 {b['scores']}")
    for pair, p in out["pairs"].items():
        print(f"{pair}: 일치 {p['exact']}/{p['n']}, ±1 {p['within1']}, QWK {p['qwk']}")


if __name__ == "__main__":
    main()
