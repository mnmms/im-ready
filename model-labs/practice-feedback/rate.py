"""Blind rating of the practice feedback by a model (F4-1), with the same material and criteria as the scoring page.

Run from the repo root after run.py:

    uv run python model-labs/practice-feedback/rate.py --rater gemini   # needs GEMINI_API_KEY
    uv run python model-labs/practice-feedback/rate.py --rater gpt      # needs OPENAI_API_KEY (gpt-4o-mini by default)
    uv run python model-labs/practice-feedback/rate.py --rater gpt --run 2   # repeat runs are saved as <name>-r2.json

The rater sees items.json only: question, the competency's anchors, transcript, evaluation, previous attempt, the
writer's intent and the feedback. The item ids (key.json), the persona and the other raters never reach it.
gpt-4o-mini also writes the feedback, so its ratings show self-preference, not an independent judgment.
Writes results/ratings/<rater>-<model>.json for agreement.py.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
sys.path.insert(0, str(ROOT / "backend"))

from dotenv import load_dotenv  # noqa: E402

from app import rubric  # noqa: E402

load_dotenv(ROOT / ".env")
CRITERIA = json.loads((HERE / "criteria.json").read_text(encoding="utf-8"))
DEFAULT_MODEL = {"gemini": "gemini-3.1-pro-preview", "gpt": "gpt-4o-mini"}
GEMINI_API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
STAR = {"s": "상황", "t": "과제", "a": "본인 행동", "r": "결과"}


def system_prompt() -> str:
    lines = ["너는 면접 연습 서비스의 피드백을 검토하는 평가자다. 지원자가 다시 답하기 전에 읽을 피드백 하나를 아래 기준으로 채점한다.",
             "답변과 평가 결과를 직접 읽고 판단한다. 피드백이 길거나 말투가 친절하다고 점수를 더 주지 않는다.",
             f"읽는 순서: {CRITERIA['read_order']}", ""]
    for c in CRITERIA["scores"]:
        lines.append(f"{c['id']} ({c['name']}, 1~5): {c['question']}")
        lines += [f"  {k}점: {v}" for k, v in c["anchors"].items()]
    for c in CRITERIA["checks"]:
        lines.append(f"{c['id']} ({c['name']}, true/false): {c['question']}")
    keys = ", ".join(f'"{c["id"]}": 1~5' for c in CRITERIA["scores"])
    checks = ", ".join(f'"{c["id"]}": true/false' for c in CRITERIA["checks"])
    lines += ["", f"JSON으로만 답한다: {{{keys}, {checks}, \"memo\": \"판단 근거 한두 문장\"}}",
              "comparison은 [이전 시도]가 없으면 null이다"]
    return "\n".join(lines)


def material(item: dict) -> str:
    c = rubric.competency(item["job"], item["competency_id"])
    e = item["evaluation"]
    star = ", ".join(f"{STAR[k]} {'있음' if v else '없음'}" for k, v in e["star"].items())
    lines = [f"[역량] {c['name']}: {c['definition']}", "[앵커]", *[f"{p}점: {t}" for p, t in sorted(c["anchors"].items())],
             "", f"[질문]\n{item['question']}", "", f"[답변 전사]\n{item['transcript']}", "",
             f"[평가 결과]\n점수: {e['competency']['score']}\nSTAR: {star}",
             "근거 문장:", *[f"- {q}" for q in e["competency"]["evidence"]], f"comment: {e['competency']['comment']}", "",
             f"[답변 작성 의도]\n{item['intent']}"]
    if item["previous"]:
        p = item["previous"]
        lines += ["", f"[이전 시도] {p['attempt']}회차, 점수 {p['score']}", p["transcript"], f"이전 가이드: {p['guide']}"]
    f = item["feedback"]
    lines += ["", "[피드백]", "강점:", *[f"- {s}" for s in f["strengths"]], "보완점:", *[f"- {s}" for s in f["improvements"]],
              f"가이드: {f['guide']}"]
    if item["previous"]:
        lines.append(f"이전 시도와 비교: {f['comparison']}")
    return "\n".join(lines)


def call_gemini(model: str, system: str, text: str) -> dict:
    body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": text}]}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    req = urllib.request.Request(GEMINI_API.format(model=model), data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                out = json.loads(r.read())
            return json.loads(out["candidates"][0]["content"]["parts"][-1]["text"])
        except (urllib.error.HTTPError, urllib.error.URLError, KeyError, json.JSONDecodeError) as e:
            if attempt == 5:
                raise
            # 429 (rate limit, e.g. runs in parallel) needs a much longer wait than a one-off error
            wait = 60 * (attempt + 1) if getattr(e, "code", None) == 429 else 5 * (attempt + 1)
            print(f"  retry in {wait}s after {type(e).__name__} {getattr(e, 'code', '')}", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError("unreachable")


def call_gpt(model: str, system: str, text: str) -> dict:
    from openai import OpenAI
    res = OpenAI(api_key=os.getenv("OPENAI_API_KEY")).chat.completions.create(
        model=model, temperature=0, response_format={"type": "json_object"},
        messages=[{"role": "system", "content": system}, {"role": "user", "content": text}])
    return json.loads(res.choices[0].message.content)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rater", choices=list(DEFAULT_MODEL), required=True)
    ap.add_argument("--model")
    ap.add_argument("--run", type=int, help="repeat number; each run is its own rater file, to see run-to-run agreement")
    args = ap.parse_args()
    model = args.model or DEFAULT_MODEL[args.rater]
    call = call_gemini if args.rater == "gemini" else call_gpt
    system = system_prompt()

    name = f"{args.rater}-{model.removeprefix('gemini-')}" + (f"-r{args.run}" if args.run else "")
    # each item is saved as it comes, so a stopped run continues where it stopped instead of starting over
    partial = HERE / "results" / "ratings-partial" / f"{name}.json"
    partial.parent.mkdir(parents=True, exist_ok=True)
    scores = json.loads(partial.read_text(encoding="utf-8")) if partial.exists() else {}
    for item in json.loads((HERE / "items.json").read_text(encoding="utf-8")):
        if not item["feedback"] or item["label"] in scores:   # failed generation, or rated before a stop
            continue
        r = call(model, system, material(item))
        scores[item["label"]] = {**{c["id"]: r.get(c["id"]) for c in CRITERIA["scores"]},
                                 **{c["id"]: r.get(c["id"]) for c in CRITERIA["checks"]}, "memo": r.get("memo", "")}
        if not item["previous"]:
            scores[item["label"]]["comparison"] = None
        print(item["label"], {k: v for k, v in scores[item["label"]].items() if k != "memo"}, flush=True)
        partial.write_text(json.dumps(scores, ensure_ascii=False), encoding="utf-8")

    out = {"rater": name, "kind": "model (사람 채점 아님)", "criteria_version": CRITERIA["version"],
           "note": f"{model}, temperature 0, {args.run or 1}회차. items.json의 자료만 받음 (rate.py)", "scores": scores}
    path = HERE / "results" / "ratings" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    partial.unlink()
    print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
