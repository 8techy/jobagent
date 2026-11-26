"""Lazy resolution of Jobright redirect links to the real ATS URL (spec section 5).

Done once, only when a user prepares that job: one GET following redirects. If we land on
jobright.ai, read the apply link out of the page; if that fails the user pastes the URL.
"""

from __future__ import annotations

import json
import logging
import re

import httpx

from app.ingest.ats import detect_ats

log = logging.getLogger(__name__)

_APPLY_LINK = re.compile(
    r'"(?:applyLink|applyUrl|originalUrl|externalApplyUrl|jobUrl)"\s*:\s*"(?P<url>https?:[^"]+)"'
)


def resolve_jobright(url: str, client: httpx.Client) -> str | None:
    try:
        resp = client.get(url)
    except httpx.HTTPError as exc:
        log.warning("jobright resolve failed", extra={"ctx": {"error": repr(exc)}})
        return None
    final = str(resp.url)
    if detect_ats(final) != "jobright_redirect":
        return final
    if resp.status_code != 200:
        return None
    for match in _APPLY_LINK.finditer(resp.text):
        try:
            candidate = str(json.loads(f'"{match.group("url")}"'))
        except json.JSONDecodeError:
            continue
        if detect_ats(candidate) != "jobright_redirect":
            return candidate
    return None
