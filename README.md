Self-hostable, web app that finds internship postings, tailors your resume
for each one, drafts short answers from facts you provided, and fills out applications in a sandboxed
browser. It texts you whenever it needs input. 

## Quick start (Docker)

Requirements: Docker with Compose v2.

```bash
cp .env.example .env          # change every CHANGE ME value for anything beyond local use
docker compose up --build -d
```

- Web app: http://localhost:3000 (sign in with any email address)
- Magic-link inbox (Mailpit, local only): http://localhost:8025
- API docs: http://localhost:8000/docs
- Mock ATS (test-only): http://localhost:8100

Signing in for the first time creates your account and opens an empty board.

Jobs are ingested from the public Simplify and Jobright GitHub feeds every hour (at :07). To fill
the catalog right away:

```bash
make ingest            # live feeds (about 5,000 open roles)
make ingest-fixtures   # offline: saved sample feeds from apps/api/tests/fixtures
```

Google sign-in is optional. Set `AUTH_GOOGLE_ID` and `AUTH_GOOGLE_SECRET` in `.env` (redirect URI
`<AUTH_URL>/api/auth/callback/google`).

## Layout

| Path | What |
|---|---|
| `apps/api` | FastAPI service, SQLAlchemy models, Alembic migrations, Celery tasks (`app/worker`) |
| `apps/worker` | Notes only: workers run the API image with a `celery` command |
| `apps/web` | Next.js 15 (App Router, Tailwind, shadcn/ui-style components, Auth.js v5) |
| `apps/mock-ats` | Local mock ATS sites for browser-automation tests (skeleton in M0) |
| `packages/shared` | TypeScript types generated from the API's OpenAPI schema |
| `infra/postgres` | Database role bootstrap (`bootstrap.sql`) |


## Development

```bash
# Python API (3.12+)
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
make api-install
make api-lint
docker compose up -d db redis                      # Postgres + Redis for DB tests
make api-test-db                                   # uses the jobagent_test database

# Web
npm install
make web-lint web-build
make openapi                                       # after changing API schemas

# End-to-end (stack must be running)
npx playwright install chromium
make e2e
```

The DB tests truncate tables, so they refuse to run unless the database name ends in `_test`.
Compose creates `jobagent_test` on a fresh volume. For a volume created before M1, run once:

```bash
docker compose exec db psql -U postgres -c "CREATE DATABASE jobagent_test"
MSYS_NO_PATHCONV=1 docker compose exec db psql -U postgres -d jobagent_test   -v owner_pw=dev_owner_pw -v user_pw=dev_user_pw -v auth_pw=dev_auth_pw -f /bootstrap/bootstrap.sql
```


## Environment variables

All variables are documented in [.env.example](.env.example).
