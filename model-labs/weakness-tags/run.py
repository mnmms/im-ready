"""Weakness tag selection (F3-1 follow-up): score with the unchanged evaluation call, then pick weakness tags in a
separate call, two ways, on the same answers:

- mini: gpt-4o-mini chat call with a strict JSON schema; one check per tag (quote that covers it, then weak or not)
- decisions: OpenAI Decisions API (gpt-6-luna), one predicate question per tag, probability kept for thresholds

Both get the same input: competency, question, transcript and the evaluator's score and comment.
Run from the repo root (needs OPENAI_API_KEY):

    uv run --env-file <path to .env> python model-labs/weakness-tags/run.py

run_logs writes are turned off so the shared DB only holds service calls.
"""
import argparse
import asyncio
import json
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from openai import AsyncOpenAI  # noqa: E402

from app import rubric, run_log  # noqa: E402
from app.evaluation import evaluate_answer  # noqa: E402

HERE = Path(__file__).parent
MINI_MODEL = "gpt-4o-mini"
DECISIONS_MODEL = "gpt-6-luna"

MINI_PROMPT = """너는 면접 답변에서 약점을 표준 목록으로 표시한다. 점수는 이미 정해졌고 바꾸지 않는다.

- 답변 전사만 근거로 한다. 질문이나 평가자 코멘트에만 있는 내용은 답변에 있는 것이 아니다
- 목록의 항목은 약점이다. 항목마다 먼저 지원자가 그 약점을 피한 구절, 즉 그 약점과 반대되는 내용을 말한 답변 구절을
  covered_quote에 글자 그대로 옮긴다 (예: "baseline 비교가 없다"면 baseline과 비교한 구절). 없으면 null이다
- weak는 covered_quote가 null이고 답변에 그 약점이 실제로 나타날 때만 true다
- 확실하지 않으면 false다"""


def _context(a: dict, ev: dict) -> str:
    c = rubric.competency(a["job"], a["competency_id"])
    return (f"[역량] {c['name']}: {c['definition']}\n\n[질문]\n{a['question']}\n\n[답변 전사]\n{a['transcript']}\n\n"
            f"[평가자 판단] {ev['competency']['score']}점. {ev['competency']['comment']}")


def _tags(a: dict) -> list[dict]:
    return rubric.competency(a["job"], a["competency_id"])["weaknesses"]


async def tag_mini(llm: AsyncOpenAI, a: dict, ev: dict) -> dict:
    tags = _tags(a)
    item = {"type": "object", "additionalProperties": False, "required": ["id", "covered_quote", "weak"],
            "properties": {"id": {"type": "string", "enum": [t["id"] for t in tags]},
                           "covered_quote": {"type": ["string", "null"]}, "weak": {"type": "boolean"}}}
    schema = {"type": "object", "additionalProperties": False, "required": ["checks"],
              "properties": {"checks": {"type": "array", "items": item}}}
    listing = "\n".join(f"- {t['id']}: {t['label']}" for t in tags)
    t0 = time.perf_counter()
    res = await llm.chat.completions.create(
        model=MINI_MODEL, temperature=0,
        messages=[{"role": "system", "content": MINI_PROMPT},
                  {"role": "user", "content": f"{_context(a, ev)}\n\n[약점 목록]\n{listing}"}],
        response_format={"type": "json_schema", "json_schema": {"name": "weakness", "strict": True, "schema": schema}},
    )
    ms = round((time.perf_counter() - t0) * 1000)
    checks = json.loads(res.choices[0].message.content)["checks"]
    return {"tags": list(dict.fromkeys(c["id"] for c in checks if c["weak"])), "checks": checks, "ms": ms,
            "input_tokens": res.usage.prompt_tokens, "output_tokens": res.usage.completion_tokens}


async def tag_decisions(llm: AsyncOpenAI, a: dict, ev: dict) -> dict:
    questions = [{"type": "predicate", "name": t["id"],
                  "instructions": (f"지원자의 답변 전사에 다음 약점이 있다: {t['label']}. "
                                   "답변이 이 내용을 말했으면 거짓이다. 질문과 평가자 판단은 맥락일 뿐 근거가 아니다.")}
                 for t in _tags(a)]
    t0 = time.perf_counter()
    res = await llm.decisions.create(model=DECISIONS_MODEL, input=_context(a, ev), questions=questions)
    ms = round((time.perf_counter() - t0) * 1000)
    body = res.model_dump()
    probs = {x["name"]: x.get("probability") for x in body["answers"]}   # None for a refusal
    usage = body.get("usage") or {}
    return {"probabilities": probs, "ms": ms, "input_tokens": usage.get("input_tokens")}


async def main(answers_path: Path, out_name: str) -> None:
    run_log._insert = lambda row: (_ for _ in ()).throw(RuntimeError("run_logs is off in experiments"))
    logging.getLogger("app.run_log").setLevel(logging.ERROR)
    llm = AsyncOpenAI()
    out = []
    for a in json.loads(answers_path.read_text(encoding="utf-8")):
        ev = await evaluate_answer(a["job"], a["competency_id"], a["question"], a["transcript"], llm=llm)
        mini, dec = await asyncio.gather(tag_mini(llm, a, ev), tag_decisions(llm, a, ev))
        out.append({"id": a["id"], "expected": a["expected"], "score": ev["competency"]["score"],
                    "comment": ev["competency"]["comment"], "mini": mini, "decisions": dec})
        print(f"{a['id']:<8} 점수 {ev['competency']['score']}  mini {[t.split('.', 1)[1] for t in mini['tags']]}  "
              f"decisions {{{', '.join(f'{k.split('.', 1)[1]}: {v:.2f}' for k, v in dec['probabilities'].items() if v is not None)}}}")
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / out_name).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--answers", type=Path, default=ROOT / "data/samples/score-delivery-samples/answers.json")
    parser.add_argument("--out", default="run1.json", help="file name under results/")
    args = parser.parse_args()
    asyncio.run(main(args.answers, args.out))
