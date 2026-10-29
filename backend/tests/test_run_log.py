import asyncio

import pytest

from app import run_log


class FakeTable:
    def __init__(self, db):
        self.db, self.pending, self.row_ids = db, None, []

    def insert(self, row):
        self.pending = ("insert", row)
        return self

    def update(self, row):
        self.pending = ("update", row)
        return self

    def eq(self, _column, value):
        self.row_ids = [value]
        return self

    def in_(self, _column, values):
        self.row_ids = list(values)
        return self

    def execute(self):
        if self.db.fail:
            raise RuntimeError("db down")
        kind, row = self.pending
        if kind == "insert":
            rid = f"r{len(self.db.rows) + 1}"
            self.db.rows[rid] = dict(row)
            return type("R", (), {"data": [{"id": rid}]})
        for rid in self.row_ids:
            self.db.rows[rid].update(row)
        return type("R", (), {"data": []})


class FakeDb:
    def __init__(self, fail=False):
        self.rows, self.fail = {}, fail

    def table(self, _name):
        return FakeTable(self)


@pytest.fixture
def db(monkeypatch):
    fake = FakeDb()
    monkeypatch.setattr(run_log, "get_db", lambda: fake)
    return fake


def only_row(db):
    assert len(db.rows) == 1
    return next(iter(db.rows.values()))


def test_success_row_is_created_then_filled(db):
    async def go():
        async with run_log.log_node("stt", session_id="s1", input_summary={"audio_sec": 3}) as run:
            run.output_summary = {"chars": 10}
            run.tokens = {"total_tokens": 7}

    asyncio.run(go())
    row = only_row(db)
    assert row["node"] == "stt" and row["status"] == "success" and row["error"] is None
    assert row["session_id"] == "s1" and row["input_summary"] == {"audio_sec": 3}
    assert row["output_summary"] == {"chars": 10} and row["tokens"] == {"total_tokens": 7}
    assert row["duration_ms"] >= 0 and row["ended_at"]


def test_failure_is_recorded_and_raised_again(db):
    async def go():
        async with run_log.log_node("llm_evaluation"):
            raise ValueError("bad json")

    with pytest.raises(ValueError):
        asyncio.run(go())
    row = only_row(db)
    assert row["status"] == "failed" and row["error"] == "ValueError: bad json"


def test_timeout_is_recorded_as_timeout(db):
    async def go():
        async with run_log.log_node("tts"):
            raise asyncio.TimeoutError("slow")

    with pytest.raises(TimeoutError):
        asyncio.run(go())
    assert only_row(db)["status"] == "timeout"


def test_model_and_prompt_version_can_be_set_inside_the_block(db):
    async def go():
        async with run_log.log_node("llm_feedback", prompt_version="v1") as run:
            run.model = "openai/gpt-4o-mini"

    asyncio.run(go())
    row = only_row(db)
    assert row["model"] == "openai/gpt-4o-mini" and row["prompt_version"] == "v1"


def test_log_write_failure_does_not_break_the_node(monkeypatch):
    monkeypatch.setattr(run_log, "get_db", lambda: FakeDb(fail=True))
    ran = []

    async def go():
        async with run_log.log_node("stt"):
            ran.append(True)

    asyncio.run(go())
    assert ran == [True]


def test_text_summary_has_length_and_hash_but_not_the_text():
    s = run_log.text_summary("가상 답변")
    assert s["chars"] == 5 and len(s["sha256"]) == 12 and "가상" not in str(s)


def test_rows_made_inside_collect_are_collected_and_linked_to_the_attempt(db):
    async def go():
        async with run_log.log_node("tts"):   # outside the block: not part of the attempt
            pass
        with run_log.collect_run_ids() as ids:
            async with run_log.log_node("stt"):
                pass
            async with run_log.log_node("answer_evaluation"):
                pass
        await run_log.link_attempt(ids, "a1")
        return ids

    ids = asyncio.run(go())
    assert ids == ["r2", "r3"]
    assert [db.rows[r]["attempt_id"] for r in ("r1", "r2", "r3")] == [None, "a1", "a1"]


def test_failed_node_inside_collect_is_still_collected(db):
    # the caller decides: a failed answer saves no attempt, so it never calls link_attempt and the row keeps no attempt
    async def go():
        async with run_log.log_node("stt"):
            raise ValueError("no speech")

    with run_log.collect_run_ids() as ids:
        with pytest.raises(ValueError):
            asyncio.run(go())
    assert ids == ["r1"] and db.rows["r1"]["attempt_id"] is None


def test_link_failure_only_warns(monkeypatch):
    monkeypatch.setattr(run_log, "get_db", lambda: FakeDb(fail=True))
    asyncio.run(run_log.link_attempt(["r1"], "a1"))   # no exception


def test_outer_timeout_cancelling_the_node_is_recorded_as_timeout(db):
    # asyncio.timeout() cancels the inner work with CancelledError (a BaseException), then raises TimeoutError outside.
    async def go():
        async with asyncio.timeout(0.05):
            async with run_log.log_node("stt"):
                await asyncio.sleep(1)

    with pytest.raises(TimeoutError):
        asyncio.run(go())
    row = only_row(db)
    assert row["status"] == "timeout" and row["error"] == "CancelledError"
