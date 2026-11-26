"""Conditional HTTP GET (ETag / If-Modified-Since) for feeds."""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from app.config import get_settings


@dataclass(frozen=True)
class FetchResult:
    not_modified: bool
    body: bytes = b""
    etag: str | None = None
    last_modified: str | None = None


def make_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(
        timeout=httpx.Timeout(60.0, connect=10.0),
        follow_redirects=True,
        headers={"User-Agent": get_settings().ingest_user_agent},
        transport=transport,
    )


def fetch_conditional(
    client: httpx.Client, url: str, etag: str | None, last_modified: str | None
) -> FetchResult:
    headers: dict[str, str] = {}
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified
    resp = client.get(url, headers=headers)
    if resp.status_code == 304:
        return FetchResult(not_modified=True, etag=etag, last_modified=last_modified)
    resp.raise_for_status()
    return FetchResult(
        not_modified=False,
        body=resp.content,
        etag=resp.headers.get("etag"),
        last_modified=resp.headers.get("last-modified"),
    )
