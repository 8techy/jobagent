# jobagent

A self-hostable, multi-user web app that finds internship and new-grad postings, tailors your resume
for each one, drafts short answers from facts you provided, and fills out applications in a sandboxed
browser. It texts you whenever it needs input. **Nothing is ever submitted without your explicit
approval for that specific application.**

Status: **M0 (foundations)**. See [docs/PLAN.md](docs/PLAN.md) and [docs/PROGRESS.md](docs/PROGRESS.md).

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

Signing in for the first time creates your account and opens an empty dashboard.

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

## Security model (short version)

- Every tenant row has a `user_id` with **forced Postgres row-level security**. The API and workers
  connect as `app_user`, which can't bypass or disable RLS. Every transaction sets
  `app.current_user_id`, and if it isn't set, queries return nothing.
- The browser never talks to the API with a long-lived token. The Next.js server mints a 5-minute
  JWT for each signed-in request.
- See [docs/DECISIONS.md](docs/DECISIONS.md) for the details.

## Development

```bash
# Python API (3.12+)
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
make api-install
make api-lint
docker compose up -d db redis                      # Postgres + Redis for DB tests
make migrate && make api-test-db

# Web
npm install
make web-lint web-build
make openapi                                       # after changing API schemas

# End-to-end (stack must be running)
npx playwright install chromium
make e2e
```

On Windows, keep `127.0.0.1` (not `localhost`) in host-side DB/Redis URLs; see
docs/PROGRESS.md known issues.

Without a reachable Postgres, `make api-test` skips the DB tests. CI sets `REQUIRE_DB=1`, so there
they fail instead.

## Environment variables

All variables are documented in [.env.example](.env.example).
