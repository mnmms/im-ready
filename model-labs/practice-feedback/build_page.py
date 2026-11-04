"""Builds page.html, the person's blind rating page for the practice feedback (F4-1).

    uv run python model-labs/practice-feedback/build_page.py

Open page.html in a browser. Scores stay in that browser (localStorage) until "JSON 내보내기", whose file goes to
results/ratings/human-<label>.json for agreement.py. The page gets items.json and criteria.json only, never key.json.

Calibration (v1 -> v1.1): the person's v1 scores (results/ratings-v1/human-a.json) are filled in as a start, and for
those items only, the v1 AI judgments are shown on request. Items where the person was 2+ above both Claude and Gemini
are marked to look at again. Items the person has not rated yet never show AI judgments.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
sys.path.insert(0, str(ROOT / "backend"))

from app import rubric  # noqa: E402

items = json.loads((HERE / "items.json").read_text(encoding="utf-8"))
for item in items:
    c = rubric.competency(item["job"], item["competency_id"])
    item["competency"] = {"name": c["name"], "definition": c["definition"], "anchors": c["anchors"]}
V1 = HERE / "results" / "ratings-v1"
AI = {"Claude": "agent-claude", "Gemini": "gemini-3.1-pro-preview", "GPT": "gpt-gpt-4o-mini"}
human = json.loads((V1 / "human-a.json").read_text(encoding="utf-8"))["scores"] if (V1 / "human-a.json").exists() else {}
ai = {name: json.loads((V1 / f"{f}.json").read_text(encoding="utf-8"))["scores"] for name, f in AI.items()
      if (V1 / f"{f}.json").exists()}
CRIT = ["specificity", "faithfulness", "actionability", "relevance", "comparison"]


def far_above(label):
    h, c, g = human[label], ai.get("Claude", {}).get(label, {}), ai.get("Gemini", {}).get(label, {})
    return any(h.get(k) and c.get(k) and g.get(k) and h[k] - (c[k] + g[k]) / 2 >= 2 for k in CRIT)


data = {"items": [i for i in items if i["feedback"]],
        "criteria": json.loads((HERE / "criteria.json").read_text(encoding="utf-8")),
        "prefill": human,
        "v1_ai": {label: {name: s[label] for name, s in ai.items() if label in s} for label in human},
        "revisit": sorted(label for label in human if ai and far_above(label))}
page = (HERE / "page.template.html").read_text(encoding="utf-8")
(HERE / "page.html").write_text(page.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")),
                                encoding="utf-8")
print(f"wrote page.html ({len(data['items'])} items, prefilled {len(human)}, revisit {len(data['revisit'])})")
