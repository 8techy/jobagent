# Progress

_Last updated: 2026-11-23_

## Done

### M0 – Foundations (code complete; acceptance not yet verified, see Known issues)
- Monorepo: npm workspaces (`apps/web`, `packages/shared`) + Python package `apps/api`
- `docker-compose.yml`: db (pgvector pg16), redis, mailpit, migrate, api, worker, beat, web, mock-ats
- DB roles bootstrap (`infra/postgres/bootstrap.sql`): app_owner / app_user / app_auth / app_definer
- Alembic `0001`: `users`, `user_settings` with forced RLS, `app_private.current_user_id()`,
  `app_private.ensure_user()` (SECURITY DEFINER), and the Auth.js `auth` schema. Downgrade written.
- API: JWT verification (iss/aud/exp/max lifetime), user provisioning, `/me`, `PATCH /me/settings`,
  `/health`, `/ready`, JSON logs with trace/user ids, optional Sentry
- Worker: Celery app, `run_as_tenant` helper, `system.ping` and `system.tenant_probe` tasks
- Web: Auth.js v5 (magic link via Nodemailer + optional Google), protected dashboard showing the
  7-column empty board, login/check-email pages, `/legal/terms`, `/legal/privacy`, `/sms-consent`
  templates with a counsel banner, server-side API client
- `packages/shared`: generated `schema.d.ts` from `openapi.json`
- Tests: `apps/api/tests` (auth, route-auth coverage, RLS isolation, migration roundtrip,
  models-vs-migration drift, forced RLS on every `user_id` table); `apps/web/e2e/signup.spec.ts`
- CI: api (ruff, mypy strict, alembic up/down/up, pytest with REQUIRE_DB=1), web (shared-types
  drift, eslint, tsc, build), gitleaks, compose + Playwright e2e

### Verified locally (Windows, no Docker)
- `ruff check`, `ruff format --check`, `mypy` (strict): clean
- `pytest`: 11 passed, 13 DB tests skipped (no Postgres on this machine)
- `eslint`, `tsc --noEmit`, `next build`: clean
- Dev server: `/` redirects unauthenticated users to `/login`; login, check-email, legal and
  sms-consent pages render

## In progress
- Nothing. M0 is waiting on a run with Postgres (see below).

## Next
1. Run the 13 DB tests + compose stack + Playwright E2E (needs Docker, or the first CI run).
2. Fix whatever that surfaces, then start M1 (ingestion + kanban).

## Known issues / unverified
- **Not yet run against a real Postgres.** RLS, migration and sign-up tests are written but were
  skipped locally because Docker/Postgres isn't installed on the dev machine.
- `docker compose up` and the Playwright sign-up E2E have not been executed yet.
- Local dev venv is Python 3.14; images and CI use 3.12 (code avoids 3.13+ features).

## Demo note (M0)
A user can open the app, enter an email, click the magic link (from Mailpit locally), and land on
their own empty kanban dashboard. A second user gets a separate account and can't see the first
user's data.
