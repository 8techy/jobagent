"""Local mock ATS sites used by browser-automation tests (spec 7.4).

M0 ships the skeleton. The full Greenhouse/Ashby/Lever flows arrive in M6 and Workday in M7.
Automation tests must only ever target this app, never real employer sites.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

app = FastAPI(title="mock-ats", docs_url=None, redoc_url=None)

BOARDS = {
    "greenhouse": "Greenhouse-style single-page application (M6)",
    "ashby": "Ashby-style application (M6)",
    "lever": "Lever-style application (M6)",
    "workday": "Workday-style multi-page flow with account creation (M7)",
}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    items = "".join(f"<li><code>{k}</code>: {v}</li>" for k, v in BOARDS.items())
    return (
        "<!doctype html><html><head><meta charset='utf-8'><title>Mock ATS</title></head>"
        f"<body><h1>Mock ATS (test only)</h1><ul>{items}</ul></body></html>"
    )
