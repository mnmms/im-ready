"""Agreement between feedback raters per criterion (F4-1): the person, Gemini, the Claude agent and gpt-4o-mini.

Run from the repo root after the ratings are saved under results/ratings/:

    uv run python model-labs/practice-feedback/agreement.py

results/ratings/<rater>.json holds {"scores": {"F01": {"specificity": 4, ..., "intent_hit": true}}}. The page export
is saved under a label such as human-a. QWK and the counts come from the F8-1 script, so both studies use one formula.
A rater whose mean is clearly above the others (gpt-4o-mini also writes the feedback) is self-preference, not quality.
Writes results/agreement.json.
"""
import importlib.util
import json
import statistics
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("f8_agreement", ROOT / "model-labs/rubric/scorer-comparison/agreement.py")
f8 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(f8)

_doc = json.loads((HERE / "criteria.json").read_text(encoding="utf-8"))
CRITERIA = [c["id"] for c in _doc["scores"]]
CHECKS = [c["id"] for c in _doc["checks"]]


def main() -> None:
    raters = {}
    for f in sorted((HERE / "results" / "ratings").glob("*.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        raters[f.stem] = doc.get("data", doc)["scores"]

    def column(name, criterion):
        return {label: int(v[criterion]) for label, v in raters[name].items() if v.get(criterion)}

    out = {"raters": {}, "pairs": {}}
    for name, s in raters.items():
        out["raters"][name] = {"rated": len(s),
                               "mean": {c: round(statistics.mean(col.values()), 2) if (col := column(name, c)) else None
                                        for c in CRITERIA},
                               **{k: f"{sum(v[k] for v in s.values() if v.get(k) is not None)}"
                                     f"/{sum(v.get(k) is not None for v in s.values())}" for k in CHECKS}}
    for a, b in combinations(raters, 2):
        both = set(raters[a]) & set(raters[b])
        out["pairs"][f"{a} vs {b}"] = {**{c: f8.compare(column(a, c), column(b, c)) for c in CRITERIA},
                                      **{f"{k}_same": f"{sum(raters[a][i].get(k) == raters[b][i].get(k) for i in both)}/{len(both)}"
                                         for k in CHECKS}}

    (HERE / "results" / "agreement.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for name, r in out["raters"].items():
        print(f"{name} ({r['rated']}개) 평균 {r['mean']}", " ".join(f"{k} {r[k]}" for k in CHECKS))
    for pair, p in out["pairs"].items():
        print(pair, " | ".join(f"{c} 일치 {p[c]['exact']}/{p[c]['n']} ±1 {p[c]['within1']} QWK {p[c]['qwk']}" for c in CRITERIA),
              "|", " ".join(f"{k} 같음 {p[k + '_same']}" for k in CHECKS))


if __name__ == "__main__":
    main()
