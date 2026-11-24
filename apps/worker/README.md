# worker

The Celery workers run the same Python package as the API (`apps/api/app`), so they share the
models, RLS helpers and services (see `docs/DECISIONS.md` D1). Compose builds `apps/api/Dockerfile`
and overrides the command:

```
celery -A app.worker.celery_app worker -l info     # worker
celery -A app.worker.celery_app beat -l info       # scheduler (hourly ingest from M1)
```

Task code lives in `apps/api/app/worker/`. Any task that touches tenant data must run its body
through `app.worker.tenancy.run_as_tenant(user_id, fn, ...)`, which opens an RLS-scoped transaction.
