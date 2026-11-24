from __future__ import annotations

import time
from typing import Any

import jwt
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.auth import current_principal
from app.main import PUBLIC_PATHS, create_app
from tests.conftest import auth_headers, make_token

# --- token validation (no DB needed: auth fails before any query) ----------------------------


def test_missing_token_is_401(client: TestClient) -> None:
    assert client.get("/me").status_code == 401


@pytest.mark.parametrize(
    "overrides",
    [
        {"_secret": "a-different-secret-" + "y" * 32},  # forged signature
        {"exp": int(time.time()) - 120, "iat": int(time.time()) - 400},  # expired
        {"aud": "someone-else"},  # wrong audience
        {"iss": "evil-issuer"},  # wrong issuer
        {"exp": int(time.time()) + 3600},  # lifetime > 15 min
        {"email": "not-an-email"},
    ],
    ids=["forged", "expired", "wrong-aud", "wrong-iss", "too-long", "bad-email"],
)
def test_invalid_tokens_rejected(client: TestClient, overrides: dict[str, Any]) -> None:
    r = client.get("/me", headers=auth_headers("a@example.com", **overrides))
    assert r.status_code == 401


def test_alg_none_rejected(client: TestClient) -> None:
    token = jwt.encode(
        {
            "email": "a@example.com",
            "sub": "1",
            "iat": int(time.time()),
            "exp": int(time.time()) + 60,
            "iss": "jobagent-web",
            "aud": "jobagent-api",
        },
        key=None,
        algorithm="none",
    )
    r = client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_every_route_requires_auth() -> None:
    """Spec: every API route requires auth. New routers can't silently forget it."""

    def calls(dependant: Any) -> set[Any]:
        out = {dependant.call}
        for sub in dependant.dependencies:
            out |= calls(sub)
        return out

    app = create_app()
    unprotected = [
        r.path
        for r in app.routes
        if isinstance(r, APIRoute)
        and r.path not in PUBLIC_PATHS
        and current_principal not in calls(r.dependant)
    ]
    assert unprotected == []


def test_health_is_public(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok", "checks": {}}


# --- sign-up / provisioning (needs DB) --------------------------------------------------------


@pytest.mark.db
def test_two_users_sign_up_and_see_only_themselves(client: TestClient, clean_db: None) -> None:
    a = client.get("/me", headers=auth_headers("Alice@Example.com", name="Alice"))
    b = client.get("/me", headers=auth_headers("bob@example.com"))
    assert a.status_code == 200 and b.status_code == 200
    a_body, b_body = a.json(), b.json()
    assert a_body["email"] == "alice@example.com"
    assert a_body["name"] == "Alice"
    assert b_body["email"] == "bob@example.com"
    assert a_body["id"] != b_body["id"]
    assert a_body["settings"]["daily_submission_cap"] == 15

    # Signing in again (any casing) maps to the same user.
    again = client.get("/me", headers=auth_headers("ALICE@example.com"))
    assert again.json()["id"] == a_body["id"]


@pytest.mark.db
def test_settings_patch_is_isolated(client: TestClient, clean_db: None) -> None:
    ha, hb = auth_headers("a@example.com"), auth_headers("b@example.com")
    client.get("/me", headers=hb)
    r = client.patch(
        "/me/settings",
        headers=ha,
        json={"timezone": "America/Chicago", "daily_submission_cap": 5},
    )
    assert r.status_code == 200, r.text
    assert r.json()["timezone"] == "America/Chicago"
    b = client.get("/me", headers=hb).json()
    assert b["settings"]["timezone"] == "UTC"
    assert b["settings"]["daily_submission_cap"] == 15


@pytest.mark.db
def test_settings_validation(client: TestClient, clean_db: None) -> None:
    h = auth_headers("a@example.com")
    bad_tz = client.patch("/me/settings", headers=h, json={"timezone": "Mars/Base"})
    assert bad_tz.status_code == 422
    assert (
        client.patch("/me/settings", headers=h, json={"daily_submission_cap": 500}).status_code
        == 422
    )
    assert client.patch("/me/settings", headers=h, json={"is_admin": True}).status_code == 422


def test_make_token_roundtrip() -> None:
    from app.auth import verify_api_token

    assert verify_api_token(make_token("z@example.com"))["email"] == "z@example.com"
