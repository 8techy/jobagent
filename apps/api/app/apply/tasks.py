"""Orchestrator Celery tasks. Every task body runs inside an RLS-scoped tenant transaction."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.apply.orchestrator import record_note, transition
from app.ingest.ats import detect_ats
from app.ingest.http import make_client
from app.ingest.resolve import resolve_jobright
from app.logging_setup import application_id_var
from app.models import Application, Job, JobSource
from app.worker.celery_app import celery_app
from app.worker.tenancy import run_as_tenant

log = logging.getLogger(__name__)


class ApplicationNotVisibleYet(Exception):
    """The API enqueues right before its transaction commits; retry briefly."""


def _start(session: Session, user_id: UUID, application_id: str) -> str:
    app = session.get(Application, UUID(application_id))
    if app is None:
        raise ApplicationNotVisibleYet(application_id)
    application_id_var.set(str(app.id))
    if app.state != "queued":
        return app.state
    job = session.get(Job, app.job_id)
    if job is None:
        transition(session, app, "failed", {"reason": "job_missing"})
        return app.state

    if job.ats == "jobright_redirect" and not app.apply_url:
        with make_client() as client:
            resolved = resolve_jobright(job.url, client)
        if resolved is None:
            transition(session, app, "awaiting_human", {"reason": "manual_url"})
            return app.state
        app.apply_url = resolved
        # Shared improvement: later users get the direct link without another lookup. Stored as
        # its own (non-authoritative) source so ingest's best-URL recompute keeps preferring it.
        session.execute(
            pg_insert(JobSource)
            .values(
                job_id=job.id, source="resolved", source_job_id=str(job.id), url=resolved,
                ats=detect_ats(resolved), active=True, authoritative=False,
            )
            .on_conflict_do_nothing(constraint="uq_job_sources_source_job")
        )  # fmt: skip
        job.url, job.ats = resolved, detect_ats(resolved)
        record_note(session, app, {"note": "apply_url_resolved", "ats": job.ats})
    elif not app.apply_url:
        app.apply_url = job.url
    # M3+ continue from here (fetching_jd -> tailoring -> ...).
    return app.state


@celery_app.task(
    name="apply.start",
    autoretry_for=(ApplicationNotVisibleYet,),
    retry_backoff=1,
    max_retries=5,
)
def start_application(user_id: str, application_id: str) -> Any:
    return run_as_tenant(user_id, _start, application_id)


def enqueue_start(user_id: UUID, application_id: UUID) -> None:
    """Indirection so the API (and tests) don't depend on a live broker."""
    start_application.apply_async(args=[str(user_id), str(application_id)], countdown=1)
