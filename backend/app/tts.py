"""TTS (F2-2): question text -> mp3 audio (API.md 2번).

Calls OpenAI tts-1 with voice alloy (ARCHITECTURE 4번). Audio is made on each request and never stored (VERSIONS.md 정할 것 5).
"""
import os

from openai import AsyncOpenAI, OpenAIError

from app.errors import ApiError
from app.run_log import log_node, text_summary

TTS_MODEL = "tts-1"
TTS_VOICE = "alloy"


async def synthesize(
    text: str,
    client: AsyncOpenAI | None = None,
    *,
    user_id: str | None = None,
    session_id: str | None = None,
) -> bytes:
    """Returns mp3 bytes. Raises ApiError 502 TTS_FAILED; the front then shows the question as text (PRD 5번).

    Each call is a `tts` row in run_logs (F0-9) with the voice and text size only, never the text or the audio.
    """
    async with log_node(
        "tts", user_id=user_id, session_id=session_id, model=TTS_MODEL,
        input_summary=text_summary(text) | {"voice": TTS_VOICE},
    ) as run:
        try:
            client = client or AsyncOpenAI(api_key=os.getenv("TTS_API_KEY"))
            res = await client.audio.speech.create(model=TTS_MODEL, voice=TTS_VOICE, input=text, response_format="mp3")
        except OpenAIError as e:
            raise ApiError(502, "TTS_FAILED", "질문 음성을 만들지 못했습니다.") from e
        audio = res.content
        if not audio:
            raise ApiError(502, "TTS_FAILED", "질문 음성을 만들지 못했습니다.")
        run.output_summary = {"bytes": len(audio)}
    return audio
