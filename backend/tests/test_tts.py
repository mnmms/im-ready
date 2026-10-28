import asyncio
from types import SimpleNamespace

import httpx
import openai
import pytest

from app import run_log
from app.errors import ApiError
from app.tts import TTS_MODEL, TTS_VOICE, synthesize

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
    """Stands in for AsyncOpenAI: returns `content` or raises `error`, and records the request."""

    def __init__(self, content=b"mp3", error=None):
        self.calls = []
        self.audio = SimpleNamespace(speech=SimpleNamespace(create=self._create))
        self._content, self._error = content, error

    async def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        return SimpleNamespace(content=self._content)


def test_returns_mp3_from_tts1_alloy():
    client = FakeClient(b"ID3audio")
    assert asyncio.run(synthesize("경험을 말씀해 주세요.", client)) == b"ID3audio"
    assert client.calls == [{"model": "tts-1", "voice": "alloy", "input": "경험을 말씀해 주세요.", "response_format": "mp3"}]


def test_logs_a_tts_row_without_the_text(logs):
    asyncio.run(synthesize("경험을 말씀해 주세요.", FakeClient(b"1234")))
    (row,) = logs.values()
    assert (row["node"], row["model"], row["status"]) == ("tts", TTS_MODEL, "success")
    assert row["input_summary"]["voice"] == TTS_VOICE and row["input_summary"]["chars"] == 12
    assert row["output_summary"] == {"bytes": 4}
    assert "경험" not in str(row)


@pytest.mark.parametrize("client", [
    FakeClient(error=openai.APIConnectionError(request=httpx.Request("POST", "https://api.openai.com"))),
    FakeClient(content=b""),
])
def test_failure_is_502_tts_failed(client, logs):
    with pytest.raises(ApiError) as e:
        asyncio.run(synthesize("질문", client))
    assert (e.value.status_code, e.value.code) == (502, "TTS_FAILED")
    assert next(iter(logs.values()))["status"] == "failed"

