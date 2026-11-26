from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class Listing:
    """One posting as parsed from a feed, before de-duplication."""

    source_job_id: str
    company: str
    title: str
    url: str
    locations: tuple[str, ...] = ()
    terms: tuple[str, ...] = ()
    category: str | None = None
    sponsorship: str | None = None
    work_model: str | None = None
    active: bool = True
    date_posted: datetime | None = None
    raw: dict[str, Any] | None = None


@dataclass(frozen=True)
class FeedSource:
    key: str
    url: str
    # Authoritative feeds decide whether a job is open: a listing that disappears or flips to
    # inactive closes it. Jobright README tables only show ~7 days, so they're not authoritative.
    authoritative: bool
    parse: Callable[[bytes, datetime], list[Listing]]


@dataclass
class IngestStats:
    source: str
    status: str = "ok"  # ok | not_modified | error
    fetched: int = 0
    created_jobs: int = 0
    merged: int = 0
    updated: int = 0
    skipped_inactive: int = 0
    closed_sources: int = 0
    duration_ms: int = 0
    errors: list[str] = field(default_factory=list)
