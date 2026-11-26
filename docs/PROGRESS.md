# Progress

_Last updated: 2026-11-25_

## Done

### M0 – Foundations ✅ (verified 2026-11-25)
Monorepo, compose stack, DB roles + forced RLS, Auth.js magic link/Google, JWT-authenticated API,
Celery worker, CI. 24 API tests and the two-user sign-up E2E pass against the real stack.

### M1 – Ingestion and kanban ✅ (verified 2026-11-25)
- Migration `0002`: global `jobs`, `job_sources`, `source_state`, `job_descriptions`; tenant
  `user_jobs`, `applications`, `application_events` with forced RLS
- Ingest (`app/ingest/`): Simplify `listings.json` + Jobright README tables, ETag/If-Modified-Since,
  idempotent upsert, cross-source dedupe, closing rules, hourly Celery beat (`:07`), CLI
  `python -m app.ingest [--only X] [--fixtures DIR]`, `make ingest` / `make ingest-fixtures`
- ATS detection for every ATS in spec section 5, plus `custom` / `jobright_redirect`
- Lazy Jobright → ATS resolution when a card moves to Prepare (D11); failures go to Needs you
- Orchestrator skeleton (`app/apply/`): persisted state machine, transition rules, events,
  column sync; Prepare queues `apply.start`; dragging out cancels
- API: `GET /jobs` (search, ATS/location/term/category filters, pagination), `GET /jobs/facets`,
  `POST /jobs/custom` (paste-a-URL), `GET/POST /board`, `PATCH /board/{id}`
- Web: dnd-kit kanban with 7 columns (agent-only columns reject drops), "Move to…" menu for
  keyboard/mobile, board filters (search, ATS, term, location, min score), paste-a-URL form,
  Find jobs page with server-side filters, "Add to Inbox", pagination
- Safety: tests refuse any DB not named `*_test` (D12); compose creates `jobagent_test`

### Verified (2026-11-25, Windows + Docker Desktop)
- **Live ingest: 5,280 active roles** (Simplify 17,683 listings → 5,095 active; Jobright 2×100
  rows, 15–18 real cross-source merges). Cold run 1.2 s.
- **Second run with unchanged feeds: 0.20 s**, all three sources `not_modified` via ETag (< 3 s).
- **Dedupe test on real fixtures** (`tests/fixtures/`, trimmed copies of the live feeds) passes:
  every Jobright row whose key matches an active Simplify listing merges, keeping the direct link.
- API: ruff, mypy strict clean; **pytest 81/81** on `jobagent_test` with `REQUIRE_DB=1`
- Web: eslint, tsc clean; **Playwright 9 passed, 1 skipped** (desktop + Pixel 7): sign-up,
  paste-a-URL, mouse drag to Applied (persists across reload), agent-column drop rejected, Move to…
  menu, board filter, Find jobs filter + Add to Inbox. Mouse-drag test is skipped on mobile by
  design (mobile uses Move to…).

## In progress
- Nothing.

## Next
1. Push to GitHub so CI runs for the first time (no remote configured yet).
2. M2: profile and onboarding (resume PDF → master profile, preferences, standard answers,
   YAML import/export). Needs an LLM key for the resume parse; tests will use a fake provider.

## Known issues
- Databases created before this change have no `jobagent_test`. Create it once with:
  `docker compose exec db psql -U postgres -c "CREATE DATABASE jobagent_test"` and then run
  `infra/postgres/bootstrap.sql` against it (see README > Development).
- On Windows use `127.0.0.1` rather than `localhost` in host-side DB/Redis URLs (IPv6 stall).
- Jobright resolution reads the apply link from the job page with a generic pattern. It's
  unit-tested with mocked pages but hasn't been run against the live site (on purpose: it only
  runs when a user prepares a Jobright-only job).
- Match scores are empty until M3, so the board's "Min score" filter hides everything when set.
- Local dev venv is Python 3.14; images and CI use 3.12.
- CI workflow has never run.

## Demo notes
- **M0:** sign up by magic link and land on your own empty board; other users can't see your data.
- **M1:** browse 5,000+ live internship postings with filters, add any to your Inbox or paste a
  job URL, and drag cards across the board. Dragging to Prepare queues the application agent
  (which, for now, only resolves Jobright links to the real ATS).
