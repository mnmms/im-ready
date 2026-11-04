import asyncio
from types import SimpleNamespace

import httpx
import openai
import pytest

from app import run_log
from app.errors import ApiError
from app.llm_config import PROMPT_VERSION
from app.stt import FILLER_PROMPT, STT_MODEL, transcribe


@pytest.fixture(autouse=True)
def logs(monkeypatch):
    """Keeps run_logs writes in memory: {row id: row}."""
    rows = {}

    def insert(row):
        rows[f"r{len(rows) + 1}"] = dict(row)
        return f"r{len(rows)}"

    monkeypatch.setattr(run_log, "_insert", insert)
    monkeypatch.setattr(run_log, "_update", lambda rid, row: rows[rid].update(row))
    return rows


class FakeClient:
    """Stands in for AsyncOpenAI: returns `result` or raises `error`, and records the request."""

    def __init__(self, result=None, error=None):
        self.calls = []
        self.audio = SimpleNamespace(transcriptions=SimpleNamespace(create=self._create))
        self._result, self._error = result, error

    async def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        return self._result


def result(words, text="저는 팀 리더였습니다", segments=()):
    """segments: (text, start, end, no_speech_prob, avg_logprob)."""
    return SimpleNamespace(
        text=text,
        words=[SimpleNamespace(word=w, start=s, end=e) for w, s, e in words],
        segments=[SimpleNamespace(text=t, start=s, end=e, no_speech_prob=ns, avg_logprob=lp) for t, s, e, ns, lp in segments],
    )


def test_returns_text_and_word_timestamps_in_api_format():
    client = FakeClient(result([("저는", 0.0, 0.4), ("음", 0.5, 0.8)], text="저는 음"))
    assert asyncio.run(transcribe(b"audio", client)) == {
        "text": "저는 음",
        "words": [{"word": "저는", "start": 0.0, "end": 0.4}, {"word": "음", "start": 0.5, "end": 0.8}],
    }


def test_requests_word_timestamps_in_korean_with_the_filler_prompt():
    client = FakeClient(result([("네", 0.0, 0.3)]))
    asyncio.run(transcribe(b"audio", client))
    call = client.calls[0]
    assert (call["model"], call["language"], call["prompt"]) == (STT_MODEL, "ko", FILLER_PROMPT)
    assert call["response_format"] == "verbose_json" and call["timestamp_granularities"] == ["word", "segment"]


# Values seen on 26.10.27 recordings: real speech ns<=0.06 lp>=-0.25, invented text ns>=0.54 lp<=-0.59
def test_drops_words_of_a_segment_whisper_invented_and_rebuilds_the_text():
    res = result(
        [("저는", 0.0, 0.4), ("리더였습니다", 0.5, 1.2), ("시청해주셔서", 3.0, 3.6), ("감사합니다", 3.6, 4.0)],
        text="저는 리더였습니다. 시청해주셔서 감사합니다.",
        segments=[(" 저는 리더였습니다.", 0.0, 1.2, 0.02, -0.2), (" 시청해주셔서 감사합니다.", 3.0, 4.0, 0.89, -0.59)],
    )
    out = asyncio.run(transcribe(b"audio", FakeClient(res)))
    assert out["text"] == "저는 리더였습니다."
    assert [w["word"] for w in out["words"]] == ["저는", "리더였습니다"]


@pytest.mark.parametrize("word_time", [(0.0, 1.0), (1.5, 2.0)])   # second: word time outside its segment (seen on noise)
def test_only_invented_text_is_empty_speech(word_time):
    res = result([("고맙습니다", *word_time)], text="고맙습니다.", segments=[(" 고맙습니다.", 0.0, 1.0, 0.94, -0.79)])
    with pytest.raises(ApiError) as e:
        asyncio.run(transcribe(b"audio", FakeClient(res)))
    assert e.value.code == "EMPTY_SPEECH"


def test_a_confident_segment_is_kept_even_if_it_looks_quiet():
    res = result([("네", 0.0, 0.3)], text="네", segments=[(" 네", 0.0, 0.3, 0.6, -0.2)])
    assert asyncio.run(transcribe(b"audio", FakeClient(res)))["words"] == [{"word": "네", "start": 0.0, "end": 0.3}]


@pytest.mark.parametrize("res", [result([]), SimpleNamespace(text="", words=None, segments=None)])
def test_no_recognized_words_is_empty_speech(res):
    with pytest.raises(ApiError) as e:
        asyncio.run(transcribe(b"audio", FakeClient(res)))
    assert (e.value.status_code, e.value.code) == (422, "EMPTY_SPEECH")


def test_empty_upload_is_invalid_audio_without_calling_stt():
    client = FakeClient()
    with pytest.raises(ApiError) as e:
        asyncio.run(transcribe(b"", client))
    assert (e.value.status_code, e.value.code) == (400, "INVALID_AUDIO") and not client.calls


def test_unreadable_audio_is_invalid_audio_and_provider_failure_is_stt_failed():
    req = httpx.Request("POST", "http://stt.test")
    bad = openai.BadRequestError("bad audio", response=httpx.Response(400, request=req), body=None)
    down = openai.APIConnectionError(request=req)
    for error, expected in [(bad, (400, "INVALID_AUDIO")), (down, (502, "STT_FAILED"))]:
        with pytest.raises(ApiError) as e:
            asyncio.run(transcribe(b"audio", FakeClient(error=error)))
        assert (e.value.status_code, e.value.code) == expected


def test_missing_api_key_is_stt_failed(monkeypatch):
    monkeypatch.delenv("STT_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ApiError) as e:
        asyncio.run(transcribe(b"audio"))
    assert (e.value.status_code, e.value.code) == (502, "STT_FAILED")


def test_logs_an_stt_run_with_counts_but_no_audio_or_transcript(logs):
    res = result([("저는", 0.0, 0.4), ("음", 0.5, 0.8)], text="저는 음", segments=[(" 저는 음", 0.0, 0.8, 0.02, -0.2)])
    asyncio.run(transcribe(b"audio-bytes", FakeClient(res), session_id="s1", attempt_id="a1"))
    (row,) = logs.values()
    assert (row["node"], row["status"], row["model"], row["prompt_version"]) == ("stt", "success", STT_MODEL, PROMPT_VERSION)
    assert (row["session_id"], row["attempt_id"]) == ("s1", "a1")
    assert row["input_summary"] == {"bytes": 11}
    assert row["output_summary"] == {"words": 2, "segments": 1, "dropped_segments": 0, "chars": 4}
    assert "저는" not in str(row)


def test_logs_a_failed_run_when_only_invented_text_comes_back(logs):
    res = result([("고맙습니다", 0.0, 1.0)], text="고맙습니다.", segments=[(" 고맙습니다.", 0.0, 1.0, 0.94, -0.79)])
    with pytest.raises(ApiError):
        asyncio.run(transcribe(b"audio", FakeClient(res)))
    (row,) = logs.values()
    assert row["status"] == "failed" and row["output_summary"]["dropped_segments"] == 1
