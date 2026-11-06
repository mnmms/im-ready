"""Does a vocabulary in the whisper-1 prompt fix term errors without losing fillers? (README.md)

  uv run --env-file <.env> python model-labs/stt-model-compare/prompt_terms.py --audio-dir <webm folder> --refs model-labs/stt-model-compare/refs

The vocabulary is taken from the scripts themselves, so this is an upper bound: a real session only has the terms
of the resume and the posting. Baseline is the filler prompt run in raw/whisper-1.json.
"""
import argparse
import json
import os
import sys
from pathlib import Path

from openai import OpenAI

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from report import cer, fillers, references, terms_found, FILLER_PROMPT, TERMS  # noqa: E402

VOCABULARY = ("추천 API, 트래픽, 모델 로딩, AUC, 이탈 예측, 영업팀, 막대그래프, 수요예측, 간헐적 수요, baseline, LSTM, 롤링 검증, "
              "시계열, 후보정, 품목별, 평균 절대 백분율 오차, Python, Spark, 병렬화, 이관, 배치, 재현성, 발주")
VARIANTS = {"습관어 뒤 용어": f"{FILLER_PROMPT} {VOCABULARY}", "용어 뒤 습관어": f"{VOCABULARY}. {FILLER_PROMPT}"}
RECORDINGS = ["problem", "modeling", "performance", "a_filler", "b_filler", "b_filler_soft"]
REPEAT = 2


def leaked(ref, text):
    """Vocabulary items in the transcript that were never said: the prompt copied into the output."""
    squeezed_ref, squeezed = ref.replace(" ", "").lower(), text.replace(" ", "").lower()
    items = [v.replace(" ", "").lower() for v in VOCABULARY.split(", ")]
    return sum(i in squeezed and i not in squeezed_ref for i in items)


def score(name, ref, text):
    return {"cer": round(cer(ref, text), 4), "fillers": fillers(text), "terms": terms_found(name, text), "leaked": leaked(ref, text), "text": text}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio-dir", type=Path, required=True)
    ap.add_argument("--refs", type=Path, required=True)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    refs = references(args.refs)
    client = OpenAI(api_key=os.getenv("STT_API_KEY") or os.getenv("OPENAI_API_KEY"))

    base = {r["recording"]: r["text"] for r in json.loads((HERE / "raw/whisper-1.json").read_text(encoding="utf-8"))["runs"] if r["repeat"] == 1}
    out = {"vocabulary": VOCABULARY, "baseline": {n: score(n, refs[n], base[n]) for n in RECORDINGS}, "variants": {}}
    for variant, prompt in VARIANTS.items():
        rows = {}
        for name in RECORDINGS:
            runs = []
            for _ in range(REPEAT):
                with open(args.audio_dir / f"{name}.webm", "rb") as f:
                    runs.append(client.audio.transcriptions.create(model="whisper-1", file=f, language="ko", prompt=prompt).text)
            rows[name] = score(name, refs[name], runs[0]) | {"identical": runs[0] == runs[1]}
        out["variants"][variant] = rows
    (HERE / "prompt_terms.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print("| 녹음 | 습관어 정답 | 기준 | " + " | ".join(VARIANTS) + " |\n|---|---|---|---|---|")
    for name in RECORDINGS:
        cells = [out["baseline"][name]] + [out["variants"][v][name] for v in VARIANTS]
        print(f"| {name} | {fillers(refs[name])} | " + " | ".join(f"{c['cer']:.1%} / 습관어 {c['fillers']} / 용어 {c['terms']}/{len(TERMS.get(name, []))} / 유출 {c['leaked']}" for c in cells) + " |")
    for v, rows in out["variants"].items():
        print(v, "전사 2회 동일:", sum(r["identical"] for r in rows.values()), "/", len(rows))


if __name__ == "__main__":
    main()
