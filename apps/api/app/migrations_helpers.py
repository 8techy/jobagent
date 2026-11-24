"""Helpers for Alembic migrations. Every tenant table must go through `enable_tenant_rls`."""

from __future__ import annotations

import re

from alembic import op

_IDENT = re.compile(r"^[a-z_][a-z0-9_]*$")


def _ident(name: str) -> str:
    if not _IDENT.match(name):
        raise ValueError(f"unsafe identifier: {name!r}")
    return name


def enable_tenant_rls(table: str, column: str = "user_id") -> None:
    """Force RLS on `table` so rows are visible/writable only for `app.current_user_id`."""
    t, c = _ident(table), _ident(column)
    op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY tenant_isolation ON {t} "
        f"USING ({c} = app_private.current_user_id()) "
        f"WITH CHECK ({c} = app_private.current_user_id())"
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {t} TO app_user")


def disable_tenant_rls(table: str) -> None:
    t = _ident(table)
    op.execute(f"REVOKE ALL ON {t} FROM app_user")
    op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {t}")
    op.execute(f"ALTER TABLE {t} NO FORCE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {t} DISABLE ROW LEVEL SECURITY")
