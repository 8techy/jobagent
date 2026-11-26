"""Run ingestion once: `python -m app.ingest` (inside compose: `make ingest`)."""

from __future__ import annotations

import argparse
import time

from sqlalchemy import func, select

from app.config import get_settings
from app.db import anonymous_session
from app.ingest.http import make_client
from app.ingest.pipeline import run_all
from app.ingest.sources import configured_sources
from app.models import Job


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest job feeds once.")
    parser.add_argument("--only", help="substring filter on source key, e.g. 'simplify'")
    args = parser.parse_args()

    s = get_settings()
    sources = configured_sources(s.simplify_feeds, s.jobright_repos)
    if args.only:
        sources = [src for src in sources if args.only in src.key]

    started = time.perf_counter()
    with make_client() as client:
        results = run_all(sources, client)
    elapsed = time.perf_counter() - started

    for r in results:
        print(
            f"{r.source:<60} {r.status:<13} fetched={r.fetched:<6} new={r.created_jobs:<5} "
            f"merged={r.merged:<4} updated={r.updated:<6} closed={r.closed_sources:<4} "
            f"{r.duration_ms} ms {' '.join(r.errors)}"
        )
    with anonymous_session() as session:
        active = session.scalar(select(func.count()).select_from(Job).where(Job.is_active))
    print(f"total {elapsed:.2f}s; active jobs in db: {active}")
    return 0 if all(r.status != "error" for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
