-- Cluster/database bootstrap. Runs as a superuser, once per database, BEFORE Alembic.
-- Idempotent. Usage:
--   psql -v ON_ERROR_STOP=1 -v owner_pw=... -v user_pw=... -v auth_pw=... -f bootstrap.sql
-- See docs/DECISIONS.md (D4) for what each role is for.

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_owner') THEN
    CREATE ROLE app_owner LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEROLE;
  END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_user') THEN
    CREATE ROLE app_user LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEROLE NOINHERIT;
  END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_auth') THEN
    CREATE ROLE app_auth LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEROLE NOINHERIT;
  END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_definer') THEN
    CREATE ROLE app_definer NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEROLE;
  END IF;
END
$$;

ALTER ROLE app_owner PASSWORD :'owner_pw';
ALTER ROLE app_user PASSWORD :'user_pw';
ALTER ROLE app_auth PASSWORD :'auth_pw';
ALTER ROLE app_auth SET search_path = auth;

-- app_owner must be able to hand function ownership to app_definer.
GRANT app_definer TO app_owner;

SELECT format('GRANT CONNECT, TEMPORARY ON DATABASE %I TO app_owner, app_user, app_auth', current_database())
\gexec
SELECT format('GRANT CREATE ON DATABASE %I TO app_owner', current_database())
\gexec

-- Extensions need superuser; create them here so migrations don't.
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

ALTER SCHEMA public OWNER TO app_owner;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO app_user, app_definer;
