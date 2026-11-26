"""Application orchestrator states (spec section 4) and kanban board columns."""

from __future__ import annotations

from typing import Final, Literal, get_args

ApplicationState = Literal[
    "queued",
    "fetching_jd",
    "tailoring",
    "discovering_form",
    "drafting_answers",
    "awaiting_answers",
    "filling_form",
    "awaiting_human",
    "awaiting_submit_approval",
    "submitting",
    "submitted",
    "failed",
    "cancelled",
]
APPLICATION_STATES: Final[tuple[str, ...]] = get_args(ApplicationState)
TERMINAL_STATES: Final[frozenset[str]] = frozenset({"submitted", "failed", "cancelled"})

BoardStatus = Literal[
    "inbox", "prepare", "needs_you", "ready_to_submit", "applied", "interview", "closed"
]
BOARD_STATUSES: Final[tuple[str, ...]] = get_args(BoardStatus)

# Which column an application in a given state belongs in. The orchestrator writes this to
# user_jobs.status on every transition, so the board has a single source of truth.
STATE_TO_COLUMN: Final[dict[str, BoardStatus]] = {
    "queued": "prepare",
    "fetching_jd": "prepare",
    "tailoring": "prepare",
    "discovering_form": "prepare",
    "drafting_answers": "prepare",
    "filling_form": "prepare",
    "submitting": "prepare",
    "awaiting_answers": "needs_you",
    "awaiting_human": "needs_you",
    "awaiting_submit_approval": "ready_to_submit",
    "submitted": "applied",
}


def sql_in(values: tuple[str, ...]) -> str:
    """Render a CHECK-constraint IN list from trusted constants."""
    return ", ".join(f"'{v}'" for v in values)
