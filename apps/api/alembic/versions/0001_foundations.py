"""Foundations: RLS helpers, users, user_settings, Auth.js schema.

Revision ID: 0001
Revises:
Create Date: 2026-11-23
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.migrations_helpers import disable_tenant_rls, enable_tenant_rls

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- private helpers -------------------------------------------------------------------
    op.execute("CREATE SCHEMA app_private")
    op.execute("REVOKE ALL ON SCHEMA app_private FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA app_private TO app_user, app_definer")
    op.execute("GRANT CREATE ON SCHEMA app_private TO app_definer")
    op.execute(
        """
        CREATE FUNCTION app_private.current_user_id() RETURNS uuid
        LANGUAGE sql STABLE PARALLEL SAFE AS $$
          SELECT nullif(current_setting('app.current_user_id', true), '')::uuid
        $$
        """
    )
    op.execute("GRANT EXECUTE ON FUNCTION app_private.current_user_id() TO app_user, app_definer")

    # --- users -------------------------------------------------------------------------------
    op.create_table(
        "users",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("is_admin", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("email = lower(email)", name="email_lowercase"),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.execute("ALTER TABLE users ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE users FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY self_only ON users "
        "USING (id = app_private.current_user_id()) "
        "WITH CHECK (id = app_private.current_user_id())"
    )
    # Runtime role may read itself and change only its display name. Creation goes through
    # ensure_user(); is_admin/email are not writable from the app role.
    op.execute("GRANT SELECT ON users TO app_user")
    op.execute("GRANT UPDATE (name, updated_at) ON users TO app_user")
    op.execute("GRANT SELECT, INSERT, UPDATE ON users TO app_definer")

    # --- user_settings -----------------------------------------------------------------------
    op.create_table(
        "user_settings",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("timezone", sa.String(64), server_default="UTC", nullable=False),
        sa.Column(
            "quiet_hours_start", sa.Time(), server_default=sa.text("'22:00'"), nullable=False
        ),
        sa.Column("quiet_hours_end", sa.Time(), server_default=sa.text("'08:00'"), nullable=False),
        sa.Column(
            "daily_submission_cap", sa.Integer(), server_default=sa.text("15"), nullable=False
        ),
        sa.Column("min_match_score", sa.Integer(), server_default=sa.text("70"), nullable=False),
        sa.Column("agent_paused", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("daily_submission_cap BETWEEN 1 AND 50", name="cap_range"),
        sa.CheckConstraint("min_match_score BETWEEN 0 AND 100", name="score_range"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_user_settings_user_id_users", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", name="pk_user_settings"),
    )
    enable_tenant_rls("user_settings")
    op.execute("GRANT SELECT, INSERT ON user_settings TO app_definer")

    # --- ensure_user (SECURITY DEFINER, owned by BYPASSRLS app_definer) -------------------------
    op.execute(
        """
        CREATE FUNCTION app_private.ensure_user(p_email text, p_name text) RETURNS uuid
        LANGUAGE plpgsql SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
          v_email text := lower(btrim(p_email));
          v_id uuid;
        BEGIN
          IF v_email IS NULL OR v_email !~ '^[^@\\s]+@[^@\\s]+$' THEN
            RAISE EXCEPTION 'invalid email' USING ERRCODE = '22023';
          END IF;
          INSERT INTO public.users AS u (email, name)
            VALUES (v_email, nullif(btrim(p_name), ''))
          ON CONFLICT (email) DO UPDATE SET name = coalesce(u.name, EXCLUDED.name)
          RETURNING u.id INTO v_id;
          INSERT INTO public.user_settings (user_id) VALUES (v_id)
          ON CONFLICT (user_id) DO NOTHING;
          RETURN v_id;
        END
        $$
        """
    )
    op.execute("ALTER FUNCTION app_private.ensure_user(text, text) OWNER TO app_definer")
    op.execute("REVOKE ALL ON FUNCTION app_private.ensure_user(text, text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app_private.ensure_user(text, text) TO app_user")

    # --- Auth.js tables (@auth/pg-adapter schema), used only by the web app's app_auth role ----
    op.execute("CREATE SCHEMA auth")
    op.execute("REVOKE ALL ON SCHEMA auth FROM PUBLIC")
    op.execute(
        """
        CREATE TABLE auth.verification_token (
          identifier TEXT NOT NULL,
          expires TIMESTAMPTZ NOT NULL,
          token TEXT NOT NULL,
          PRIMARY KEY (identifier, token)
        );
        CREATE TABLE auth.accounts (
          id SERIAL PRIMARY KEY,
          "userId" INTEGER NOT NULL,
          type VARCHAR(255) NOT NULL,
          provider VARCHAR(255) NOT NULL,
          "providerAccountId" VARCHAR(255) NOT NULL,
          refresh_token TEXT,
          access_token TEXT,
          expires_at BIGINT,
          id_token TEXT,
          scope TEXT,
          session_state TEXT,
          token_type TEXT
        );
        CREATE TABLE auth.sessions (
          id SERIAL PRIMARY KEY,
          "userId" INTEGER NOT NULL,
          expires TIMESTAMPTZ NOT NULL,
          "sessionToken" VARCHAR(255) NOT NULL
        );
        CREATE TABLE auth.users (
          id SERIAL PRIMARY KEY,
          name VARCHAR(255),
          email VARCHAR(255),
          "emailVerified" TIMESTAMPTZ,
          image TEXT
        );
        CREATE UNIQUE INDEX auth_users_email_key ON auth.users (lower(email));
        CREATE UNIQUE INDEX auth_accounts_provider_key
          ON auth.accounts (provider, "providerAccountId");
        """
    )
    op.execute("GRANT USAGE ON SCHEMA auth TO app_auth")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA auth TO app_auth")
    op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA auth TO app_auth")


def downgrade() -> None:
    op.execute("DROP SCHEMA auth CASCADE")
    op.execute("DROP FUNCTION app_private.ensure_user(text, text)")
    disable_tenant_rls("user_settings")
    op.drop_table("user_settings")
    op.execute("REVOKE ALL ON users FROM app_user, app_definer")
    op.drop_table("users")
    op.execute("DROP FUNCTION app_private.current_user_id()")
    op.execute("DROP SCHEMA app_private")
