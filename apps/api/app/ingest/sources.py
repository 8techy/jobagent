"""Feed parsers: Simplify listings.json and Jobright README tables."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from app.ingest.types import FeedSource, Listing

RAW_GITHUB = "https://raw.githubusercontent.com"


def _split_repo(spec: str) -> tuple[str, str]:
    repo, _, branch = spec.partition("@")
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or not re.fullmatch(r"[\w./-]*", branch):
        raise ValueError(f"invalid repo spec: {spec!r} (expected owner/repo@branch)")
    return repo, branch or "main"


# --- Simplify -------------------------------------------------------------------------------


def parse_simplify(body: bytes, now: datetime) -> list[Listing]:
    data: list[dict[str, Any]] = json.loads(body)
    out: list[Listing] = []
    for item in data:
        if not item.get("is_visible", True):
            continue
        company = str(item.get("company_name") or "").strip()
        title = str(item.get("title") or "").strip()
        url = str(item.get("url") or "").strip()
        if not (item.get("id") and company and title and url.startswith("http")):
            continue
        posted = item.get("date_posted")
        out.append(
            Listing(
                source_job_id=str(item["id"]),
                company=company,
                title=title,
                url=url,
                locations=tuple(str(x).strip() for x in item.get("locations") or ()),
                terms=tuple(str(x).strip() for x in item.get("terms") or ()),
                category=item.get("category") or None,
                sponsorship=item.get("sponsorship") or None,
                active=bool(item.get("active")),
                date_posted=datetime.fromtimestamp(int(posted), UTC) if posted else None,
            )
        )
    return out


def simplify_source(spec: str) -> FeedSource:
    repo, branch = _split_repo(spec)
    return FeedSource(
        key=f"simplify:{repo}",
        url=f"{RAW_GITHUB}/{repo}/{branch}/.github/scripts/listings.json",
        authoritative=True,
        parse=parse_simplify,
    )


# --- Jobright -------------------------------------------------------------------------------

_CELL_SPLIT = re.compile(r"(?<!\\)\|")
_LINK = re.compile(r"\[(?P<text>.+?)\]\((?P<url>[^)\s]+)\)")
_JOBRIGHT_ID = re.compile(r"jobright\.ai/jobs/info/(?P<id>[0-9a-fA-F]+)")
_CONTINUATION = {"↳", "&#8627;"}


def _clean(cell: str) -> str:
    return cell.replace("**", "").replace("\\|", "|").strip()


def infer_date(text: str, now: datetime) -> datetime | None:
    """'Nov 22' -> a date in the last year (a date in the future means last year)."""
    try:
        parsed = datetime.strptime(f"{text.strip()} {now.year}", "%b %d %Y").replace(tzinfo=UTC)
    except ValueError:
        return None
    if parsed > now + timedelta(days=1):
        parsed = parsed.replace(year=now.year - 1)
    return parsed


def parse_jobright(body: bytes, now: datetime) -> list[Listing]:
    out: list[Listing] = []
    company: str | None = None
    for line in body.decode("utf-8").splitlines():
        if not line.startswith("|") or "jobright.ai/jobs/info/" not in line:
            continue
        cells = [c.strip() for c in _CELL_SPLIT.split(line.strip().strip("|"))]
        if len(cells) < 5:
            continue
        company_cell, title_cell, location, work_model, date_text = cells[:5]
        if _clean(company_cell) not in _CONTINUATION:
            m = _LINK.search(company_cell)
            company = _clean(m.group("text") if m else company_cell) or None
        title_link = _LINK.search(title_cell)
        id_match = _JOBRIGHT_ID.search(title_cell)
        if company is None or title_link is None or id_match is None:
            continue
        job_id = id_match.group("id").lower()
        out.append(
            Listing(
                source_job_id=job_id,
                company=company,
                title=_clean(title_link.group("text")),
                url=f"https://jobright.ai/jobs/info/{job_id}",
                locations=(_clean(location),) if _clean(location) else (),
                work_model=_clean(work_model) or None,
                date_posted=infer_date(date_text, now),
            )
        )
    return out


def jobright_source(spec: str) -> FeedSource:
    repo, branch = _split_repo(spec)
    return FeedSource(
        key=f"jobright:{repo}",
        url=f"{RAW_GITHUB}/{repo}/{branch}/README.md",
        authoritative=False,
        parse=parse_jobright,
    )


def configured_sources(simplify: list[str], jobright: list[str]) -> list[FeedSource]:
    return [simplify_source(s) for s in simplify] + [jobright_source(s) for s in jobright]
