"""Sample answer recordings (F3-2): make the TTS recordings listed in delivery.json, then check that each one
shows its style in the voice metrics (F3-3) after the service STT (F2-4).

Run from the repo root (needs OPENAI_API_KEY in .env):

    uv run python data/samples/score-delivery-samples/make_audio.py           # make missing TTS files, then check every file
    uv run python data/samples/score-delivery-samples/make_audio.py --check   # check only, e.g. after adding human recordings

TTS is tts-1 with the alloy voice, the service TTS (PRD 7번). Fillers are written into the text, speed uses the
TTS speed option, and pauses are silence put between sentences. Tremor cannot be made with TTS, so those files
are human recordings (README.md); they stay out of git (.gitignore) and only their numbers go in results/.
Files are saved as audio/<id>.webm, the format the answer API receives.
run_logs writes are turned off so the shared DB only holds service calls.
"""
import argparse
import asyncio
import json
import logging
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

import av  # noqa: E402
import numpy as np  # noqa: E402
import parselmouth  # noqa: E402
from dotenv import load_dotenv  # noqa: E402
from openai import AsyncOpenAI  # noqa: E402

from app import run_log  # noqa: E402
from app.audio import decode_audio  # noqa: E402
from app.metrics import compute_metrics  # noqa: E402
from app.stt import transcribe  # noqa: E402

load_dotenv(ROOT / ".env")
HERE = Path(__file__).parent
AUDIO = HERE / "audio"
RESULT = HERE / "results" / "check.json"
TTS_MODEL, TTS_VOICE = "tts-1", "alloy"
OPUS_RATE = 48000   # libopus only encodes 8/12/16/24/48 kHz; 48 kHz is what Chrome's MediaRecorder writes
_SENTENCE = re.compile(r"(?<=[.?!])\s+")


def _no_db(row):
    raise RuntimeError("run_logs is off for sample recordings")


async def _speak(client: AsyncOpenAI, item: dict, text: str) -> tuple[np.ndarray, int]:
    # tts-1 says "음"/"어" so briefly that whisper drops every one, so filler items name gpt-4o-mini-tts
    extra = {"instructions": item["instructions"]} if "instructions" in item else {}
    res = await client.audio.speech.create(model=item.get("tts_model", TTS_MODEL), voice=TTS_VOICE, input=text,
                                           speed=item["speed"], response_format="wav", **extra)
    return decode_audio(res.content)


async def make(client: AsyncOpenAI, item: dict, transcript: str) -> tuple[np.ndarray, int]:
    text = item.get("text", transcript)
    if item["style"] != "pause":
        return await _speak(client, item, text)
    parts = [await _speak(client, item, s) for s in _SENTENCE.split(text)]
    rate = parts[0][1]
    gap = np.zeros(int(rate * item["pause_sec"]), dtype=np.float32)
    joined = [x for samples, _ in parts for x in (samples, gap)][:-1]
    return np.concatenate(joined), rate


def save_webm(samples: np.ndarray, rate: int, path: Path) -> None:
    frame = av.AudioFrame.from_ndarray(samples.astype(np.float32).reshape(1, -1), format="flt", layout="mono")
    frame.sample_rate = rate
    resampler = av.AudioResampler(format="s16", layout="mono", rate=OPUS_RATE, frame_size=960)   # 20 ms frames
    with av.open(str(path), "w", format="webm") as out:
        stream = out.add_stream("libopus", rate=OPUS_RATE, layout="mono")
        for f in resampler.resample(frame) + resampler.resample(None):
            out.mux(stream.encode(f))
        out.mux(stream.encode(None))


async def measure(client: AsyncOpenAI, path: Path) -> dict:
    data = path.read_bytes()
    tr = await transcribe(data, client)
    samples, rate = decode_audio(data)
    snd = parselmouth.Sound(samples.astype(np.float64), sampling_frequency=rate)
    return {"seconds": round(len(samples) / rate, 1), "text": tr["text"],
            "metrics": compute_metrics(tr["words"], snd)}


def judge(item: dict, got: dict, done: dict) -> list[str]:
    """Each expectation that failed, as a short reason. Empty when the recording shows its style."""
    m, e, fails = got["metrics"], item["expect"], []
    ref = done.get(item.get("ref", ""), {}).get("metrics")
    fillers, wpm = m["filler_words"]["count"], m["speech_rate_wpm"]
    if "filler_max" in e and fillers > e["filler_max"]:
        fails.append(f"습관어 {fillers}번 > {e['filler_max']}")
    if "filler_min" in e and fillers < e["filler_min"]:
        fails.append(f"습관어 {fillers}번 < {e['filler_min']}")
    if "pause_count_min" in e and m["pauses"]["count"] < e["pause_count_min"]:
        fails.append(f"쉼 {m['pauses']['count']}번 < {e['pause_count_min']}")
    if "pause_max_sec_min" in e and m["pauses"]["max_sec"] < e["pause_max_sec_min"]:
        fails.append(f"가장 긴 쉼 {m['pauses']['max_sec']}초 < {e['pause_max_sec_min']}")
    for key, op in (("wpm_vs_ref_min", min), ("wpm_vs_ref_max", max)):
        if key in e:
            if not ref:
                fails.append(f"비교할 {item['ref']} 없음")
                continue
            ratio = round(wpm / ref["speech_rate_wpm"], 2)
            got[f"wpm_vs_{item['ref']}"] = ratio
            if (op is min and ratio < e[key]) or (op is max and ratio > e[key]):
                fails.append(f"말 속도 비율 {ratio}")
    if e.get("tremor_above_ref"):
        if not ref or not ref["tremor"] or not m["tremor"]:
            fails.append("떨림 값을 비교할 수 없음")
        elif not (m["tremor"]["jitter_pct"] > ref["tremor"]["jitter_pct"]
                  or m["tremor"]["shimmer_pct"] > ref["tremor"]["shimmer_pct"]):
            fails.append("떨림(jitter·shimmer)이 기준 녹음보다 크지 않음")
    return fails


async def main(check_only: bool) -> None:
    run_log._insert = _no_db
    logging.getLogger("app.run_log").setLevel(logging.ERROR)
    client = AsyncOpenAI()
    answers = {a["id"]: a for a in json.loads((HERE / "answers.json").read_text(encoding="utf-8"))}
    plan = json.loads((HERE / "delivery.json").read_text(encoding="utf-8"))
    AUDIO.mkdir(exist_ok=True)
    done: dict[str, dict] = {}
    for item in plan:
        path = AUDIO / f"{item['id']}.webm"
        if item["method"] == "tts" and not path.exists() and not check_only:
            samples, rate = await make(client, item, answers[item["base"]]["transcript"])
            save_webm(samples, rate, path)
            print(f"made {path.name}")
        other = [p for p in AUDIO.glob(f"{item['id']}.*") if p.suffix != ".webm"]
        if not path.exists() and other:   # a phone recording (.m4a etc.): the service STT expects webm
            save_webm(*decode_audio(other[0].read_bytes()), path)
            print(f"converted {other[0].name} -> {path.name}")
        if not path.exists():
            print(f"skip {item['id']}: no recording yet")
            continue
        got = await measure(client, path)
        got["fails"] = judge(item, got, done)
        got["ok"] = not got["fails"]
        done[item["id"]] = {"style": item["style"], "base": item["base"], **got}
        m = got["metrics"]
        print(f"{'ok  ' if got['ok'] else 'FAIL'} {item['id']}: {got['seconds']}s, {m['speech_rate_wpm']} wpm, "
              f"쉼 {m['pauses']['count']}, 습관어 {m['filler_words']['count']}, 떨림 {m['tremor']} {got['fails']}")
    RESULT.parent.mkdir(exist_ok=True)
    RESULT.write_text(json.dumps(done, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{sum(d['ok'] for d in done.values())}/{len(done)} ok -> {RESULT.relative_to(ROOT)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="only measure the recordings that exist")
    asyncio.run(main(parser.parse_args().check))
