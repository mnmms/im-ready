"""The LLM model every chat call uses, so changing LLM_MODEL in .env switches all of them at once."""
import os

DEFAULT_LLM_MODEL = "gpt-4o-mini"   # [확정: 10.26] (PRD 7번)


def llm_model() -> str:
    """Read at call time, so a .env loaded after import still applies."""
    return os.getenv("LLM_MODEL") or DEFAULT_LLM_MODEL
