from __future__ import annotations

from datetime import time
from uuid import UUID
from zoneinfo import available_timezones

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timezone: str
    quiet_hours_start: time
    quiet_hours_end: time
    daily_submission_cap: int
    min_match_score: int
    agent_paused: bool


class SettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timezone: str | None = None
    quiet_hours_start: time | None = None
    quiet_hours_end: time | None = None
    daily_submission_cap: int | None = Field(default=None, ge=1, le=50)
    min_match_score: int | None = Field(default=None, ge=0, le=100)
    agent_paused: bool | None = None

    @field_validator("timezone")
    @classmethod
    def _valid_tz(cls, v: str | None) -> str | None:
        if v is not None and v not in available_timezones():
            raise ValueError("unknown time zone")
        return v


class MeOut(BaseModel):
    id: UUID
    email: str
    name: str | None
    settings: SettingsOut


class HealthOut(BaseModel):
    status: str
    checks: dict[str, str] = Field(default_factory=dict)
