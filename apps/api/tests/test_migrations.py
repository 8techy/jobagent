from __future__ import annotations

from typing import Any

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import text

from app.models import Base
from tests.conftest import alembic_config

pytestmark = pytest.mark.db


def test_downgrade_then_upgrade_roundtrip(owner_engine: Any) -> None:
    cfg = alembic_config()
    command.downgrade(cfg, "base")
    with owner_engine.connect() as conn:
        left = conn.execute(
            text(
                "SELECT count(*) FROM pg_tables WHERE schemaname IN ('public', 'auth')"
                " AND tablename <> 'alembic_version'"
            )
        ).scalar_one()
    assert left == 0
    command.upgrade(cfg, "head")


def test_every_user_id_table_has_forced_rls(owner_engine: Any) -> None:
    with owner_engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
                       EXISTS (SELECT 1 FROM pg_policy p WHERE p.polrelid = c.oid) AS has_policy
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relkind = 'r'
                  AND (EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = c.oid
                               AND a.attname = 'user_id' AND NOT a.attisdropped)
                       OR c.relname = 'users')
                """
            )
        ).all()
    assert rows, "expected tenant tables"
    bad = [
        r.relname for r in rows if not (r.relrowsecurity and r.relforcerowsecurity and r.has_policy)
    ]
    assert bad == []


def test_models_match_migrations(owner_engine: Any) -> None:
    with owner_engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []
