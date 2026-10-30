"""Practice feedback experiment (F4-1): fake answers -> evaluate_answer() -> feedback, with timings and quote checks.

Run from the repo root (needs OPENAI_API_KEY in .env):

    uv run python model-labs/practice-feedback/run.py

Items
- single (30): the F3-2 sample answers (data/samples/score-delivery-samples/answers.json), first attempt
- retry (20): the same question answered again one anchor higher (1 -> 3, 3 -> 5). The previous attempt is the lower
  answer with its own evaluation and feedback, so `previous_attempt` and the comparison line are exercised
Each item gets one persona for rating (alternating) and the other persona too, for the persona check.

Writes results/feedback.json (everything, incl. the neutral version and timings), results/metrics.json (the numbers
for the notes) and items.json + key.json (blind material for the page and the model raters). The text samples have
no audio, so STT is not in the timings (F2-5 measured it) and voice tips never trigger. run_logs rows are kept in
memory instead of the shared DB.
"""
import asyncio
import json
import os
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from dotenv import load_dotenv  # noqa: E402
from openai import AsyncOpenAI  # noqa: E402

from app import run_log  # noqa: E402
from app.errors import ApiError  # noqa: E402
from app.evaluation import _quoted, evaluate_answer  # noqa: E402
from app.practice_feedback import (FEEDBACK_PROMPT_VERSION, change_text, neutral_feedback, previous_summary,  # noqa: E402
                                   reword_feedback)

load_dotenv(ROOT / ".env")
HERE = Path(__file__).parent
ANSWERS = ROOT / "data" / "samples" / "score-delivery-samples" / "answers.json"
PERSONAS = ("friendly", "strict")
SEED = 41   # blind order of the labels


class Logs:
    """run_log writes go to a dict, so every node's duration and tokens can be read back per item."""

    def __init__(self):
        self.rows = {}

    def insert(self, row):
        rid = f"r{len(self.rows) + 1}"
        self.rows[rid] = dict(row)
        return rid

    def update(self, rid, row):
        self.rows[rid].update(row)


def p(values, q):
    return round(statistics.quantiles(values, n=100)[q - 1]) if len(values) > 1 else (values[0] if values else None)


async def timed(logs, coro):
    """Runs one node call and returns (result, its run_logs row)."""
    before = set(logs.rows)
    out = await coro
    (rid,) = set(logs.rows) - before
    return out, logs.rows[rid]


async def main() -> None:
    logs = Logs()
    run_log._insert, run_log._update = logs.insert, logs.update
    llm = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    answers = {a["id"]: a for a in json.loads(ANSWERS.read_text(encoding="utf-8"))}
    # one call at a time, so each duration is a single request's latency
    node = lambda coro: timed(logs, coro)  # noqa: E731
    evals = {aid: await node(evaluate_answer(a["job"], a["competency_id"], a["question"], a["transcript"], llm=llm))
             for aid, a in answers.items()}

    def stored(aid, feedback=None):
        ev, _ = evals[aid]
        return {"attempt_no": 1, "evaluation": {"star": ev["star"], "competency": ev["competency"]},
                "metrics": None, "feedback": feedback}

    async def feedback(item_id, a, previous):
        ev, ev_row = evals[a["id"]]
        evaluation = {"star": ev["star"], "competency": ev["competency"]}
        out = {"id": item_id, "answer_id": a["id"], "kind": "retry" if previous else "single",
               "previous_answer_id": previous and previous["answer_id"], "evaluation": evaluation,
               "ms": {"evaluation": ev_row["duration_ms"]}, "tokens": {"evaluation": ev_row["tokens"]}, "errors": []}
        try:
            neutral, row = await node(neutral_feedback(a["job"], a["competency_id"], a["question"], a["transcript"],
                                                       evaluation, None, previous and previous["row"], llm=llm))
            out.update(neutral=neutral, dropped_quotes=row["output_summary"]["dropped_quotes"])
            out["ms"]["feedback"], out["tokens"]["feedback"] = row["duration_ms"], row["tokens"]
            out["worded"] = {}
            for persona in PERSONAS:
                worded, row = await node(reword_feedback(neutral, persona, llm=llm))
                # what the user reads as the comparison: the code-made change plus the reworded guide reflection (v3)
                change = previous and change_text(previous["row"], evaluation)
                out["worded"][persona] = {**worded, "comparison": " ".join(filter(None, [change, worded.get("guide_reflection")])) or None}
                out["ms"][f"persona_{persona}"], out["tokens"][f"persona_{persona}"] = row["duration_ms"], row["tokens"]
                out[f"kept_neutral_{persona}"] = row["output_summary"]["kept_neutral"]
        except ApiError as e:   # counted, never silently left out of the numbers
            out["errors"].append(f"{e.code}: {e.message}")
        print(item_id, "error" if out["errors"] else "ok", flush=True)
        out["previous_attempt"] = previous_summary(previous and previous["row"])
        return out

    singles = [await feedback(aid, a, None) for aid, a in answers.items()]
    by_id = {s["answer_id"]: s for s in singles}
    pairs = [(f"{lo[:-1]}{lo[-1]}>{hi[-1]}", lo, hi) for lo in answers for hi in answers
             if lo[:-1] == hi[:-1] and (lo[-1], hi[-1]) in {("1", "3"), ("3", "5")}]
    retries = [await feedback(pid, answers[hi], {"answer_id": lo,
                                                  "row": stored(lo, {"guide": by_id[lo].get("neutral", {}).get("guide")})})
               for pid, lo, hi in pairs]
    items = [*singles, *retries]

    # blind labels and the persona each label is rated in
    order = list(range(len(items)))
    random.Random(SEED).shuffle(order)
    key, material = {}, []
    for n, i in enumerate(order, start=1):
        it, label = items[i], f"F{n:02d}"
        persona = PERSONAS[i % 2]
        it["label"], it["rated_persona"] = label, persona
        key[label] = it["id"]
        a = answers[it["answer_id"]]
        prev = it["previous_attempt"]
        material.append({
            "label": label, "job": a["job"], "competency_id": a["competency_id"], "question": a["question"],
            "transcript": a["transcript"], "evaluation": it["evaluation"],
            "previous": prev and {"transcript": answers[it["previous_answer_id"]]["transcript"],
                                  "guide": by_id[it["previous_answer_id"]]["neutral"]["guide"], **prev},
            "intent": a["why"], "feedback": it.get("worded", {}).get(persona),
        })
    material.sort(key=lambda m: m["label"])

    ok = [it for it in items if not it["errors"]]
    total = [sum(v for k, v in it["ms"].items() if not k.startswith("persona_")) + it["ms"][f"persona_{it['rated_persona']}"]
             for it in ok]
    nodes = {k: [it["ms"][k] for it in ok] for k in ("evaluation", "feedback", "persona_friendly", "persona_strict")}
    tokens = [sum((it["tokens"][k] or {}).get("total_tokens", 0) for k in ("evaluation", "feedback")) for it in ok]
    strengths = sum(len(it["neutral"]["strengths"]) for it in ok)
    quotes_ok = sum(_quoted(s["quote"], answers[it["answer_id"]]["transcript"])
                    for it in ok for s in it["neutral"]["strengths"])
    metrics = {
        "items": len(items), "single": len(singles), "retry": len(retries), "errors": len(items) - len(ok),
        "prompt_version": FEEDBACK_PROMPT_VERSION, "llm_model": os.getenv("LLM_MODEL") or "gpt-4o-mini",
        "latency_ms": {"evaluation+feedback+persona": {"p50": p(total, 50), "p95": p(total, 95), "max": max(total)},
                       **{k: {"p50": p(v, 50), "p95": p(v, 95)} for k, v in nodes.items()}},
        "tokens_per_item_eval+feedback": {"mean": round(statistics.mean(tokens))},
        "quotes": {"dropped": sum(it["dropped_quotes"] for it in ok), "kept": strengths, "kept_in_transcript": quotes_ok},
        "no_strength": sum(not it["neutral"]["strengths"] for it in ok),
        "improvements_per_item": dict(sorted({n: sum(len(it["neutral"]["improvements"]) == n for it in ok)
                                              for n in range(4)}.items())),
        "comparison_written": {"retry": sum(it["neutral"]["comparison"] is not None for it in ok if it["kind"] == "retry"),
                               "single": sum(it["neutral"]["comparison"] is not None for it in ok if it["kind"] == "single")},
        "kept_neutral_wording": {pn: sum(it[f"kept_neutral_{pn}"] for it in ok) for pn in PERSONAS},
        "note": "text samples, no STT; one call at a time",
    }

    write = lambda name, obj: (HERE / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")  # noqa: E731
    (HERE / "results").mkdir(exist_ok=True)
    write("results/feedback.json", items)
    write("results/metrics.json", metrics)
    write("items.json", material)
    write("key.json", {"note": "채점을 마치기 전에 열지 않는다. label -> item id (answer id, 다시 말하기는 '<id>1>3')",
                       "key": dict(sorted(key.items()))})
    print(json.dumps(metrics, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
