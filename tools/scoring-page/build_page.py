"""Sample answer scoring page: the F3-2 sample answers and the rubric anchors, without the intended scores.

Run from the repo root:

    uv run python tools/scoring-page/build_page.py

Writes page.html (published as a claude.ai artifact, see README) and model-labs/rubric/scorer-comparison/key.json (label -> answer
id, read by the F8-1 agreement script). The answer ids (ai-ps-3 ...) end in the intended score, so the page shows only "답변 01" ... in a fixed
shuffled order; `expected` and `why` never reach the page. The order is seeded so a rebuild keeps the labels.
"""
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app import rubric  # noqa: E402

HERE = Path(__file__).parent
KEY = ROOT / "model-labs" / "rubric" / "scorer-comparison" / "key.json"   # the F8-1 agreement script maps S01 ... back with it
ANSWERS = ROOT / "data" / "samples" / "score-delivery-samples" / "answers.json"
SEED = 281   # changing it relabels every answer and breaks ratings already saved
JOB_NAMES = {"ai_engineer": "AI 엔지니어", "data_scientist": "데이터 사이언티스트"}


def main() -> None:
    answers = json.loads(ANSWERS.read_text(encoding="utf-8"))
    order = list(range(len(answers)))
    random.Random(SEED).shuffle(order)
    items, key = [], {}
    for n, i in enumerate(order, start=1):
        a, label = answers[i], f"S{n:02d}"
        key[label] = a["id"]
        items.append({"sid": label, "job": a["job"], "competency_id": a["competency_id"],
                      "question": a["question"], "transcript": a["transcript"]})
    jobs = {}
    for job in rubric.JOBS:
        r = rubric.load(job)
        jobs[job] = {
            "name": JOB_NAMES[job], "rubric_version": r["version"], "rules": r["scoring_rules"],
            "competencies": {c["id"]: {"name": c["name"], "definition": c["definition"],
                                       "indicators": c["indicators"], "counter": c["counter_indicators"],
                                       "anchors": {str(p): t for p, t in c["anchors"].items()}}
                             for c in r["competencies"]},
        }
    data = json.dumps({"items": items, "jobs": jobs}, ensure_ascii=False).replace("</", "<\\/")
    page = (HERE / "page.template.html").read_text(encoding="utf-8").replace("__DATA__", data)
    (HERE / "page.html").write_text(page, encoding="utf-8")
    KEY.write_text(json.dumps({"seed": SEED, "key": key}, ensure_ascii=False, indent=1) + "\n",
                                   encoding="utf-8")
    print(f"page.html: {len(items)} answers, key.json written")


if __name__ == "__main__":
    main()
