"""Evaluation criteria (BARS rubric) per job, read by the evaluation step (F3-1, F3-4).

The TOML files next to this module are the source of truth: one file per job with its version, scoring rules
and 5 competencies (id, name, definition, indicators, counter-indicators, weaknesses, anchors for 1, 3 and 5 points).
Record `version` as rubric_version in sessions and attempts, so scores made with different criteria are
never compared as if they were the same.
"""
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any

RUBRIC_DIR = Path(__file__).parent
JOBS = ("ai_engineer", "data_scientist")


@lru_cache
def load(job: str) -> dict[str, Any]:
    if job not in JOBS:
        raise ValueError(f"unknown job: {job}")
    return tomllib.loads((RUBRIC_DIR / f"{job}.toml").read_text(encoding="utf-8"))


def version(job: str) -> str:
    return load(job)["version"]


def competency(job: str, competency_id: str) -> dict[str, Any]:
    for c in load(job)["competencies"]:
        if c["id"] == competency_id:
            return c
    raise KeyError(f"{competency_id} is not a competency of {job}")
