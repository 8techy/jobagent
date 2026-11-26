"""FastAPI application factory."""

from __future__ import annotations

import re
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.auth import current_principal
from app.config import get_settings
from app.logging_setup import configure_logging, init_sentry, trace_id_var, user_id_var
from app.routers import board, health, jobs, me

# Routes that may be called without a user token. Everything else must depend on
# `current_principal` (enforced by tests/test_auth.py::test_every_route_requires_auth).
PUBLIC_PATHS = frozenset({"/health", "/ready"})

_TRACE_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    init_sentry(
        settings.sentry_dsn.get_secret_value() if settings.sentry_dsn else None, settings.env
    )

    app = FastAPI(
        title="jobagent API",
        version="0.1.0",
        docs_url="/docs" if settings.env != "prod" else None,
        redoc_url=None,
    )

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=False,
            allow_methods=["*"],
            allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        )

    @app.middleware("http")
    async def _trace(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        incoming = request.headers.get("x-request-id", "")
        trace_id = incoming if _TRACE_RE.match(incoming) else uuid.uuid4().hex
        t1 = trace_id_var.set(trace_id)
        t2 = user_id_var.set(None)
        try:
            response = await call_next(request)
        finally:
            trace_id_var.reset(t1)
            user_id_var.reset(t2)
        response.headers["X-Request-ID"] = trace_id
        return response

    app.include_router(health.router)
    authed = [Depends(current_principal)]
    app.include_router(me.router, dependencies=authed)
    app.include_router(jobs.router, dependencies=authed)
    app.include_router(board.router, dependencies=authed)
    return app


app = create_app()
