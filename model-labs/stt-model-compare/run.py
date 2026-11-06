"""Transcribe the fake-answer recordings with one STT candidate and save the raw results (README.md).

  python run.py <model> --audio-dir <dir with *.webm, or *.wav for the local models> --out raw --repeat 3

<model>: whisper-1, gpt-4o-mini-transcribe, or a key of LOCAL.
Standalone on purpose: the local models run on the GPU server, which has no checkout of this repository.
Time covers one transcription call only (upload included for the APIs, model load excluded for the local models).
"""
import argparse
import json
import os
import time
from pathlib import Path

# Same sentence as backend/app/stt.py FILLER_PROMPT; report.py asserts they match
PROMPT = "음, 어... 그러니까 음, 저는 어, 그 프로젝트에서 음... 리더를 맡았습니다."


def openai_backend(model):
    from openai import OpenAI

    client = OpenAI(api_key=os.getenv("STT_API_KEY") or os.getenv("OPENAI_API_KEY"))

    def run(path):
        with open(path, "rb") as f:
            if model != "whisper-1":   # the word timestamps option exists only on whisper-1
                return client.audio.transcriptions.create(
                    model=model, file=f, language="ko", prompt=PROMPT, response_format="json").text, []
            tr = client.audio.transcriptions.create(
                model=model, file=f, language="ko", prompt=PROMPT,
                response_format="verbose_json", timestamp_granularities=["word", "segment"])
        return tr.text, [{"word": w.word, "start": w.start, "end": w.end} for w in tr.words or []]

    return run


def load_wav(path):
    """16 kHz mono PCM wav -> float32 array. The local models get the webm decoded to wav, the server has no ffmpeg."""
    import wave

    import numpy as np

    with wave.open(str(path)) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16000, 1, 2), path
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768


def faster_whisper_backend(name):
    from faster_whisper import WhisperModel

    model = WhisperModel(name, device="cuda", compute_type="float16")

    def run(path):
        segments, _ = model.transcribe(load_wav(path), language="ko", initial_prompt=PROMPT, word_timestamps=True)
        segments = list(segments)   # transcribe() is lazy: the work happens here
        words = [{"word": w.word, "start": w.start, "end": w.end} for s in segments for w in s.words or []]
        return "".join(s.text for s in segments).strip(), words

    return run


def forced_aligner():
    """Word times from Qwen3-ForcedAligner for a transcript of any model; its time counts as part of the transcription."""
    import torch
    from transformers import AutoModelForTokenClassification, AutoProcessor

    aligner_id = "Qwen/Qwen3-ForcedAligner-0.6B-hf"
    processor = AutoProcessor.from_pretrained(aligner_id)
    aligner = AutoModelForTokenClassification.from_pretrained(aligner_id, dtype=torch.bfloat16, device_map="cuda:0")

    def align(audio, text):
        inputs, word_lists = processor.prepare_forced_aligner_inputs(audio=audio, transcript=text, language="Korean")
        inputs = inputs.to(aligner.device, aligner.dtype)
        with torch.inference_mode():
            logits = aligner(**inputs).logits
        stamps = processor.decode_forced_alignment(
            logits=logits, input_ids=inputs["input_ids"], word_lists=word_lists,
            timestamp_token_id=aligner.config.timestamp_token_id)[0]
        return [{"word": s["text"], "start": s["start_time"], "end": s["end_time"]} for s in stamps]

    return align


def qwen_backend(asr_id):
    from transformers import AutoModelForMultimodalLM, AutoProcessor

    processor = AutoProcessor.from_pretrained(asr_id)
    asr = AutoModelForMultimodalLM.from_pretrained(asr_id, device_map="cuda:0")
    align = forced_aligner()

    def run(path):
        audio = load_wav(path)
        inputs = processor.apply_transcription_request(audio=audio, prompt=PROMPT, language="Korean")
        inputs = inputs.to(asr.device, asr.dtype)
        ids = asr.generate(**inputs, max_new_tokens=512)[:, inputs["input_ids"].shape[1]:]
        text = processor.decode(ids, return_format="transcription_only")[0]
        return text, align(audio, text)

    return run


def nemotron_streaming_backend():
    from transformers import AutoModelForRNNT, AutoProcessor

    model_id = "nvidia/nemotron-3.5-asr-streaming-0.6b"
    processor = AutoProcessor.from_pretrained(model_id)
    asr = AutoModelForRNNT.from_pretrained(model_id, device_map="cuda:0")
    align = forced_aligner()

    def run(path):
        audio = load_wav(path)
        rate = processor.feature_extractor.sampling_rate
        inputs = processor(audio, sampling_rate=rate, language="ko-KR")   # this model takes no text prompt
        inputs.to(asr.device, dtype=asr.dtype)
        out = asr.generate(**inputs, return_dict_in_generate=True)
        text = processor.decode(out.sequences, skip_special_tokens=True)
        text = text if isinstance(text, str) else text[0]
        return text, align(audio, text)

    return run


def cohere_backend():
    from transformers import AutoProcessor, CohereAsrForConditionalGeneration

    model_id = "CohereLabs/cohere-transcribe-03-2026"   # gated: HF_TOKEN of an account that accepted the terms
    processor = AutoProcessor.from_pretrained(model_id)
    asr = CohereAsrForConditionalGeneration.from_pretrained(model_id, device_map="cuda:0")
    align = forced_aligner()

    def run(path):
        audio = load_wav(path)
        inputs = processor(audio=audio, sampling_rate=16000, return_tensors="pt", language="ko")   # no text prompt
        chunk_index = inputs.get("audio_chunk_index")
        inputs.to(asr.device, dtype=asr.dtype)
        out = asr.generate(**inputs, max_new_tokens=512)
        text = processor.decode(out, skip_special_tokens=True, audio_chunk_index=chunk_index, language="ko")[0]
        return text, align(audio, text)

    return run


LOCAL = {
    "cohere-transcribe-03-2026": cohere_backend,
    "faster-whisper-large-v3": lambda: faster_whisper_backend("large-v3"),
    "faster-whisper-large-v3-turbo": lambda: faster_whisper_backend("deepdml/faster-whisper-large-v3-turbo-ct2"),
    "qwen3-asr-1.7b": lambda: qwen_backend("Qwen/Qwen3-ASR-1.7B-hf"),
    "qwen3-asr-0.6b": lambda: qwen_backend("Qwen/Qwen3-ASR-0.6B-hf"),
    "nemotron-3.5-asr-streaming-0.6b": nemotron_streaming_backend,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--audio-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("raw"))
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--append", action="store_true", help="add to this model's existing raw file")
    args = ap.parse_args()

    files = sorted(args.audio_dir.glob("*.wav" if args.model in LOCAL else "*.webm"))
    assert files, f"no recordings in {args.audio_dir}"
    started = time.perf_counter()
    run = LOCAL[args.model]() if args.model in LOCAL else openai_backend(args.model)
    load_sec = time.perf_counter() - started
    run(files[0])   # warm-up, not recorded: the first GPU call is slower than the rest

    runs = []
    for repeat in range(1, args.repeat + 1):
        for path in files:
            started = time.perf_counter()
            text, words = run(path)
            sec = round(time.perf_counter() - started, 3)
            runs.append({"recording": path.stem, "repeat": repeat, "sec": sec, "text": text, "words": words})
            print(args.model, repeat, path.stem, sec, flush=True)

    args.out.mkdir(exist_ok=True)
    path = args.out / f"{args.model}.json"
    if args.append:
        runs = json.loads(path.read_text(encoding="utf-8"))["runs"] + runs
    out = {"model": args.model, "prompt": PROMPT, "load_sec": round(load_sec, 1), "runs": runs}
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
