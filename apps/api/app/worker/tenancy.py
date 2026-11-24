"""Run worker logic inside a tenant-scoped (RLS) transaction.

Task bodies that touch tenant data take `(session, user_id, ...)` and are wrapped with
`run_as_tenant`, so a worker can never read another user's rows by accident.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Concatenate
from uuid import UUID

from sqlalchemy.orm import Session

from app.db import tenant_session
from app.logging_setup import user_id_var


def run_as_tenant[**P, R](
    user_id: UUID | str,
    fn: Callable[Concatenate[Session, UUID, P], R],
    *args: P.args,
    **kwargs: P.kwargs,
) -> R:
    uid = UUID(str(user_id))
    token = user_id_var.set(str(uid))
    try:
        with tenant_session(uid) as session:
            return fn(session, uid, *args, **kwargs)
    finally:
        user_id_var.reset(token)
