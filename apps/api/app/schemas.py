from __future__ import annotations

from datetime import datetime, time
from typing import Literal
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID
from zoneinfo import available_timezones

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.apply.states import ApplicationState, BoardStatus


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


# --- jobs & board (M1) ------------------------------------------------------------------------


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company: str
    title: str
    locations: list[str]
    terms: list[str]
    category: str | None
    sponsorship: str | None
    work_model: str | None
    url: str
    ats: str
    is_active: bool
    date_posted: datetime | None
    closed_at: datetime | None


class JobListItem(JobOut):
    on_board: bool = False


class JobListOut(BaseModel):
    items: list[JobListItem]
    total: int
    limit: int
    offset: int


class FacetCount(BaseModel):
    value: str
    count: int


class JobFacetsOut(BaseModel):
    ats: list[FacetCount]
    terms: list[FacetCount]
    categories: list[FacetCount]


class ApplicationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    state: ApplicationState
    awaiting_reason: str | None
    apply_url: str | None


class BoardCardOut(BaseModel):
    id: UUID
    status: BoardStatus
    score: float | None
    score_explanation: str | None
    created_at: datetime
    updated_at: datetime
    job: JobOut
    application: ApplicationSummary | None


class BoardOut(BaseModel):
    cards: list[BoardCardOut]


class AddToBoardIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: UUID


class CustomJobIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=10, max_length=2048)
    company: str | None = Field(default=None, max_length=200)
    title: str | None = Field(default=None, max_length=300)

    @field_validator("url")
    @classmethod
    def _http_url(cls, v: str) -> str:
        v = v.strip()
        parts = urlsplit(v)
        if parts.scheme not in {"http", "https"} or not parts.hostname or "." not in parts.hostname:
            raise ValueError("must be an http(s) URL")
        return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path, parts.query, ""))


# Users may only drag cards into these columns; needs_you / ready_to_submit are agent-driven.
ManualStatus = Literal["inbox", "prepare", "applied", "interview", "closed"]


class MoveCardIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ManualStatus
