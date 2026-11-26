# Progress

_Last updated: 2026-11-25_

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

### Verified (2026-11-25, Windows + Docker Desktop)
- `docker compose up --build -d`: all services up; api healthy, migrate exited 0, worker `ready`
- API: ruff, ruff format, mypy (strict) clean; **pytest 24/24 passed against compose Postgres**
  with `REQUIRE_DB=1` (RLS isolation, role escalation, migration down/up, model drift, auth)
- Web: eslint, tsc, `next build` clean
- **Playwright E2E 4/4 passed** (desktop + Pixel 7): two users sign up via magic link read from
  Mailpit and each sees only their own empty 7-column dashboard; signed-out visitors go to /login

**M0 acceptance criteria met.**

## In progress
- Nothing.

## Next
1. First push to GitHub to confirm CI is green (not run yet; no remote configured).
2. Start M1: ingestion (Simplify + Jobright), ATS detection, dedupe, kanban with drag-and-drop.

## Known issues
- On Windows, use `127.0.0.1` rather than `localhost` in host-side DB/Redis URLs: compose binds
  ports to 127.0.0.1 and `localhost` tries IPv6 first, stalling every connection (~5-20 s).
- Local dev venv is Python 3.14; images and CI use 3.12 (code avoids 3.13+ features).
- CI workflow is written but has never run.

## Fixed this session
- Worker/beat crashed: kombu's redis transport imports `packaging` without declaring it; added
  `celery[redis]` + `packaging` to API deps.
- api/worker/beat/migrate now share one `jobagent-api:local` image so one build updates all four.

## Demo note (M0)
A user can open the app, enter an email, click the magic link (from Mailpit locally), and land on
their own empty kanban dashboard. A second user gets a separate account and can't see the first
user's data.
