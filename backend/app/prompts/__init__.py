"""Prompt texts kept apart from the code, so a prompt change is a text diff (F4-1 for now; others may move here later)."""
from pathlib import Path


def load(name: str) -> str:
    """The prompt text of app/prompts/<name>.txt."""
    return (Path(__file__).parent / f"{name}.txt").read_text(encoding="utf-8").strip()
