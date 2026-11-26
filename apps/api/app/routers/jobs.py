"""Browse the global job catalog and add custom job URLs."""

from __future__ import annotations

import hashlib
from typing import Annotated, Any
from urllib.parse import urlsplit

from fastapi import APIRouter, Query
from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.auth import CurrentPrincipal, TenantDB
from app.ingest.ats import detect_ats, hostname
from app.ingest.normalize import dedupe_key
from app.models import Job, JobSource, UserJob
from app.routers.board import card_for
from app.schemas import (
    BoardCardOut,
    CustomJobIn,
    FacetCount,
    JobFacetsOut,
    JobListItem,
    JobListOut,
    JobOut,
)

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@router.get("")
def list_jobs(
    db: TenantDB,
    q: Annotated[str | None, Query(max_length=200)] = None,
    ats: Annotated[str | None, Query(max_length=40)] = None,
    location: Annotated[str | None, Query(max_length=100)] = None,
    term: Annotated[str | None, Query(max_length=40)] = None,
    category: Annotated[str | None, Query(max_length=80)] = None,
    include_closed: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> JobListOut:
    # Custom (user-pasted) jobs are never listed: they'd reveal another user's activity.
    conds: list[ColumnElement[bool]] = [Job.is_custom.is_(False)]
    if not include_closed:
        conds.append(Job.is_active.is_(True))
    if q:
        pattern = f"%{_escape_like(q.strip())}%"
        conds.append(or_(Job.company.ilike(pattern), Job.title.ilike(pattern)))
    if ats:
        conds.append(Job.ats == ats)
    if location:
        pattern = f"%{_escape_like(location.strip())}%"
        conds.append(func.array_to_string(Job.locations, " | ").ilike(pattern))
    if term:
        conds.append(Job.terms.contains([term]))
    if category:
        conds.append(Job.category == category)
    where = and_(*conds)

    total = db.scalar(select(func.count()).select_from(Job).where(where)) or 0
    # RLS restricts user_jobs to the caller, so this outer join only ever sees their own board.
    rows = db.execute(
        select(Job, UserJob.id.is_not(None).label("on_board"))
        .outerjoin(UserJob, UserJob.job_id == Job.id)
        .where(where)
        .order_by(Job.date_posted.desc().nulls_last(), Job.id)
        .limit(limit)
        .offset(offset)
    ).all()
    items = [
        JobListItem(**JobOut.model_validate(job).model_dump(), on_board=bool(on_board))
        for job, on_board in rows
    ]
    return JobListOut(items=items, total=total, limit=limit, offset=offset)


@router.get("/facets")
def job_facets(db: TenantDB) -> JobFacetsOut:
    base = and_(Job.is_active.is_(True), Job.is_custom.is_(False))

    def counts(column: Any) -> list[FacetCount]:
        rows = db.execute(
            select(column.label("v"), func.count().label("n"))
            .where(base, column.is_not(None))
            .group_by("v")
            .order_by(func.count().desc())
            .limit(30)
        ).all()
        return [FacetCount(value=str(v), count=int(n)) for v, n in rows]

    term = func.unnest(Job.terms).label("term")
    term_rows = db.execute(
        select(term, func.count())
        .where(base)
        .group_by(term)
        .order_by(func.count().desc())
        .limit(30)
    ).all()
    return JobFacetsOut(
        ats=counts(Job.ats),
        terms=[FacetCount(value=str(v), count=int(n)) for v, n in term_rows],
        categories=counts(Job.category),
    )


# ATSes whose first path segment is the company's board slug, e.g. boards.greenhouse.io/figma/...
_PATH_SLUG_ATS = frozenset(
    {"greenhouse", "lever", "ashby", "workable", "smartrecruiters", "rippling"}
)


def _guess_company(url: str, ats: str) -> str:
    host = hostname(url)
    slug = ""
    if ats in _PATH_SLUG_ATS:
        slug = next((p for p in urlsplit(url).path.split("/") if p), "")
    elif ats in {"workday", "icims", "eightfold", "bamboohr"}:
        slug = host.split(".")[0].removeprefix("careers-")
    if not slug:
        labels = [p for p in host.split(".") if p not in {"www", "jobs", "careers", "apply"}]
        slug = labels[-2] if len(labels) >= 2 else host
    return slug.replace("-", " ").replace("_", " ").strip().title() or "Unknown company"


def _get_or_create_custom_job(db: Session, body: CustomJobIn) -> Job:
    # Already in the catalog under this exact URL? Use that job.
    existing = db.scalars(
        select(Job).where(Job.url == body.url, Job.is_custom.is_(False)).limit(1)
    ).first()
    if existing is not None:
        return existing

    source_id = hashlib.sha256(body.url.encode()).hexdigest()
    found = db.scalars(
        select(Job)
        .join(JobSource, JobSource.job_id == Job.id)
        .where(JobSource.source == "custom", JobSource.source_job_id == source_id)
    ).first()
    if found is not None:
        return found

    ats = detect_ats(body.url)
    company = (body.company or "").strip() or _guess_company(body.url, ats)
    title = (body.title or "").strip() or "Untitled role"
    job = Job(
        dedupe_key=dedupe_key(company, title, ()),
        company=company,
        title=title,
        url=body.url,
        ats=ats,
        is_custom=True,
    )
    db.add(job)
    db.flush()
    db.execute(
        pg_insert(JobSource)
        .values(
            job_id=job.id, source="custom", source_job_id=source_id, url=body.url,
            ats=job.ats, active=True, authoritative=False,
        )
        .on_conflict_do_nothing(constraint="uq_job_sources_source_job")
    )  # fmt: skip
    return job


@router.post("/custom", status_code=201)
def add_custom_job(body: CustomJobIn, principal: CurrentPrincipal, db: TenantDB) -> BoardCardOut:
    """Paste-a-URL: add any job posting to the caller's Inbox."""
    job = _get_or_create_custom_job(db, body)
    db.execute(
        pg_insert(UserJob)
        .values(user_id=principal.user_id, job_id=job.id, status="inbox")
        .on_conflict_do_nothing(constraint="uq_user_jobs_user_job")
    )
    user_job = db.scalars(select(UserJob).where(UserJob.job_id == job.id)).one()
    return card_for(db, user_job)
