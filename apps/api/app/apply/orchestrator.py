"""Application state machine (spec section 4). State lives in the DB; every transition writes an
`application_events` row and syncs the card's board column.

M1 ships queueing/cancelling and Jobright URL resolution. Later milestones add the work done in
each state (JD fetch, tailoring, form discovery, filling, approval-gated submit).
"""

from __future__ import annotations

from typing import Any, Final
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.apply.states import STATE_TO_COLUMN, TERMINAL_STATES
from app.models import Application, ApplicationEvent, UserJob

_WORKING: Final = frozenset(
    {"queued", "fetching_jd", "tailoring", "discovering_form", "drafting_answers", "filling_form"}
)

ALLOWED: Final[dict[str, frozenset[str]]] = {
    "queued": frozenset({"fetching_jd", "awaiting_human"}),
    "fetching_jd": frozenset({"tailoring", "awaiting_human"}),
    "tailoring": frozenset({"discovering_form", "awaiting_human"}),
    "discovering_form": frozenset({"drafting_answers", "filling_form", "awaiting_human"}),
    "drafting_answers": frozenset({"awaiting_answers", "filling_form"}),
    "awaiting_answers": frozenset({"drafting_answers", "filling_form"}),
    "filling_form": frozenset({"awaiting_human", "awaiting_submit_approval"}),
    # After the user handles a CAPTCHA/login/unknown field, resume where the agent was.
    "awaiting_human": _WORKING | {"awaiting_submit_approval"},
    # NO from the user sends it back to filling; only YES moves it to submitting.
    "awaiting_submit_approval": frozenset({"submitting", "filling_form"}),
    "submitting": frozenset({"submitted", "awaiting_human"}),
}


class InvalidTransition(ValueError):
    pass


def active_application(session: Session, user_job_id: UUID) -> Application | None:
    return session.scalars(
        select(Application).where(
            Application.user_job_id == user_job_id,
            Application.state.not_in(TERMINAL_STATES),
        )
    ).one_or_none()


def _event(
    session: Session, app: Application, from_state: str | None, to_state: str,
    detail: dict[str, Any] | None,
) -> None:  # fmt: skip
    session.add(
        ApplicationEvent(
            user_id=app.user_id,
            application_id=app.id,
            from_state=from_state,
            to_state=to_state,
            detail=detail,
        )
    )


def transition(
    session: Session, app: Application, to_state: str, detail: dict[str, Any] | None = None
) -> None:
    from_state = app.state
    if from_state in TERMINAL_STATES:
        raise InvalidTransition(f"{from_state} is terminal")
    if to_state not in {"failed", "cancelled"} and to_state not in ALLOWED.get(from_state, ()):
        raise InvalidTransition(f"{from_state} -> {to_state}")
    app.state = to_state
    if to_state == "awaiting_human":
        app.awaiting_reason = (detail or {}).get("reason")
    elif from_state == "awaiting_human":
        app.awaiting_reason = None
    _event(session, app, from_state, to_state, detail)
    column = STATE_TO_COLUMN.get(to_state)
    if column is not None:
        user_job = session.get(UserJob, app.user_job_id)
        if user_job is not None:
            user_job.status = column
    session.flush()


def queue_application(session: Session, user_job: UserJob) -> tuple[Application, bool]:
    """Create a queued application for the card unless one is active. Returns (app, created)."""
    existing = active_application(session, user_job.id)
    if existing is not None:
        return existing, False
    app = Application(
        user_id=user_job.user_id, user_job_id=user_job.id, job_id=user_job.job_id, state="queued"
    )
    session.add(app)
    session.flush()
    _event(session, app, None, "queued", {"trigger": "user_moved_to_prepare"})
    user_job.status = "prepare"
    session.flush()
    return app, True


def cancel_active(session: Session, user_job: UserJob, reason: str) -> Application | None:
    app = active_application(session, user_job.id)
    if app is not None:
        transition(session, app, "cancelled", {"reason": reason})
    return app


def record_note(session: Session, app: Application, detail: dict[str, Any]) -> None:
    """An event that doesn't change state (e.g. 'apply URL resolved')."""
    _event(session, app, app.state, app.state, detail)
    session.flush()
