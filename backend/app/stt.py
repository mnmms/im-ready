"""STT (F2-4): answer audio -> transcript text and word timestamps (API.md `transcript`).

Calls OpenAI whisper-1 (ARCHITECTURE 4번). The result feeds the voice metrics (F3-3) and the BARS evaluation (F3-4).
"""
import io
import os

from openai import AsyncOpenAI, BadRequestError, OpenAIError

from app.errors import ApiError
from app.run_log import log_node

STT_MODEL = "whisper-1"
STT_PROMPT_VERSION = "v1"   # bump with FILLER_PROMPT and add a row to docs/VERSIONS.md 7번
# Without a prompt whisper-1 drops "음"/"어" and stretches the neighbouring word over their time, which skews
# pauses and speech rate. whisper copies the prompt's style, so fillers must sit inside a sentence: a list of
# fillers alone kept 0-1 of 6, this sentence kept 6 and 5 (5 fake recordings, model-labs/stt-filler-prompt).
# The sentence never showed up in a transcript. Proposal: confirm on the F3-2 recordings.
FILLER_PROMPT = "음, 어... 그러니까 음, 저는 어, 그 프로젝트에서 음... 리더를 맡았습니다."
# whisper invents text ("시청해주셔서 감사합니다") for silence, noise and very short clips. A segment is dropped when
# it is both likely silent and low-confidence (whisper's own rule, thresholds from the same test: real answers had
# no_speech_prob <= 0.06 and avg_logprob >= -0.25, invented text >= 0.54 and <= -0.59).
NO_SPEECH_PROB, LOW_LOGPROB = 0.3, -0.5


async def transcribe(
    audio: bytes,
    client: AsyncOpenAI | None = None,
    *,
    user_id: str | None = None,
    session_id: str | None = None,
    attempt_id: str | None = None,
) -> dict:
    """Returns {"text": str, "words": [{"word", "start", "end"}]} with seconds. Raises ApiError (API.md 3번).

    Each call is a `stt` row in run_logs (F0-9), with sizes and counts only, never the audio or the transcript.
    """
    if not audio:
        raise ApiError(400, "INVALID_AUDIO", "녹음 파일이 비어 있습니다.")
    buf = io.BytesIO(audio)
    buf.name = "answer.webm"   # audio/webm is the recording format (API.md 3번)
    async with log_node(
        "stt", user_id=user_id, session_id=session_id, attempt_id=attempt_id,
        model=STT_MODEL, prompt_version=STT_PROMPT_VERSION, input_summary={"bytes": len(audio)},
    ) as run:
        try:
            client = client or AsyncOpenAI(api_key=os.getenv("STT_API_KEY"))
            tr = await client.audio.transcriptions.create(
                model=STT_MODEL, file=buf, language="ko", prompt=FILLER_PROMPT,
                response_format="verbose_json", timestamp_granularities=["word", "segment"],
            )
        except BadRequestError as e:
            raise ApiError(400, "INVALID_AUDIO", "녹음 파일을 읽을 수 없습니다.") from e
        except OpenAIError as e:
            raise ApiError(502, "STT_FAILED", "음성 인식에 실패했습니다. 다시 시도해 주세요.") from e
        segments = tr.segments or []
        invented = [s for s in segments if s.no_speech_prob >= NO_SPEECH_PROB and s.avg_logprob <= LOW_LOGPROB]
        kept = [s for s in segments if s not in invented]
        # Word times can fall outside their segment, so an all-invented answer drops every word, not just the in-range ones.
        words = [{"word": w.word, "start": w.start, "end": w.end} for w in (tr.words or [])
                 if (kept or not segments) and not any(s.start <= w.start < s.end for s in invented)]
        run.output_summary = {"words": len(words), "segments": len(segments), "dropped_segments": len(invented)}
        if not words:
            raise ApiError(422, "EMPTY_SPEECH", "말소리를 인식하지 못했습니다.")
        text = "".join(s.text for s in kept).strip() if invented else tr.text
        run.output_summary["chars"] = len(text)
    return {"text": text, "words": words}
