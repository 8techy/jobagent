"""Ingest pipeline against Postgres: upsert, cross-source de-dup on real fixtures, closing, ETag."""

from __future__ import annotations

import json
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select

from app.db import anonymous_session
from app.ingest.normalize import dedupe_key
from app.ingest.pipeline import apply_listings, run_source
from app.ingest.sources import jobright_source, parse_jobright, parse_simplify, simplify_source
from app.models import Job, JobSource, SourceState

pytestmark = pytest.mark.db

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 11, 25, 12, tzinfo=UTC)
SIMPLIFY = "simplify:SimplifyJobs/Summer2027-Internships"
JOBRIGHT_SWE = "jobright:jobright-ai/2026-Software-Engineer-Internship"
JOBRIGHT_DATA = "jobright:jobright-ai/2026-Data-Analysis-Internship"


def _simplify() -> list:  # type: ignore[type-arg]
    return parse_simplify((FIXTURES / "simplify_listings.json").read_bytes(), NOW)


def _jobright(name: str) -> list:  # type: ignore[type-arg]
    return parse_jobright((FIXTURES / name).read_bytes(), NOW)


def _ingest_all_fixtures() -> None:
    with anonymous_session() as s:
        apply_listings(s, SIMPLIFY, True, _simplify(), NOW)
        apply_listings(s, JOBRIGHT_SWE, False, _jobright("jobright_swe_readme.md"), NOW)
        apply_listings(s, JOBRIGHT_DATA, False, _jobright("jobright_data_readme.md"), NOW)


def test_first_seen_inactive_listings_are_skipped(clean_db: None) -> None:
    listings = _simplify()
    with anonymous_session() as s:
        stats = apply_listings(s, SIMPLIFY, True, listings, NOW)
        assert stats.skipped_inactive == sum(1 for x in listings if not x.active)
        assert stats.created_jobs == sum(1 for x in listings if x.active)
        assert s.scalar(select(func.count()).select_from(Job).where(Job.is_active.is_(False))) == 0


def test_dedupe_across_sources_on_real_fixtures(clean_db: None) -> None:
    """Jobright rows matching an active Simplify listing merge into it, keeping the direct link."""
    simplify_active_keys = {
        dedupe_key(x.company, x.title, x.locations) for x in _simplify() if x.active
    }
    jobright = _jobright("jobright_swe_readme.md") + _jobright("jobright_data_readme.md")
    expected_merges = sum(
        1 for x in jobright if dedupe_key(x.company, x.title, x.locations) in simplify_active_keys
    )
    assert expected_merges >= 10  # the fixtures were built to contain real overlaps

    with anonymous_session() as s:
        apply_listings(s, SIMPLIFY, True, _simplify(), NOW)
        swe = apply_listings(s, JOBRIGHT_SWE, False, _jobright("jobright_swe_readme.md"), NOW)
        data = apply_listings(s, JOBRIGHT_DATA, False, _jobright("jobright_data_readme.md"), NOW)
        assert swe.merged + data.merged == expected_merges

        ixl = s.scalars(
            select(Job).where(Job.dedupe_key == "ixl learning|software engineer intern|san mateo")
        ).all()
        assert len(ixl) == 1
        job = ixl[0]
        sources = {
            src.source for src in s.scalars(select(JobSource).where(JobSource.job_id == job.id))
        }
        assert sources == {SIMPLIFY, JOBRIGHT_SWE}
        assert job.ats != "jobright_redirect" and "jobright.ai" not in job.url  # direct link kept
        assert job.locations == ["San Mateo, CA"]  # Simplify content wins

        # Jobright-only jobs keep the redirect link until a user prepares them.
        lone = s.scalars(select(Job).where(Job.ats == "jobright_redirect").limit(1)).one()
        assert lone.is_active


def test_jobright_first_then_simplify_merges_and_takes_simplify_content(clean_db: None) -> None:
    with anonymous_session() as s:
        apply_listings(s, JOBRIGHT_SWE, False, _jobright("jobright_swe_readme.md"), NOW)
        stats = apply_listings(s, SIMPLIFY, True, _simplify(), NOW)
        assert stats.merged > 0
        job = s.scalars(
            select(Job).where(Job.dedupe_key == "ixl learning|software engineer intern|san mateo")
        ).one()
        assert job.locations == ["San Mateo, CA"]
        assert job.ats != "jobright_redirect"


def test_rerun_is_idempotent(clean_db: None) -> None:
    _ingest_all_fixtures()
    with anonymous_session() as s:
        before = s.scalar(select(func.count()).select_from(Job))
    _ingest_all_fixtures()
    with anonymous_session() as s:
        assert s.scalar(select(func.count()).select_from(Job)) == before


def test_closing_rules(clean_db: None) -> None:
    listings = [x for x in _simplify() if x.active]
    gone, flipped, kept = listings[0], listings[1], listings[2:]
    jr = _jobright("jobright_swe_readme.md")
    with anonymous_session() as s:
        apply_listings(s, SIMPLIFY, True, listings, NOW)
        apply_listings(s, JOBRIGHT_SWE, False, jr, NOW)

        later = NOW + timedelta(hours=1)
        stats = apply_listings(s, SIMPLIFY, True, [replace(flipped, active=False), *kept], later)
        assert stats.closed_sources == 2
        # Jobright README rotated: rows vanished, but that never closes a job.
        apply_listings(s, JOBRIGHT_SWE, False, jr[:10], later)

        def job_for(source: str, sid: str) -> Job:
            return s.scalars(
                select(Job)
                .join(JobSource)
                .where(JobSource.source == source, JobSource.source_job_id == sid)
            ).one()

        for listing in (gone, flipped):
            job = job_for(SIMPLIFY, listing.source_job_id)
            assert not job.is_active and job.closed_at == later
        assert job_for(SIMPLIFY, kept[0].source_job_id).is_active
        assert job_for(JOBRIGHT_SWE, jr[-1].source_job_id).is_active

        # Reappearing reopens it.
        apply_listings(s, SIMPLIFY, True, listings, later + timedelta(hours=1))
        reopened = job_for(SIMPLIFY, gone.source_job_id)
        assert reopened.is_active and reopened.closed_at is None


class _Feed:
    """Serves a body with an ETag and honours If-None-Match."""

    def __init__(self, body: bytes, etag: str) -> None:
        self.body, self.etag, self.requests, self.not_modified = body, etag, 0, 0

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.requests += 1
        if req.headers.get("if-none-match") == self.etag:
            self.not_modified += 1
            return httpx.Response(304, headers={"etag": self.etag})
        return httpx.Response(200, content=self.body, headers={"etag": self.etag})


def test_unchanged_feed_uses_etag_and_is_fast(clean_db: None) -> None:
    feed = _Feed((FIXTURES / "simplify_listings.json").read_bytes(), '"v1"')
    source = simplify_source("SimplifyJobs/Summer2027-Internships@dev")
    with httpx.Client(transport=httpx.MockTransport(feed)) as client:
        first = run_source(source, client, NOW)
        assert first.status == "ok" and first.created_jobs > 0
        started = time.perf_counter()
        second = run_source(source, client, NOW + timedelta(hours=1))
        elapsed = time.perf_counter() - started
    assert second.status == "not_modified" and feed.not_modified == 1
    assert elapsed < 3.0
    with anonymous_session() as s:
        state = s.get(SourceState, source.key)
        assert state is not None and state.etag == '"v1"' and state.last_status == "not_modified"


def test_failed_parse_does_not_store_etag(clean_db: None) -> None:
    feed = _Feed(b"{not json", '"broken"')
    source = jobright_source("jobright-ai/2026-Software-Engineer-Internship@master")
    source = replace(source, parse=lambda body, now: json.loads(body))
    with httpx.Client(transport=httpx.MockTransport(feed)) as client, pytest.raises(ValueError):
        run_source(source, client, NOW)
    with anonymous_session() as s:
        assert s.get(SourceState, source.key) is None  # whole run rolled back; next run refetches
