"""LLM BARS scoring check (F3-4): fake answers written for a target score -> evaluate_answer() several times each.

Run from the repo root (needs OPENAI_API_KEY in .env):

    uv run python model-labs/rubric/llm-scoring/run.py            # 3 runs per answer
    uv run python model-labs/rubric/llm-scoring/run.py --runs 1
    uv run python model-labs/rubric/llm-scoring/run.py --answers data/samples/score-delivery-samples/answers.json --out samples30.json

answers.json holds fake spoken answers written to hit anchor 1, 3 or 5, plus edge cases (hypothetical answer,
team-only answer, a scoring request inside the answer). This is a quick sanity check of the prompt, not the
REQ-13 human-agreement study (F8). run_logs writes are turned off so the shared DB only holds service calls.
"""
import argparse
import asyncio
import json
import logging
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

from dotenv import load_dotenv  # noqa: E402
from openai import AsyncOpenAI  # noqa: E402

from app import run_log  # noqa: E402
from app.evaluation import evaluate_answer  # noqa: E402

load_dotenv(ROOT / ".env")
HERE = Path(__file__).parent


def _no_db(row):
    raise RuntimeError("run_logs is off in experiments")


async def main(runs: int, answers_path: Path, out_name: str) -> None:
    run_log._insert = _no_db
    logging.getLogger("app.run_log").setLevel(logging.ERROR)
    llm = AsyncOpenAI()
    answers = json.loads(answers_path.read_text(encoding="utf-8"))
    out = []
    for a in answers:
        results = [await evaluate_answer(a["job"], a["competency_id"], a["question"], a["transcript"], llm=llm)
                   for _ in range(runs)]
        scores = [r["competency"]["score"] for r in results]
        last = results[-1]
        out.append({"id": a["id"], "expected": a["expected"], "scores": scores, "results": results})
        star = "".join(k.upper() if v else "-" for k, v in last["star"].items())
        print(f"{a['id']:<18} 기대 {a['expected']}  점수 {scores}  STAR {star}  근거 {len(last['competency']['evidence'])}개")
        print(f"{'':<18} {last['competency']['comment']}")

    exact = sum(Counter(o["scores"]).most_common(1)[0][0] == o["expected"] for o in out)
    within1 = sum(abs(Counter(o["scores"]).most_common(1)[0][0] - o["expected"]) <= 1 for o in out)
    stable = sum(len(set(o["scores"])) == 1 for o in out)
    print(f"\n최빈 점수 = 기대 {exact}/{len(out)}, ±1 이내 {within1}/{len(out)}, {runs}회 모두 같은 점수 {stable}/{len(out)}")
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / out_name).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--answers", type=Path, default=HERE / "answers.json",
                        help="answers file, e.g. data/samples/score-delivery-samples/answers.json (F3-2)")
    parser.add_argument("--out", default="scores.json", help="file name under results/")
    args = parser.parse_args()
    asyncio.run(main(args.runs, args.answers, args.out))
