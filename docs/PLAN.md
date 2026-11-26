# Build plan

Milestone-by-milestone task list for the internship/new-grad application agent MVP. Each milestone
must be green in CI (acceptance criteria from the spec, section 9) before the next one starts.
Paths are relative to the repo root.

Legend: `[ ]` todo · `[x]` done · `[~]` partly done / blocked (see PROGRESS.md)

---

## Repo layout (target)

```
apps/
  api/          FastAPI service (Python 3.12)       app/, alembic/, tests/
  worker/       Celery workers (shares the api package: `app.*`)
  browser/      Browser-session image (Chromium + Xvfb + x11vnc + noVNC)   [M6]
  mock-ats/     Local mock Greenhouse/Ashby/Lever/Workday sites             [skeleton M0, full M6/M7]
  web/          Next.js 15 App Router (TS, Tailwind, shadcn/ui, dnd-kit, Auth.js)
packages/
  shared/       OpenAPI-generated TS types + typed fetch client
infra/
  postgres/     init SQL (roles, extensions)
docs/           PLAN, PROGRESS, DECISIONS, LATER, SELF_HOSTING, SMS_SETUP
evals/          match.jsonl, verifier.jsonl                                 [M3/M4]
.github/workflows/ci.yml
docker-compose.yml · .env.example · Makefile
```

The worker is not a separate Python package: it runs the same `apps/api` code with a Celery entry
point (`app.worker.celery_app`), so models, RLS helpers and services are shared. `apps/worker/`
holds only its Dockerfile and README. (Logged in DECISIONS.md.)

---

## M0 – Foundations ✅

- [x] Monorepo root: `package.json` (npm workspaces), `Makefile`, `.editorconfig`, `.gitignore`,
      `.env.example`, `README.md`
- [x] `docker-compose.yml`: `db` (pgvector/pgvector:pg16), `redis`, `mailpit` (local SMTP sink for
      magic links), `api`, `worker`, `beat`, `web`, `mock-ats`; healthchecks; `migrate` one-shot
- [x] `infra/postgres/init/01-roles.sql`: `app_owner` (owns tables, runs migrations) and `app_user`
      (runtime role, no BYPASSRLS, not table owner); `vector` + `pgcrypto` extensions
- [x] API skeleton
  - `apps/api/pyproject.toml` (ruff, mypy strict on `app/`, pytest config)
  - `apps/api/app/config.py` — pydantic-settings, every var documented in `.env.example`
  - `apps/api/app/db.py` — engines (owner/app), `tenant_session(user_id)` that does
    `SET LOCAL app.current_user_id`
  - `apps/api/app/models/` — `Base`, `TenantMixin`, `User`, `UserSettings`
  - `apps/api/app/auth.py` — verify web-minted HS256 JWT (iss/aud/exp), resolve/provision user via
    `app_private.ensure_user()` (SECURITY DEFINER), FastAPI dependencies `current_user`, `db`
  - `apps/api/app/routers/health.py` (`/health`, `/ready`), `routers/me.py` (`GET/PATCH /me`)
  - `apps/api/app/logging.py` — structured JSON logs with `user_id`, `trace_id`; optional Sentry
  - `apps/api/app/main.py` — app factory, every non-health route requires auth
- [x] Alembic: `apps/api/alembic/` + `0001_foundations` (auth schema for Auth.js, `users`,
      `user_settings`, RLS helper functions, policies, grants). Reversible (`downgrade` tested in CI)
- [x] RLS helper `app/rls.py`: `enable_rls(table)` used by every future migration so new tenant tables
      can't forget a policy; test that every table with a `user_id` column has RLS forced
- [x] Worker: `apps/api/app/worker/celery_app.py`, `tenant_task` decorator that sets
      `app.current_user_id` per task, `ping` task, beat schedule placeholder
- [x] Mock ATS skeleton: `apps/mock-ats/` (FastAPI + Jinja), `/health`, index listing boards
- [x] Web
  - `apps/web` Next.js 15 + Tailwind + shadcn/ui primitives (`components/ui/*`)
  - Auth.js v5: Nodemailer (magic link) + Google (enabled only if env set), `@auth/pg-adapter`
    on the `auth` schema, JWT session strategy
  - `lib/api.ts` — server-side fetch that mints a 5-min API JWT and calls FastAPI
  - Pages: `/login`, `/login/check-email`, `/` (dashboard: empty kanban shell + `/me`),
    `/legal/terms`, `/legal/privacy`, `/sms-consent` (template stubs w/ counsel banner)
  - `middleware.ts` protecting everything except login/legal/static
- [x] `packages/shared`: `openapi.json` dump script (`apps/api/scripts/dump_openapi.py`), generated
      `src/schema.d.ts` via `openapi-typescript`, CI check that it's up to date
- [x] Tests
  - `apps/api/tests/test_rls.py` — two users; A cannot select/update/delete/insert B's rows via a
    tenant session; no session var → zero rows; app role can't disable RLS
  - `apps/api/tests/test_auth.py` — missing/forged/expired/wrong-aud tokens → 401; first call
    provisions user; two sign-ups give two distinct users; `/me` returns only own data
  - `apps/api/tests/test_migrations.py` — upgrade → downgrade → upgrade; every `user_id` table has
    forced RLS
  - `apps/web/e2e/signup.spec.ts` — Playwright against the compose stack: two users sign up via
    magic link (read from Mailpit API) and each sees an empty dashboard with their own email
- [x] CI `.github/workflows/ci.yml`: api (ruff, mypy, alembic up/down, pytest with pg+redis
      services), web (eslint, tsc, build), shared types drift check, gitleaks secret scan,
      e2e (compose up + Playwright)

## M1 – Ingestion and kanban ✅

- [x] Migration `0002_jobs`: global `jobs`, `job_descriptions`, `source_state`; tenant `user_jobs`,
      `applications`, `application_events` (state enum per spec §4)
- [x] `app/ingest/ats.py` — hostname → ATS detection table (+ tests for every ATS in spec §5)
- [x] `app/ingest/normalize.py` — dedupe key (company suffix stripping, punctuation, first city)
- [x] `app/ingest/sources/simplify.py` — ETag/If-None-Match via `source_state`, `is_visible`
      filter, skip first-seen inactive, mark disappeared/inactive closed; repo/branch configurable
- [x] `app/ingest/sources/jobright.py` — README table parser (`↳` rows, year inference),
      `ats="jobright_redirect"`, never close on disappearance; repo list configurable
- [x] `app/ingest/resolve.py` — lazy Jobright → ATS URL resolution (follow redirects / apply link)
- [x] `app/ingest/pipeline.py` — upsert + cross-source dedupe (prefer direct ATS link); hourly beat
- [x] Custom URL add: `POST /jobs/custom`
- [x] API: `GET /jobs` (search, filters: ats, location, term, score), `GET/PATCH /user-jobs/{id}`
      (status changes; moving to Prepare enqueues orchestrator stub)
- [x] Web: kanban (`app/(app)/board`) with dnd-kit, 7 columns, filters/search bar, paste-a-URL dialog
- [x] Tests: fixtures `tests/fixtures/simplify_listings.json`, `jobright_readme.md`; dedupe test on
      real fixtures; ETag second-run < 3 s; live-ingest script `make ingest-live` reports > 1,000

## M2 – Profile and onboarding

- [ ] Migration `0003_profiles`: `profiles` (JSON, version), `standard_answers`, `consents`
- [ ] `app/profile/schema.py` — Pydantic master profile with stable ids; YAML import/export
- [ ] `app/llm/` — provider interface (`complete`, `json`), Anthropic impl, cost ledger, fake for tests
- [ ] `app/profile/parse.py` — PDF text extraction (pypdf) + LLM structuring; verbatim-bullet check
- [ ] API: `/profile` CRUD, `/profile/import`, `/profile/export`, `/settings/preferences`,
      `/settings/standard-answers`
- [ ] Web: onboarding wizard (`app/onboarding/[step]`), profile editor form
- [ ] Tests: snapshot test on `tests/fixtures/sample_resume.pdf` (all bullets verbatim); onboarding
      Playwright E2E

## M3 – Matching

- [ ] `app/jd/fetch.py` — Greenhouse/Lever/Ashby/Workday structured APIs + readability HTML fallback,
      cached in `job_descriptions`
- [ ] `app/match/embed.py` — fastembed bge-small (384-d), pgvector columns
- [ ] `app/match/score.py` — hard filters → cosine → LLM rubric → 0.6/0.4 blend + 2-line explanation
- [ ] Inbox threshold job; cache per (profile_version, job_id)
- [ ] `evals/match.jsonl` (30 labeled jobs) + `make eval-match` reporting precision@10 ≥ 0.7

## M4 – Tailoring, answers, Answer Library

- [ ] `app/tailor/select.py`, `rephrase.py`, `verifier.py` (deterministic + LLM drift),
      `render.py` (tectonic, one-page loop), `resume_versions` table + diff
- [ ] `app/answers/` — retrieval (≥0.80 / ≥0.92 reuse), drafting with char limits, tags, versions
- [ ] Web: side-by-side diff, Answer Library page, Q&A section on kanban card
- [ ] `evals/verifier.jsonl` (40 rewrites) ≥ 95% catch, ≤ 10% FP; PDF page-count test; reuse test

## M5 – SMS loop

- [ ] `app/notify/` — provider interface, Twilio impl (Messaging + Verify), fake provider, web push,
      email fallback; hosted vs BYO modes
- [ ] `app/notify/commands.py` — deterministic parser + ambiguity rules; LLM free-form w/ confirm
- [ ] Consent capture, double opt-in, STOP/START/HELP, quiet hours, 30/day rate limit, batching
- [ ] `/webhooks/sms` with signature validation; `docs/SMS_SETUP.md`
- [ ] Tests: parser matrix, question→EDIT→YES E2E with fake provider, forged-signature rejection,
      cross-tenant YES rejection

## M6 – Browser workers + Greenhouse/Ashby/Lever

- [ ] `apps/browser` image; Docker SDK session manager, 15-min idle reaper, noVNC signed URLs
- [ ] `app/apply/adapters/` — protocol, Greenhouse, Ashby, Lever, generic fallback (40-step cap)
- [ ] `app/apply/mapping.py` — deterministic rules then fast-LLM mapping
- [ ] `app/apply/orchestrator.py` — DB-persisted state machine, events, approval gate, screenshots
- [ ] `apps/mock-ats` full Greenhouse/Ashby/Lever mocks with injection string, CAPTCHA page
- [ ] Tests: three mock flows E2E with simulated SMS approval; injection no-op; kill/resume

## M7 – Workday

- [ ] `app/secrets/` envelope encryption (`LocalKMS`), Workday adapter + versioned selector map,
      account creation, email verification (Gmail OAuth + forwarding address), My Experience re-entry
- [ ] Mock Workday multi-page flow; CAPTCHA → needs_human → DONE test; manual real-posting run

## M8 – Metrics and polish

- [ ] Admin/usage dashboard, metrics listed in spec §9 M8
- [ ] `docs/SELF_HOSTING.md`, demo seed mode, README walkthrough tested on fresh Ubuntu VM
