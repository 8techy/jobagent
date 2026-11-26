from __future__ import annotations

import os
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

os.environ.setdefault("API_JWT_SECRET", "test-secret-" + "x" * 32)
os.environ.setdefault("ENV", "test")

import jwt
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.exc import OperationalError

from app.config import get_settings
from app.main import create_app

API_DIR = Path(__file__).resolve().parents[1]


def alembic_config() -> Config:
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", get_settings().database_owner_url)
    return cfg


def make_token(user_email: str, **overrides: Any) -> str:
    s = get_settings()
    now = int(time.time())
    claims: dict[str, Any] = {
        "iss": s.api_jwt_issuer,
        "aud": s.api_jwt_audience,
        "sub": "1",
        "email": user_email,
        "name": None,
        "iat": now,
        "exp": now + 300,
    }
    claims.update(overrides)
    secret = claims.pop("_secret", s.api_jwt_secret.get_secret_value())
    return jwt.encode(claims, secret, algorithm="HS256")


def auth_headers(user_email: str, **overrides: Any) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(user_email, **overrides)}"}


def _require_test_database() -> None:
    """These tests TRUNCATE tables. Refuse to touch anything but a *_test database."""
    for url in (get_settings().database_url, get_settings().database_owner_url):
        name = make_url(url).database or ""
        if not name.endswith("_test"):
            pytest.exit(
                f"Refusing to run DB tests against database {name!r}: the name must end in "
                "'_test' (e.g. jobagent_test). See README > Development.",
                returncode=2,
            )


@pytest.fixture(scope="session")
def owner_engine() -> Iterator[Any]:
    _require_test_database()
    engine = create_engine(get_settings().database_owner_url, connect_args={"connect_timeout": 3})
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except OperationalError as exc:
        if os.environ.get("REQUIRE_DB") == "1":
            raise
        pytest.skip(f"Postgres not reachable ({exc.__class__.__name__}); set REQUIRE_DB=1 in CI")
    command.upgrade(alembic_config(), "head")
    yield engine
    engine.dispose()


@pytest.fixture
def clean_db(owner_engine: Any) -> Iterator[None]:
    def truncate() -> None:
        with owner_engine.begin() as conn:
            conn.execute(
                text(
                    "TRUNCATE users, jobs, source_state, auth.users, auth.accounts, auth.sessions, "
                    "auth.verification_token CASCADE"
                )
            )

    truncate()
    yield
    truncate()


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as c:
        yield c
