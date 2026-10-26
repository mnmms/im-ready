"""Writes 3 fake node runs (success, failed, timeout) to run_logs so you can see the rows (F0-9).

Run from the repo root, then look at the rows with q.py:
  uv run python backend/db/check_run_logs.py
  uv run python backend/db/q.py "select node, status, duration_ms, error, llm_model from run_logs order by started_at desc limit 5"

Needs SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in the repo root .env. Only fake data is written.
"""
import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
load_dotenv(ROOT / ".env")

from app.run_log import log_node, text_summary  # noqa: E402

DEV_USER_ID = "00000000-0000-0000-0000-000000000001"   # seeds/dev_user.sql


async def main():
    async with log_node("check_success", user_id=DEV_USER_ID, llm_model="fake-model", prompt_version="v0",
                        input_summary=text_summary("가상 입력")) as run:
        await asyncio.sleep(0.2)
        run.output_summary = {"fake": True}
        run.tokens = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
    for node, exc in (("check_failed", ValueError("fake failure")), ("check_timeout", asyncio.TimeoutError("fake timeout"))):
        try:
            async with log_node(node, user_id=DEV_USER_ID, input_summary={"fake": True}):
                raise exc
        except Exception:
            pass
    print("wrote 3 fake rows: check_success, check_failed, check_timeout")


asyncio.run(main())
