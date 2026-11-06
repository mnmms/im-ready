"""Apply the stt.py segment filter to faster-whisper large-v3. Same settings as run.py, every recording 3 times. No network."""
import json
from pathlib import Path

from faster_whisper import WhisperModel

from run import PROMPT, load_wav

NO_SPEECH_PROB, LOW_LOGPROB = 0.3, -0.5   # backend/app/stt.py

model = WhisperModel("large-v3", device="cuda", compute_type="float16")
runs = []
for path in sorted(Path("audio").glob("*.wav")):
    for repeat in range(1, 4):
        segments, _ = model.transcribe(load_wav(path), language="ko", initial_prompt=PROMPT, word_timestamps=True)
        segments = list(segments)
        invented = [s for s in segments if s.no_speech_prob >= NO_SPEECH_PROB and s.avg_logprob <= LOW_LOGPROB]
        kept = [s for s in segments if s not in invented]
        words = [w for s in segments for w in s.words or []]
        words_kept = [w for w in words if kept and not any(s.start <= w.start < s.end for s in invented)]
        runs.append({"recording": path.stem, "repeat": repeat,
                     "segments": [{"start": s.start, "end": s.end, "text": s.text, "no_speech_prob": s.no_speech_prob,
                                   "avg_logprob": s.avg_logprob, "dropped": s in invented} for s in segments],
                     "text": "".join(s.text for s in segments).strip(), "filtered_text": "".join(s.text for s in kept).strip(),
                     "words": len(words), "words_kept": len(words_kept), "filtered_tail": [w.word for w in words_kept[-3:]]})
Path("large_v3_filter.json").write_text(json.dumps(runs, ensure_ascii=False, indent=1), encoding="utf-8")
print("DONE", len(runs))
