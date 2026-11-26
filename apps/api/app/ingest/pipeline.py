"""Idempotent ingest: feed listings -> job_sources -> deduplicated jobs.

Rules (spec section 5, docs/DECISIONS.md D10):
- A listing is identified by (source, source_job_id) and upserted on every run.
- A listing first seen while inactive is skipped.
- New listings attach to an existing job with the same dedupe key from a *different* source;
  otherwise they create a job. Same-source rows with equal keys stay separate jobs (they're
  usually distinct requisitions).
- Authoritative sources (Simplify) close their listings when they disappear or flip inactive.
  Non-authoritative sources (Jobright) never close by disappearing.
- A job is open if any authoritative source says so (or, with none, if any source does). Its
  apply URL/ATS come from the best source: a direct link beats a Jobright redirect.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import func, insert, select, text, update
from sqlalchemy.orm import Session

from app.db import anonymous_session
from app.ingest.ats import detect_ats
from app.ingest.http import fetch_conditional
from app.ingest.normalize import dedupe_key
from app.ingest.types import FeedSource, IngestStats, Listing
from app.models import Job, JobSource, SourceState

log = logging.getLogger(__name__)

_RECOMPUTE_SQL = text(
    """
    WITH agg AS (
      SELECT job_id,
             bool_or(active) FILTER (WHERE authoritative) AS auth_active,
             count(*) FILTER (WHERE authoritative) AS n_auth,
             bool_or(active) AS any_active,
             (array_agg(url ORDER BY (ats = 'jobright_redirect'), active DESC, first_seen_at))[1]
               AS best_url,
             (array_agg(ats ORDER BY (ats = 'jobright_redirect'), active DESC, first_seen_at))[1]
               AS best_ats
      FROM job_sources
      WHERE job_id = ANY(:ids)
      GROUP BY job_id
    ), s AS (
      SELECT job_id, best_url, best_ats,
             CASE WHEN n_auth > 0 THEN auth_active ELSE any_active END AS open
      FROM agg
    )
    UPDATE jobs j
       SET is_active = s.open,
           url = s.best_url,
           ats = s.best_ats,
           closed_at = CASE WHEN s.open THEN NULL WHEN j.is_active THEN :now ELSE j.closed_at END,
           updated_at = :now
      FROM s
     WHERE j.id = s.job_id
       AND (j.is_active IS DISTINCT FROM s.open
            OR j.url IS DISTINCT FROM s.best_url
            OR j.ats IS DISTINCT FROM s.best_ats)
    """
)


def _job_content(listing: Listing) -> dict[str, Any]:
    return {
        "company": listing.company,
        "title": listing.title,
        "locations": list(listing.locations),
        "terms": list(listing.terms),
        "category": listing.category,
        "sponsorship": listing.sponsorship,
        "work_model": listing.work_model,
        "date_posted": listing.date_posted,
    }


def recompute_jobs(session: Session, job_ids: Iterable[UUID], now: datetime) -> None:
    ids = list(set(job_ids))
    if ids:
        session.execute(_RECOMPUTE_SQL, {"ids": ids, "now": now})


def apply_listings(
    session: Session,
    source: str,
    authoritative: bool,
    listings: Sequence[Listing],
    now: datetime,
) -> IngestStats:
    stats = IngestStats(source=source, fetched=len(listings))

    existing = {
        row.source_job_id: row
        for row in session.execute(
            select(JobSource.id, JobSource.source_job_id, JobSource.job_id, JobSource.active).where(
                JobSource.source == source
            )
        )
    }

    seen: set[str] = set()
    updates: list[dict[str, Any]] = []
    new: list[Listing] = []
    touched_jobs: set[UUID] = set()
    for listing in listings:
        if listing.source_job_id in seen:
            continue
        seen.add(listing.source_job_id)
        row = existing.get(listing.source_job_id)
        if row is not None:
            updates.append(
                {
                    "id": row.id,
                    "active": listing.active,
                    "url": listing.url,
                    "ats": detect_ats(listing.url),
                    "last_seen_at": now,
                }
            )
            touched_jobs.add(row.job_id)
            if row.active and not listing.active:
                stats.closed_sources += 1
        elif listing.active:
            new.append(listing)
        else:
            stats.skipped_inactive += 1

    # Cross-source de-dup candidates for new listings.
    keys = {dedupe_key(item.company, item.title, item.locations) for item in new}
    candidates: dict[str, tuple[UUID, bool]] = {}
    if keys:
        has_auth = func.bool_or(JobSource.authoritative).label("has_auth")
        rows = session.execute(
            select(Job.dedupe_key, Job.id, has_auth)
            .join(JobSource, JobSource.job_id == Job.id)
            .where(Job.dedupe_key.in_(keys), Job.is_custom.is_(False))
            .group_by(Job.id)
            .having(func.bool_and(JobSource.source != source))
            .order_by(Job.created_at)
        )
        for key, job_id, job_has_auth in rows:
            candidates.setdefault(key, (job_id, bool(job_has_auth)))

    new_jobs: list[dict[str, Any]] = []
    new_sources: list[dict[str, Any]] = []
    content_updates: dict[UUID, dict[str, Any]] = {}
    for item in new:
        key = dedupe_key(item.company, item.title, item.locations)
        ats = detect_ats(item.url)
        match = candidates.get(key)
        if match is not None:
            job_id, job_has_auth = match
            stats.merged += 1
            # An authoritative listing replaces content first seen in a Jobright table.
            if authoritative and not job_has_auth:
                content_updates[job_id] = {"id": job_id, **_job_content(item)}
        else:
            job_id = uuid.uuid4()
            new_jobs.append(
                {"id": job_id, "dedupe_key": key, "url": item.url, "ats": ats,
                 "is_active": True, **_job_content(item)}
            )  # fmt: skip
            stats.created_jobs += 1
        touched_jobs.add(job_id)
        new_sources.append(
            {
                "job_id": job_id,
                "source": source,
                "source_job_id": item.source_job_id,
                "url": item.url,
                "ats": ats,
                "active": True,
                "authoritative": authoritative,
                "raw": item.raw,
                "first_seen_at": now,
                "last_seen_at": now,
            }
        )

    if authoritative:
        closing = [row for sid, row in existing.items() if sid not in seen and row.active]
        for row in closing:
            updates.append({"id": row.id, "active": False})
            touched_jobs.add(row.job_id)
        stats.closed_sources += len(closing)

    if new_jobs:
        session.execute(insert(Job), new_jobs)
    if new_sources:
        session.execute(insert(JobSource), new_sources)
    if updates:
        session.execute(update(JobSource), updates)
    if content_updates:
        session.execute(update(Job), list(content_updates.values()))
    stats.updated = len(updates)
    recompute_jobs(session, touched_jobs, now)
    return stats


def run_source(
    source: FeedSource, client: httpx.Client, now: datetime | None = None
) -> IngestStats:
    """Fetch one feed (conditionally) and apply it in a single transaction."""
    now = now or datetime.now(UTC)
    started = time.perf_counter()
    with anonymous_session() as session:
        # One ingest per source at a time (beat + a manual run can overlap).
        session.execute(select(func.pg_advisory_xact_lock(func.hashtext(source.key))))
        state = session.get(SourceState, source.key)
        if state is None:
            state = SourceState(source=source.key)
            session.add(state)
        result = fetch_conditional(client, source.url, state.etag, state.last_modified)
        if result.not_modified:
            stats = IngestStats(source=source.key, status="not_modified")
        else:
            listings = source.parse(result.body, now)
            stats = apply_listings(session, source.key, source.authoritative, listings, now)
            state.etag, state.last_modified = result.etag, result.last_modified
        stats.duration_ms = int((time.perf_counter() - started) * 1000)
        state.last_run_at = now
        state.last_status = stats.status
        state.last_count = stats.fetched if stats.status == "ok" else state.last_count
        state.last_duration_ms = stats.duration_ms
    log.info("ingest finished", extra={"ctx": {"source": source.key, **stats.__dict__}})
    return stats


def run_all(sources: Sequence[FeedSource], client: httpx.Client) -> list[IngestStats]:
    results: list[IngestStats] = []
    for source in sources:
        try:
            results.append(run_source(source, client))
        except Exception as exc:  # one broken feed must not stop the others
            log.exception("ingest failed", extra={"ctx": {"source": source.key}})
            results.append(IngestStats(source=source.key, status="error", errors=[repr(exc)]))
    return results
