"""The caller's kanban board. RLS guarantees every query here only sees the caller's cards."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.apply import tasks as apply_tasks
from app.apply.orchestrator import active_application, cancel_active, queue_application
from app.apply.states import STATE_TO_COLUMN, TERMINAL_STATES
from app.auth import CurrentPrincipal, TenantDB
from app.models import Application, Job, UserJob
from app.schemas import (
    AddToBoardIn,
    ApplicationSummary,
    BoardCardOut,
    BoardOut,
    JobOut,
    MoveCardIn,
)

router = APIRouter(prefix="/board", tags=["board"])


def _card(user_job: UserJob, job: Job, app: Application | None) -> BoardCardOut:
    return BoardCardOut(
        id=user_job.id,
        status=user_job.status,
        score=user_job.score,
        score_explanation=user_job.score_explanation,
        created_at=user_job.created_at,
        updated_at=user_job.updated_at,
        job=JobOut.model_validate(job),
        application=ApplicationSummary.model_validate(app) if app else None,
    )


def card_for(db: Session, user_job: UserJob) -> BoardCardOut:
    db.flush()
    db.refresh(user_job)
    job = db.get(Job, user_job.job_id)
    assert job is not None
    latest = db.scalars(
        select(Application)
        .where(Application.user_job_id == user_job.id)
        .order_by(Application.created_at.desc())
        .limit(1)
    ).first()
    return _card(user_job, job, latest)


def _get_card(db: Session, card_id: UUID) -> UserJob:
    user_job = db.get(UserJob, card_id)
    if user_job is None:  # missing, or another user's card (invisible under RLS)
        raise HTTPException(status_code=404, detail="card not found")
    return user_job


@router.get("")
def get_board(db: TenantDB) -> BoardOut:
    rows = db.execute(
        select(UserJob, Job)
        .join(Job, Job.id == UserJob.job_id)
        .where(UserJob.hidden.is_(False))
        .order_by(UserJob.updated_at.desc())
    ).all()
    apps: dict[UUID, Application] = {}
    for app in db.scalars(select(Application).order_by(Application.created_at)):
        apps[app.user_job_id] = app  # latest wins
    return BoardOut(cards=[_card(uj, job, apps.get(uj.id)) for uj, job in rows])


@router.post("", status_code=201)
def add_to_board(body: AddToBoardIn, principal: CurrentPrincipal, db: TenantDB) -> BoardCardOut:
    job = db.get(Job, body.job_id)
    if job is None or job.is_custom:
        raise HTTPException(status_code=404, detail="job not found")
    db.execute(
        pg_insert(UserJob)
        .values(user_id=principal.user_id, job_id=job.id, status="inbox")
        .on_conflict_do_nothing(constraint="uq_user_jobs_user_job")
    )
    user_job = db.scalars(select(UserJob).where(UserJob.job_id == job.id)).one()
    if user_job.hidden:
        user_job.hidden = False
    return card_for(db, user_job)


@router.patch("/{card_id}")
def move_card(
    card_id: UUID, body: MoveCardIn, principal: CurrentPrincipal, db: TenantDB
) -> BoardCardOut:
    user_job = _get_card(db, card_id)
    target = body.status
    active = active_application(db, user_job.id)

    if target == "prepare":
        if active is not None:
            # Already being worked on: the column follows the agent's state.
            user_job.status = STATE_TO_COLUMN.get(active.state, "prepare")
        else:
            app, _ = queue_application(db, user_job)
            db.flush()
            apply_tasks.enqueue_start(principal.user_id, app.id)
    else:
        if active is not None and active.state not in TERMINAL_STATES:
            cancel_active(db, user_job, reason=f"user_moved_to_{target}")
        user_job.status = target
    return card_for(db, user_job)
