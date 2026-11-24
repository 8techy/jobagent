from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import UserSettings
from app.worker.celery_app import celery_app
from app.worker.tenancy import run_as_tenant


@celery_app.task(name="system.ping")
def ping() -> str:
    return "pong"


def _visible_settings_count(session: Session, user_id: UUID) -> int:
    # Without a user filter: RLS alone must restrict this to the tenant's own row.
    return len(session.scalars(select(UserSettings)).all())


@celery_app.task(name="system.tenant_probe")
def tenant_probe(user_id: str) -> int:
    """Diagnostic: how many settings rows the worker sees as `user_id` (always 1)."""
    return run_as_tenant(user_id, _visible_settings_count)
