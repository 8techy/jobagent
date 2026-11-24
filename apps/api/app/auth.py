"""API authentication.

The Next.js server (Auth.js) mints a short-lived HS256 JWT per request batch and calls the API with
`Authorization: Bearer <jwt>`. We verify it, then map the verified email to an app user. See
docs/DECISIONS.md D5.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated, Any
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import anonymous_session, ensure_user, tenant_session
from app.logging_setup import user_id_var

_bearer = HTTPBearer(auto_error=False)

_UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="not authenticated",
    headers={"WWW-Authenticate": "Bearer"},
)


@dataclass(frozen=True)
class Principal:
    user_id: UUID
    email: str


def verify_api_token(token: str) -> dict[str, Any]:
    """Validate signature, issuer, audience, expiry and maximum lifetime. Raises on failure."""
    s = get_settings()
    claims: dict[str, Any] = jwt.decode(
        token,
        s.api_jwt_secret.get_secret_value(),
        algorithms=["HS256"],
        audience=s.api_jwt_audience,
        issuer=s.api_jwt_issuer,
        leeway=10,
        options={"require": ["exp", "iat", "sub", "iss", "aud"]},
    )
    if int(claims["exp"]) - int(claims["iat"]) > s.api_jwt_max_lifetime_seconds:
        raise jwt.InvalidTokenError("token lifetime too long")
    email = claims.get("email")
    if not isinstance(email, str) or "@" not in email:
        raise jwt.InvalidTokenError("missing email")
    return claims


def _provision(email: str, name: str | None) -> UUID:
    with anonymous_session() as session:
        return ensure_user(session, email, name)


async def current_principal(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Principal:
    # async so the user_id log context set here propagates to the endpoint's threadpool call.
    if creds is None or creds.scheme.lower() != "bearer":
        raise _UNAUTHORIZED
    try:
        claims = verify_api_token(creds.credentials)
    except jwt.PyJWTError:
        raise _UNAUTHORIZED from None
    name = claims.get("name") if isinstance(claims.get("name"), str) else None
    user_id = await run_in_threadpool(_provision, claims["email"], name)
    user_id_var.set(str(user_id))
    return Principal(user_id=user_id, email=claims["email"].strip().lower())


CurrentPrincipal = Annotated[Principal, Depends(current_principal)]


def tenant_db(principal: CurrentPrincipal) -> Iterator[Session]:
    """A DB session scoped by RLS to the authenticated user."""
    with tenant_session(principal.user_id) as session:
        yield session


TenantDB = Annotated[Session, Depends(tenant_db)]
