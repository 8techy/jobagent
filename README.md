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


## Environment variables

All variables are documented in [.env.example](.env.example).
