"""The webcam summary that comes with an answer (F10-3, API.md 3번 "vision 형식", PRD 6번).

The browser computes it (frontend/web/src/vision/features.ts) and sends only these numbers; the server stores them in
attempts.vision as they are and never turns them into a score. Only the known fields pass, so per-frame values or
anything else cannot end up in the database.
"""
import json
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.errors import ApiError

MAX_CHARS = 1000   # the summary is about 150 characters; anything far bigger is not a summary


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Gaze(_Strict):
    front_ratio: float = Field(ge=0, le=1)
    away_count: int = Field(ge=0, le=1000)


class Posture(_Strict):
    shoulder_tilt_deg: float = Field(ge=0, le=90)
    # v2 (vision-baseline README 7번); optional so a v1 summary still passes
    head_tilt_deg: float | None = Field(default=None, ge=0, le=180)
    tilted_ratio: float | None = Field(default=None, ge=0, le=1)


class VisionSummary(_Strict):
    gaze: Gaze
    posture: Posture | None
    face_ratio: float = Field(ge=0, le=1)
    seconds: float = Field(ge=0, le=600)
    module: str = Field(pattern=r"^v\d{1,3}$")


def parse_vision(raw: str | None) -> dict[str, Any] | None:
    """The form field as stored in attempts.vision; None when the browser sent none (camera off or refused).

    Raises ApiError 400 INVALID_REQUEST for anything that is not the summary, before any paid call is made.
    """
    if raw is None or not raw.strip():
        return None
    if len(raw) > MAX_CHARS:
        raise ApiError(400, "INVALID_REQUEST", "vision 요약이 너무 깁니다.")
    try:
        # stored as sent: a v1 summary does not gain empty v2 fields
        return VisionSummary.model_validate(json.loads(raw)).model_dump(exclude_unset=True)
    except (json.JSONDecodeError, ValidationError) as e:
        raise ApiError(400, "INVALID_REQUEST", "vision 요약 형식이 맞지 않습니다.") from e
