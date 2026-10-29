"""Blind rating of the 30 sample answers by a Gemini model (F8-5, REQ-13).

Run from the repo root (needs GEMINI_API_KEY in .env):

    uv run python model-labs/rubric/scorer-comparison/rate_with_gemini.py [--model gemini-3.1-pro-preview]

Gets the same material as the scoring page and the Claude agent: the scoring rules, the competency's
definition, indicators, counter-indicators and anchors, the question and the transcript. The answer ids,
`expected`, `why` and the gpt-4o-mini scores never reach the model. Answers are sent under their page
labels (S01 ...) in key.json order. Writes results/ratings/gemini-<model>.json for agreement.py.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).parent
sys.path.insert(0, str(ROOT / "backend"))

from app import rubric  # noqa: E402

ANSWERS = ROOT / "data" / "samples" / "score-delivery-samples" / "answers.json"
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
JOB_NAMES = {"ai_engineer": "AI 엔지니어", "data_scientist": "데이터 사이언티스트"}

SYSTEM = """너는 경험면접 답변을 채점하는 면접관이다. 주어진 역량 하나의 BARS 기준으로 답변 하나를 1~5점으로 채점한다.
채점 원칙을 따르고, 앵커 1·3·5점 문장과 행동지표·반증지표를 기준으로 판단한다. 답변에 없는 내용을 추측해 보태지 않는다.
JSON으로만 답한다: {"score": 1~5 정수, "memo": "점수 근거 한두 문장"}"""


def load_env() -> None:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            k, _, v = line.partition("=")
            if k.strip() and not k.startswith("#"):
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def prompt(item: dict, job: dict) -> str:
    c = job["competencies"][item["competency_id"]]
    lines = [f"직무: {JOB_NAMES[item['job']]}", "", "채점 원칙:", *[f"- {r}" for r in job["scoring_rules"]], "",
             f"역량: {c['name']}", f"정의: {c['definition']}", "행동지표:", *[f"- {t}" for t in c["indicators"]],
             "반증지표:", *[f"- {t}" for t in c["counter_indicators"]], "앵커:",
             *[f"- {p}점: {t}" for p, t in sorted(c["anchors"].items())], "",
             f"질문: {item['question']}", "", f"답변(음성 전사):\n{item['transcript']}"]
    return "\n".join(lines)


def call(model: str, key: str, text: str) -> dict:
    body = {"systemInstruction": {"parts": [{"text": SYSTEM}]},
            "contents": [{"role": "user", "parts": [{"text": text}]}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    req = urllib.request.Request(API.format(model=model), data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                out = json.loads(r.read())
            return json.loads(out["candidates"][0]["content"]["parts"][-1]["text"])
        except (urllib.error.HTTPError, urllib.error.URLError, KeyError, json.JSONDecodeError) as e:
            if attempt == 2:
                raise
            print(f"  retry after {type(e).__name__}", file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("unreachable")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="gemini-3.1-pro-preview")   # gemini-2.5-pro is listed but answers 404 (26.10.28)
    args = ap.parse_args()
    load_env()
    key = os.environ["GEMINI_API_KEY"]

    label_of = {aid: sid for sid, aid in json.loads((HERE / "key.json").read_text(encoding="utf-8"))["key"].items()}
    items = sorted(({"sid": label_of[a["id"]], "job": a["job"], "competency_id": a["competency_id"],
                     "question": a["question"], "transcript": a["transcript"]}
                    for a in json.loads(ANSWERS.read_text(encoding="utf-8"))), key=lambda i: i["sid"])
    jobs = {j: rubric.load(j) for j in rubric.JOBS}
    for j in jobs.values():
        j["competencies"] = {c["id"]: c for c in j["competencies"]}

    scores = {}
    for item in items:
        r = call(args.model, key, prompt(item, jobs[item["job"]]))
        scores[item["sid"]] = {"score": int(r["score"]), "memo": r.get("memo", "")}
        print(item["sid"], scores[item["sid"]]["score"])

    out = {"rater": f"gemini-{args.model.removeprefix('gemini-')}", "kind": "model (사람 채점 아님)",
           "note": f"{args.model}, temperature 0, 1회. 페이지와 같은 자료만 받고 의도 점수·AI 점수 없이 채점 "
                   f"(rate_with_gemini.py)",
           "rubric_versions": {j: jobs[j]["version"] for j in jobs}, "scores": scores}
    path = HERE / "results" / "ratings" / f"{out['rater']}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
