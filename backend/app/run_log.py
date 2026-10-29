"""Run log (F0-9): wrap each node call so that a row is created at the start and filled in at the end.

    async with log_node("stt", session_id=sid, input_summary=text_summary(prompt)) as run:
        result = await call_stt(...)
        run.output_summary = {"chars": len(result.text)}

Failures and timeouts are recorded too, and the exception is raised again. A problem while writing the log
never breaks the node itself. Never put raw text, resumes, audio or keys into the summaries: use text_summary().

A row that belongs to an attempt cannot name it at the start: the attempt is saved only after STT and evaluation
succeed (a failed answer uses no attempt), and run_logs.attempt_id must point at an existing row. So the caller
collects the rows made meanwhile and links them once the attempt exists:

    with collect_run_ids() as run_ids:
        transcript = await transcribe(...)
    attempt = save(...)
    await link_attempt(run_ids, attempt["id"])
"""
import asyncio
import hashlib
import logging
import time
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.db import get_db

log = logging.getLogger(__name__)

TABLE = "run_logs"
# row ids created inside collect_run_ids(); a context variable, so nodes called from the block need no extra argument
_collected: ContextVar[list[str] | None] = ContextVar("run_log_collected", default=None)


@dataclass
class NodeRun:
    """Filled in by the caller inside the `with` block."""

    output_summary: dict[str, Any] | None = None
    tokens: dict[str, Any] | None = None   # { prompt_tokens, completion_tokens, total_tokens, cached_tokens }
    model: str | None = None   # any node's model: LLM, STT or TTS (the node name tells the role)
    prompt_version: str | None = None


def text_summary(text: str) -> dict[str, Any]:
    """Length and a short hash instead of the text itself."""
    return {"chars": len(text), "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]}


def _insert(row: dict[str, Any]) -> str:
    return get_db().table(TABLE).insert(row).execute().data[0]["id"]


def _update(row_id: str, row: dict[str, Any]) -> None:
    get_db().table(TABLE).update(row).eq("id", row_id).execute()


def _link(row_ids: list[str], attempt_id: str) -> None:
    get_db().table(TABLE).update({"attempt_id": attempt_id}).in_("id", row_ids).execute()


@contextmanager
def collect_run_ids():
    """Collects the ids of the run_logs rows created inside the block (see the module docstring)."""
    ids: list[str] = []
    token = _collected.set(ids)
    try:
        yield ids
    finally:
        _collected.reset(token)


async def link_attempt(row_ids: list[str], attempt_id: str) -> None:
    """Points the given rows at the saved attempt. Like the rest of the log, a failure here only warns."""
    if not row_ids:
        return
    try:
        await asyncio.to_thread(_link, row_ids, attempt_id)
    except Exception:
        log.warning("run_logs attempt link failed for %d rows", len(row_ids), exc_info=True)


@asynccontextmanager
async def log_node(
    node: str,
    *,
    user_id: str | None = None,
    session_id: str | None = None,
    attempt_id: str | None = None,
    model: str | None = None,
    prompt_version: str | None = None,
    input_summary: dict[str, Any] | None = None,
):
    run = NodeRun(model=model, prompt_version=prompt_version)
    start = {
        "node": node, "status": "running", "user_id": user_id, "session_id": session_id, "attempt_id": attempt_id,
        "model": model, "prompt_version": prompt_version, "input_summary": input_summary,
    }
    row_id = None
    try:
        row_id = await asyncio.to_thread(_insert, start)
    except Exception:
        log.warning("run_logs insert failed for node %s", node, exc_info=True)
    collected = _collected.get()
    if row_id and collected is not None:
        collected.append(row_id)

    began = time.perf_counter()
    status, error = "success", None
    try:
        yield run
    except TimeoutError as e:   # asyncio.TimeoutError is the same class since Python 3.11
        status, error = "timeout", f"{type(e).__name__}: {e}"[:500]
        raise
    except asyncio.CancelledError:   # an outer asyncio.timeout()/wait_for() cancels the node; BaseException, not Exception
        status, error = "timeout", "CancelledError"
        raise
    except Exception as e:
        status, error = "failed", f"{type(e).__name__}: {e}"[:500]
        raise
    finally:
        if row_id:
            end = {
                "status": status, "error": error, "ended_at": datetime.now(timezone.utc).isoformat(),
                "duration_ms": round((time.perf_counter() - began) * 1000),
                "output_summary": run.output_summary, "tokens": run.tokens,
                "model": run.model, "prompt_version": run.prompt_version,
            }
            try:
                await asyncio.to_thread(_update, row_id, end)
            except Exception:
                log.warning("run_logs update failed for node %s", node, exc_info=True)
