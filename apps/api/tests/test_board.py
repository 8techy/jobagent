"""Jobs browse, paste-a-URL, kanban moves, orchestrator queueing, and tenant isolation."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.apply import tasks as apply_tasks
from app.db import anonymous_session, tenant_session
from app.ingest.pipeline import apply_listings
from app.ingest.types import Listing
from app.models import ApplicationEvent, Job, JobSource
from app.worker.tenancy import run_as_tenant
from tests.conftest import auth_headers

pytestmark = pytest.mark.db

NOW = datetime(2026, 11, 25, tzinfo=UTC)
A, B = auth_headers("a@example.com"), auth_headers("b@example.com")
LONE = Listing("j1", "Lone Co", "Intern", "https://jobright.ai/jobs/info/j1", ("Austin, TX",))


@pytest.fixture
def enqueued(monkeypatch: pytest.MonkeyPatch) -> list[tuple[UUID, UUID]]:
    calls: list[tuple[UUID, UUID]] = []
    monkeypatch.setattr(apply_tasks, "enqueue_start", lambda u, a: calls.append((u, a)))
    return calls


@pytest.fixture
def catalog(clean_db: None) -> Iterator[None]:
    listings = [
        Listing("s1", "Notion", "ML Intern", "https://jobs.ashbyhq.com/notion/1",
                ("San Francisco, CA",), ("Summer 2027",), "AI/ML/Data", date_posted=NOW),
        Listing("s2", "Ramp", "Software Engineer Intern", "https://jobs.lever.co/ramp/2",
                ("New York, NY",), ("Summer 2027",), "Software", date_posted=NOW),
        Listing("s3", "Acme", "Data Intern", "https://acme.wd5.myworkdayjobs.com/x/3",
                ("Remote in USA",), ("Fall 2026",), "AI/ML/Data", date_posted=NOW),
    ]  # fmt: skip
    with anonymous_session() as s:
        apply_listings(s, "simplify:test", True, listings, NOW)
        apply_listings(
            s, "jobright:test", False,
            [LONE],
            NOW,
        )  # fmt: skip
    yield


def _job_id(client: TestClient, company: str) -> str:
    items = client.get("/jobs", params={"q": company}, headers=A).json()["items"]
    return str(items[0]["id"])


def test_list_and_filter_jobs(client: TestClient, catalog: None) -> None:
    body = client.get("/jobs", headers=A).json()
    assert body["total"] == 4
    assert client.get("/jobs", params={"ats": "lever"}, headers=A).json()["total"] == 1
    assert client.get("/jobs", params={"term": "Summer 2027"}, headers=A).json()["total"] == 2
    assert client.get("/jobs", params={"location": "remote"}, headers=A).json()["total"] == 1
    assert client.get("/jobs", params={"q": "notion"}, headers=A).json()["total"] == 1
    assert client.get("/jobs", params={"q": "%"}, headers=A).json()["total"] == 0  # escaped
    facets = client.get("/jobs/facets", headers=A).json()
    assert {f["value"] for f in facets["ats"]} == {"ashby", "lever", "workday", "jobright_redirect"}
    assert {"value": "Summer 2027", "count": 2} in facets["terms"]


def test_add_move_and_prepare(
    client: TestClient, catalog: None, enqueued: list[tuple[UUID, UUID]]
) -> None:
    job_id = _job_id(client, "Notion")
    card = client.post("/board", json={"job_id": job_id}, headers=A)
    assert card.status_code == 201 and card.json()["status"] == "inbox"
    again = client.post("/board", json={"job_id": job_id}, headers=A).json()
    assert again["id"] == card.json()["id"]  # idempotent

    assert client.get("/jobs", params={"q": "Notion"}, headers=A).json()["items"][0]["on_board"]
    assert not client.get("/jobs", params={"q": "Notion"}, headers=B).json()["items"][0]["on_board"]

    card_id = card.json()["id"]
    moved = client.patch(f"/board/{card_id}", json={"status": "prepare"}, headers=A).json()
    assert moved["status"] == "prepare"
    assert moved["application"]["state"] == "queued"
    assert len(enqueued) == 1 and str(enqueued[0][1]) == moved["application"]["id"]

    # Dragging to Prepare again doesn't create a second application.
    client.patch(f"/board/{card_id}", json={"status": "prepare"}, headers=A)
    assert len(enqueued) == 1

    # Moving back to Inbox cancels the active application.
    back = client.patch(f"/board/{card_id}", json={"status": "inbox"}, headers=A).json()
    assert back["status"] == "inbox" and back["application"]["state"] == "cancelled"
    me = client.get("/me", headers=A).json()
    with tenant_session(UUID(me["id"])) as s:
        events = [(e.from_state, e.to_state) for e in s.scalars(select(ApplicationEvent))]
    assert events == [(None, "queued"), ("queued", "cancelled")]

    board = client.get("/board", headers=A).json()["cards"]
    assert [c["id"] for c in board] == [card_id]


def test_agent_columns_are_not_manual_targets(client: TestClient, catalog: None) -> None:
    card = client.post("/board", json={"job_id": _job_id(client, "Ramp")}, headers=A).json()
    for status in ("needs_you", "ready_to_submit", "bogus"):
        r = client.patch(f"/board/{card['id']}", json={"status": status}, headers=A)
        assert r.status_code == 422


def test_board_isolation(
    client: TestClient, catalog: None, enqueued: list[tuple[UUID, UUID]]
) -> None:
    card = client.post("/board", json={"job_id": _job_id(client, "Ramp")}, headers=A).json()
    assert client.get("/board", headers=B).json()["cards"] == []
    r = client.patch(f"/board/{card['id']}", json={"status": "prepare"}, headers=B)
    assert r.status_code == 404
    assert enqueued == []
    assert client.get("/board", headers=A).json()["cards"][0]["status"] == "inbox"


def test_custom_url(client: TestClient, catalog: None) -> None:
    r = client.post(
        "/jobs/custom",
        json={"url": "https://Boards.Greenhouse.io/figma/jobs/123#apply", "title": "SWE Intern"},
        headers=A,
    )
    assert r.status_code == 201, r.text
    card = r.json()
    assert card["status"] == "inbox"
    assert card["job"]["ats"] == "greenhouse"
    assert card["job"]["url"] == "https://boards.greenhouse.io/figma/jobs/123"
    assert card["job"]["company"] == "Figma"  # derived from the ATS path
    assert card["job"]["title"] == "SWE Intern"

    # Pasted jobs never appear in anyone's browse list (would leak what A is applying to).
    assert client.get("/jobs", params={"q": "SWE Intern"}, headers=B).json()["total"] == 0
    # B pasting the same URL gets their own card on the same job.
    rb = client.post("/jobs/custom", json={"url": "https://boards.greenhouse.io/figma/jobs/123"},
                     headers=B).json()  # fmt: skip
    assert rb["job"]["id"] == card["job"]["id"] and rb["id"] != card["id"]

    # Pasting a URL that's already in the catalog reuses that job.
    lever = client.post("/jobs/custom", json={"url": "https://jobs.lever.co/ramp/2"}, headers=A)
    assert lever.json()["job"]["company"] == "Ramp"

    for bad in ("javascript:alert(1)", "ftp://x.example.com/a", "https://localhost/x"):
        assert client.post("/jobs/custom", json={"url": bad}, headers=A).status_code == 422


def test_prepare_resolves_jobright_link(
    client: TestClient, catalog: None, enqueued: list[tuple[UUID, UUID]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "jobright.ai":
            return httpx.Response(302, headers={"location": "https://jobs.lever.co/lone/9"})
        return httpx.Response(200)

    monkeypatch.setattr(
        apply_tasks, "make_client",
        lambda: httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True),
    )  # fmt: skip
    card = client.post("/board", json={"job_id": _job_id(client, "Lone Co")}, headers=A).json()
    client.patch(f"/board/{card['id']}", json={"status": "prepare"}, headers=A)
    user_id, app_id = enqueued[0]

    state = apply_tasks.start_application.run(str(user_id), str(app_id))
    assert state == "queued"
    with anonymous_session() as s:
        job = s.get(Job, UUID(card["job"]["id"]))
        assert job is not None and job.ats == "lever" and job.url == "https://jobs.lever.co/lone/9"
        assert s.scalars(select(JobSource).where(JobSource.source == "resolved")).one()

    # A re-ingest of the Jobright feed must not revert the resolved link.
    with anonymous_session() as s:
        apply_listings(
            s, "jobright:test", False,
            [LONE],
            NOW,
        )  # fmt: skip
        job = s.get(Job, UUID(card["job"]["id"]))
        assert job is not None and job.ats == "lever"


def test_unresolvable_jobright_link_needs_you(
    client: TestClient, catalog: None, enqueued: list[tuple[UUID, UUID]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    monkeypatch.setattr(
        apply_tasks, "make_client",
        lambda: httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404))),
    )  # fmt: skip
    card = client.post("/board", json={"job_id": _job_id(client, "Lone Co")}, headers=A).json()
    client.patch(f"/board/{card['id']}", json={"status": "prepare"}, headers=A)
    user_id, app_id = enqueued[0]
    assert apply_tasks.start_application.run(str(user_id), str(app_id)) == "awaiting_human"
    after: dict[str, Any] = client.get("/board", headers=A).json()["cards"][0]
    assert after["status"] == "needs_you"
    assert after["application"]["awaiting_reason"] == "manual_url"


def test_worker_task_cannot_touch_other_tenant(
    client: TestClient, catalog: None, enqueued: list[tuple[UUID, UUID]]
) -> None:
    card = client.post("/board", json={"job_id": _job_id(client, "Ramp")}, headers=A).json()
    client.patch(f"/board/{card['id']}", json={"status": "prepare"}, headers=A)
    _, app_id = enqueued[0]
    b_id = client.get("/me", headers=B).json()["id"]
    # Running A's application as B: invisible under RLS, so the task can't act on it.
    with pytest.raises(apply_tasks.ApplicationNotVisibleYet):
        run_as_tenant(b_id, apply_tasks._start, str(app_id))
