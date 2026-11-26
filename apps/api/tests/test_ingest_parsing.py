"""Pure parsing/normalization tests (no DB). Fixtures are trimmed copies of the real feeds."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from app.ingest.ats import detect_ats
from app.ingest.normalize import dedupe_key, first_city, norm_company
from app.ingest.resolve import resolve_jobright
from app.ingest.sources import (
    infer_date,
    jobright_source,
    parse_jobright,
    parse_simplify,
    simplify_source,
)

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 11, 25, 12, tzinfo=UTC)


@pytest.mark.parametrize(
    ("url", "ats"),
    [
        ("https://acme.wd5.myworkdayjobs.com/en-US/careers/job/123", "workday"),
        ("https://wd3.myworkdaysite.com/recruiting/acme/x", "workday"),
        ("https://boards.greenhouse.io/acme/jobs/1", "greenhouse"),
        ("https://job-boards.eu.greenhouse.io/acme/jobs/1", "greenhouse"),
        ("https://jobs.lever.co/acme/abc", "lever"),
        ("https://jobs.ashbyhq.com/acme/abc", "ashby"),
        ("https://fa-exhh-saasfaprod1.fa.ocs.oraclecloud.com/hcmUI/x", "oracle"),
        ("https://careers-acme.icims.com/jobs/1", "icims"),
        ("https://jobs.smartrecruiters.com/Acme/1", "smartrecruiters"),
        ("https://apply.workable.com/acme/j/1", "workable"),
        ("https://acme.eightfold.ai/careers?pid=1", "eightfold"),
        ("https://career4.successfactors.com/career?company=acme", "successfactors"),
        ("https://jobs.jobvite.com/acme/job/1", "jobvite"),
        ("https://acme.taleo.net/careersection/2/jobdetail.ftl", "taleo"),
        ("https://recruiting.ultipro.com/ACM1000/JobBoard/x", "ultipro"),
        ("https://acme.bamboohr.com/careers/1", "bamboohr"),
        ("https://ats.rippling.com/acme/jobs/1", "rippling"),
        ("https://jobright.ai/jobs/info/abc123", "jobright_redirect"),
        ("https://www.tesla.com/careers/search/job/280820", "custom"),
        ("https://notgreenhouse.io.evil.com/x", "custom"),
        ("https://evilgreenhouse.io/x", "custom"),
        ("not a url", "custom"),
    ],
)
def test_detect_ats(url: str, ats: str) -> None:
    assert detect_ats(url) == ats


@pytest.mark.parametrize(
    ("raw", "norm"),
    [
        ("Acme, Inc.", "acme"),
        ("Acme Technologies LLC", "acme"),
        ("L3Harris Technologies", "l3harris"),
        ("Kimley-Horn", "kimley horn"),
        ("AT&T", "at and t"),
        ("Co", "co"),  # never strip to empty
        ("Nestlé S.A.", "nestle"),
    ],
)
def test_norm_company(raw: str, norm: str) -> None:
    assert norm_company(raw) == norm


def test_dedupe_key_matches_across_feed_formats() -> None:
    simplify = dedupe_key("IXL Learning", "Software Engineer, Intern", ["San Mateo, CA"])
    jobright = dedupe_key(
        "IXL Learning", "Software Engineer, Intern", ["San Mateo, CA, United States"]
    )
    assert simplify == jobright == "ixl learning|software engineer intern|san mateo"
    assert first_city(["Remote in USA"]) == "remote"
    assert first_city([]) == ""


def test_parse_simplify_fixture() -> None:
    raw = json.loads((FIXTURES / "simplify_listings.json").read_bytes())
    listings = parse_simplify((FIXTURES / "simplify_listings.json").read_bytes(), NOW)
    assert len(listings) == sum(1 for x in raw if x["is_visible"])
    first = listings[0]
    assert first.source_job_id == raw[0]["id"]
    assert first.company == raw[0]["company_name"]
    assert first.date_posted is not None and first.date_posted.tzinfo is not None
    assert any(not x.active for x in listings)


def test_parse_simplify_skips_invisible_and_incomplete() -> None:
    body = json.dumps(
        [
            {"id": "a", "company_name": "A", "title": "T", "url": "https://a.com", "active": True,
             "is_visible": False},
            {"id": "b", "company_name": "", "title": "T", "url": "https://b.com", "active": True},
            {"id": "c", "company_name": "C", "title": "T", "url": "https://c.com", "active": True,
             "locations": ["NYC"], "terms": ["Summer 2027"], "date_posted": 1764000000},
        ]
    ).encode()  # fmt: skip
    listings = parse_simplify(body, NOW)
    assert [x.source_job_id for x in listings] == ["c"]
    assert listings[0].terms == ("Summer 2027",)


def test_parse_jobright_fixture() -> None:
    listings = parse_jobright((FIXTURES / "jobright_swe_readme.md").read_bytes(), NOW)
    assert len(listings) == 100
    first = listings[0]
    assert first.company == "BAE Systems"
    assert first.title == "Technical Intern 3"
    assert first.url == "https://jobright.ai/jobs/info/6b07659608b131a5c657a33c"
    assert first.locations == ("San Diego, CA, United States",)
    assert first.work_model == "On Site"
    assert first.date_posted == datetime(2026, 11, 25, tzinfo=UTC)
    assert all(x.company for x in listings)
    assert all(detect_ats(x.url) == "jobright_redirect" for x in listings)


def test_jobright_continuation_rows_inherit_company() -> None:
    md = (
        "| Company | Job Title | Location | Work Model | Date Posted |\n"
        "| ----- | --------- | --------- | ---- | ------- |\n"
        "| **[Acme](https://acme.com)** | **[SWE Intern](https://jobright.ai/jobs/info/aa1?x=1)**"
        " | Austin, TX | Remote | Nov 22 |\n"
        "| ↳ | **[ML Intern \\| Search](https://jobright.ai/jobs/info/BB2)** | Austin, TX | Hybrid"
        " | Dec 30 |\n"
    )
    a, b = parse_jobright(md.encode(), NOW)
    assert (a.company, a.title, a.source_job_id) == ("Acme", "SWE Intern", "aa1")
    assert (b.company, b.title, b.source_job_id) == ("Acme", "ML Intern | Search", "bb2")
    assert b.date_posted == datetime(2025, 12, 30, tzinfo=UTC)  # future date -> last year


def test_infer_date() -> None:
    assert infer_date("Nov 26", NOW) == datetime(2026, 11, 26, tzinfo=UTC)  # within a day
    assert infer_date("Jan 3", NOW) == datetime(2026, 1, 3, tzinfo=UTC)
    assert infer_date("garbage", NOW) is None


def test_source_specs() -> None:
    s = simplify_source("SimplifyJobs/New-Grad-Positions@dev")
    assert s.key == "simplify:SimplifyJobs/New-Grad-Positions" and s.authoritative
    assert s.url.endswith("/SimplifyJobs/New-Grad-Positions/dev/.github/scripts/listings.json")
    j = jobright_source("jobright-ai/2026-Software-Engineer-Internship@master")
    assert not j.authoritative and j.url.endswith("/master/README.md")
    with pytest.raises(ValueError):
        simplify_source("../../etc@x")


def _client(handler: httpx.MockTransport) -> httpx.Client:
    return httpx.Client(transport=handler, follow_redirects=True)


def test_resolve_jobright_via_redirect() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "jobright.ai":
            return httpx.Response(302, headers={"location": "https://jobs.lever.co/acme/1"})
        return httpx.Response(200, text="ok")

    assert (
        resolve_jobright("https://jobright.ai/jobs/info/x", _client(httpx.MockTransport(handler)))
        == "https://jobs.lever.co/acme/1"
    )


def test_resolve_jobright_via_page_apply_link() -> None:
    page = '<script>{"applyLink":"https:\\/\\/boards.greenhouse.io\\/acme\\/jobs\\/9"}</script>'
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text=page))
    assert (
        resolve_jobright("https://jobright.ai/jobs/info/x", _client(transport))
        == "https://boards.greenhouse.io/acme/jobs/9"
    )


def test_resolve_jobright_gives_up() -> None:
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text="<html>no link</html>"))
    assert resolve_jobright("https://jobright.ai/jobs/info/x", _client(transport)) is None
    failing = httpx.MockTransport(lambda req: httpx.Response(503))
    assert resolve_jobright("https://jobright.ai/jobs/info/x", _client(failing)) is None
