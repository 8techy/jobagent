"""Tenant isolation at the database layer (non-negotiable #6).

These run as the runtime role `app_user`, exactly like the API and workers.
"""

from __future__ import annotations

from uuid import UUID

import pytest
from sqlalchemy import select, text, update
from sqlalchemy.exc import DBAPIError

from app.db import anonymous_session, ensure_user, tenant_session
from app.models import User, UserSettings
from app.worker.tasks import _visible_settings_count
from app.worker.tenancy import run_as_tenant

pytestmark = pytest.mark.db


@pytest.fixture
def two_users(clean_db: None) -> tuple[UUID, UUID]:
    with anonymous_session() as s:
        a = ensure_user(s, "a@example.com", "A")
        b = ensure_user(s, "b@example.com", "B")
    assert a != b
    return a, b


def _sqlstate(exc: DBAPIError) -> str | None:
    return getattr(exc.orig, "sqlstate", None)


def test_select_sees_only_own_rows(two_users: tuple[UUID, UUID]) -> None:
    a, _ = two_users
    with tenant_session(a) as s:
        assert [u.id for u in s.scalars(select(User))] == [a]
        assert [r.user_id for r in s.scalars(select(UserSettings))] == [a]


def test_cannot_update_or_delete_other_tenant(two_users: tuple[UUID, UUID]) -> None:
    a, b = two_users
    with tenant_session(a) as s:
        res = s.execute(
            update(UserSettings).where(UserSettings.user_id == b).values(daily_submission_cap=1)
        )
        assert res.rowcount == 0  # type: ignore[attr-defined]
        res = s.execute(text("DELETE FROM user_settings WHERE user_id = :b"), {"b": b})
        assert res.rowcount == 0  # type: ignore[attr-defined]
        res = s.execute(text("UPDATE users SET name = 'pwned' WHERE id = :b"), {"b": b})
        assert res.rowcount == 0  # type: ignore[attr-defined]
    with tenant_session(b) as s:
        row = s.scalars(select(UserSettings)).one()
        assert row.daily_submission_cap == 15
        assert s.scalars(select(User)).one().name == "B"


def test_cannot_insert_row_for_other_tenant(two_users: tuple[UUID, UUID]) -> None:
    a, b = two_users
    with pytest.raises(DBAPIError) as exc_info, tenant_session(a) as s:
        s.execute(text("INSERT INTO user_settings (user_id) VALUES (:b)"), {"b": b})
    assert _sqlstate(exc_info.value) == "42501"  # insufficient_privilege (RLS WITH CHECK)


def test_no_tenant_context_sees_nothing(two_users: tuple[UUID, UUID]) -> None:
    with anonymous_session() as s:
        assert s.scalars(select(User)).all() == []
        assert s.scalars(select(UserSettings)).all() == []


def test_runtime_role_cannot_escalate(two_users: tuple[UUID, UUID]) -> None:
    a, _ = two_users
    for stmt in (
        "ALTER TABLE user_settings DISABLE ROW LEVEL SECURITY",
        "ALTER TABLE users NO FORCE ROW LEVEL SECURITY",
        "SET ROLE app_definer",
        "SET ROLE app_owner",
        "UPDATE users SET is_admin = true",
        "UPDATE users SET email = 'x@example.com'",
        "SELECT * FROM auth.users",
    ):
        with pytest.raises(DBAPIError), tenant_session(a) as s:
            s.execute(text(stmt))


def test_worker_tasks_are_tenant_scoped(two_users: tuple[UUID, UUID]) -> None:
    a, b = two_users
    assert run_as_tenant(a, _visible_settings_count) == 1
    assert run_as_tenant(str(b), _visible_settings_count) == 1


def test_ensure_user_rejects_bad_email(clean_db: None) -> None:
    with pytest.raises(DBAPIError), anonymous_session() as s:
        ensure_user(s, "no-at-sign", None)
