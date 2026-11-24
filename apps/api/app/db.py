"""Database engines and tenant-scoped sessions.

Every unit of work that touches tenant data must go through `tenant_session(user_id)`, which sets
the transaction-local `app.current_user_id` that the RLS policies read. A session without it sees
zero tenant rows (fail closed).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from uuid import UUID

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from app.config import get_settings


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return create_engine(get_settings().database_url, pool_pre_ping=True, pool_size=10)


@contextmanager
def tenant_session(user_id: UUID) -> Iterator[Session]:
    """A transaction in which RLS policies resolve to `user_id`. Commits on success."""
    with Session(get_engine()) as session, session.begin():
        session.execute(
            text("SELECT set_config('app.current_user_id', :uid, true)"),
            {"uid": str(user_id)},
        )
        yield session


@contextmanager
def anonymous_session() -> Iterator[Session]:
    """A transaction with no tenant: only global tables and SECURITY DEFINER functions."""
    with Session(get_engine()) as session, session.begin():
        yield session


def ensure_user(session: Session, email: str, name: str | None) -> UUID:
    """Look up or provision the app user for a verified email (see DECISIONS D4/D5)."""
    result = session.execute(
        text("SELECT app_private.ensure_user(:email, :name)"),
        {"email": email, "name": name},
    ).scalar_one()
    return UUID(str(result))
