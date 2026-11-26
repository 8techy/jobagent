# Decisions

One entry per non-obvious choice. Newest at the bottom.

---

### D1 — Worker shares the API Python package
- **Options:** separate `apps/worker` Python package that imports a shared lib; or the worker runs the
  API package with a Celery entry point.
- **Choice:** one Python package (`apps/api/app`), Celery app at `app.worker.celery_app`. `apps/worker/`
  holds docs only; compose runs the API image with a `celery` command.
- **Why:** models, RLS helpers, LLM client and services are needed by both. One package means one
  dependency set, one mypy config and no publishing step.

### D2 — npm workspaces instead of pnpm/turborepo
- **Choice:** npm workspaces (`apps/web`, `packages/shared`).
- **Why:** npm ships with Node, so self-hosters need nothing extra; two JS packages don't need a
  task runner.

### D3 — Sync SQLAlchemy + psycopg 3
- **Options:** async SQLAlchemy (asyncpg) or sync with psycopg 3.
- **Choice:** sync sessions; FastAPI runs sync dependencies in its threadpool.
- **Why:** Celery tasks are sync, so one session API serves both. The RLS
  `set_config(..., is_local => true)` per transaction is simpler to reason about. Revisit if API
  concurrency becomes a bottleneck.

### D4 — Database roles and RLS model
- `app_owner`: owns schemas/tables, runs Alembic. Not used at runtime.
- `app_user`: runtime role for API and workers. `NOBYPASSRLS`, owns nothing, so it can't disable or
  bypass policies.
- `app_auth`: used only by Auth.js in the web app. Has access to the `auth` schema and nothing else.
- `app_definer`: `NOLOGIN BYPASSRLS`. Owns `SECURITY DEFINER` functions that must cross tenants
  (today only `app_private.ensure_user(email, name)`, which provisions or looks up a user at sign-in).
  `app_owner` is a member so migrations can assign ownership, which is acceptable because
  `app_owner` is the trusted migration role.
- Every tenant table gets `ENABLE` + `FORCE ROW LEVEL SECURITY` and a `tenant_isolation` policy on
  `user_id = app_private.current_user_id()`, which reads the transaction-local
  `app.current_user_id` GUC. Migrations add this through `app.migrations_helpers.enable_tenant_rls`,
  and a test fails if any table with a `user_id` column lacks forced RLS.
- If the GUC is unset, `current_user_id()` is NULL and every policy matches zero rows: a fail-closed
  default.

### D5 — Auth: Auth.js owns login; the API trusts a short-lived JWT minted by the web server
- Auth.js v5 (Nodemailer magic link + Google) with `@auth/pg-adapter` on a dedicated `auth` schema,
  using the JWT session strategy. The adapter is still required for magic-link verification tokens.
- For API calls the Next.js server mints an HS256 JWT (`iss=jobagent-web`, `aud=jobagent-api`,
  5-minute expiry, `sub`, `email`, `name`) signed with `API_JWT_SECRET`, which only web and API share.
  The browser never holds this token. The API rejects tokens that live longer than 15 minutes.
- The API maps the token to an app user **by verified email** via `ensure_user`. Both magic link and
  Google prove control of the email. Auth.js's default "no dangerous email account linking" stays on.
- The app `users` table (uuid ids) is separate from `auth.users` (serial ids, Auth.js-owned), so
  Auth.js schema upgrades never touch tenant data.
- The Auth.js tables are created by our Alembic migration so there is a single migration source.

### D6 — Local SMTP sink (Mailpit) in compose
- Magic links in dev and CI go to Mailpit (`http://localhost:8025`). No third-party email
  service is needed to run the stack, and the sign-up E2E test reads the link from Mailpit's API.

### D7 — Default LLM model names
- `LLM_MODEL_STRONG=claude-sonnet-5-5`, `LLM_MODEL_FAST=claude-haiku-5-5` in `.env.example`.
  Both are overridable. Sonnet is the cost/quality default for tailoring; operators can switch to
  Opus.

### D8 — Board column is stored on `user_jobs.status`
- **Options:** derive the column from the latest application's state on read, or store it.
- **Choice:** store it. Manual drags write it directly, and the orchestrator writes it on every
  transition through `STATE_TO_COLUMN` (`app/apply/states.py`).
- **Why:** there's one source of truth, filtering stays cheap, and Applied/Interview/Closed exist
  without any application. Users can only drag into Inbox, Prepare, Applied, Interview and Closed.
  Needs you and Ready to submit are agent-driven. Dragging out of Prepare cancels the active
  application, and dragging into Prepare while one is active doesn't create a second one
  (a partial unique index enforces this).

### D9 — Global job tables are writable by the runtime role
- **Options:** a separate ingest DB role, or `SECURITY DEFINER` functions for every write, or
  grant `app_user` INSERT/UPDATE on `jobs`, `job_sources`, `source_state`, `job_descriptions`.
- **Choice:** grant to `app_user` (no DELETE).
- **Why:** these tables hold only public posting data, no user data, so RLS isn't needed there.
  A new role would mean re-bootstrapping existing databases. Revisit if API code ever writes
  global rows from user input beyond paste-a-URL.

### D10 — De-duplication and closing rules
- Dedupe key: `norm_company|norm_title|first_city` (spec section 5). Company names drop periods
  and trailing legal suffixes (Inc, LLC, Technologies, …).
- **Cross-source only:** a new listing joins an existing job only if that job has no row from the
  same source. Simplify contains same-key rows that are different requisitions (e.g. several
  Aptiv "Engineering Intern" roles in Kanata), so same-source rows stay separate.
- `job_sources.authoritative`: Simplify closes listings when they disappear or flip to
  `active=false`. Jobright README rows never close by disappearing. A job is open if any
  authoritative source says so, or, if it has none, if any source does.
- Best URL: a direct (non-Jobright) link wins. When an authoritative source joins a job first
  seen in Jobright, its company/title/locations replace the Jobright ones.
- First-seen inactive listings are skipped. A listing that reappears reopens its job.

### D11 — Resolved Jobright links are stored as a job source
- When a user prepares a Jobright-only job, the worker resolves the real ATS URL once. The result
  is inserted as a non-authoritative `job_sources` row (`source="resolved"`), so the next
  ingest's best-URL recompute keeps the direct link and later users skip the lookup. If
  resolution fails, the application goes to `awaiting_human` (`manual_url`), shown in Needs you.

### D12 — Tests run only against a `*_test` database
- The suite truncates tables. `tests/conftest.py` exits if `DATABASE_URL`/`DATABASE_OWNER_URL`
  don't point at a database whose name ends in `_test`. The compose init script creates
  `<db>_test` next to the app database, and `make api-test-db` uses it.
- Found the hard way: running the suite against the dev database wiped the ingested jobs.

### D13 — Pasted (custom) jobs are hidden from Find jobs
- A URL one user pastes creates an `is_custom` job that never appears in `/jobs` browse or
  facets, since that would reveal what someone else is applying to. Two users pasting the same
  URL share the job row but have separate cards. Pasting a URL already in the catalog reuses the
  catalog job.

### D14 — Feed lists configured as comma-separated env vars
- `SIMPLIFY_FEEDS` / `JOBRIGHT_REPOS` take `owner/repo@branch,...`, and empty means the built-in
  defaults. That's friendlier than JSON in `.env` and lets compose pass the variables through
  unconditionally.
