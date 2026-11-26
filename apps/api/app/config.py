"""Runtime configuration. Every field is documented in the repo-root `.env.example`."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", case_sensitive=False)

    env: Literal["dev", "test", "prod"] = "dev"

    # Runtime role (app_user): subject to RLS. Used by the API and workers.
    database_url: str = "postgresql+psycopg://app_user:app_user@127.0.0.1:5432/jobagent"
    # Owner role (app_owner): migrations and test fixtures only.
    database_owner_url: str = "postgresql+psycopg://app_owner:app_owner@127.0.0.1:5432/jobagent"

    redis_url: str = "redis://127.0.0.1:6379/0"

    # Shared with the web server, which mints short-lived API tokens.
    api_jwt_secret: SecretStr = Field(default=SecretStr(""))
    api_jwt_issuer: str = "jobagent-web"
    api_jwt_audience: str = "jobagent-api"
    api_jwt_max_lifetime_seconds: int = 15 * 60

    cors_origins: list[str] = Field(default_factory=list)

    log_level: str = "INFO"
    sentry_dsn: SecretStr | None = None

    # Job discovery feeds (spec section 5). "owner/repo@branch".
    ingest_enabled: bool = True
    simplify_feeds: list[str] = Field(
        default_factory=lambda: ["SimplifyJobs/Summer2027-Internships@dev"]
    )
    jobright_repos: list[str] = Field(
        default_factory=lambda: [
            "jobright-ai/2026-Software-Engineer-Internship@master",
            "jobright-ai/2026-Data-Analysis-Internship@master",
        ]
    )
    ingest_user_agent: str = "jobagent-ingest/0.1 (self-hosted)"

    llm_model_strong: str = "claude-sonnet-5-5"
    llm_model_fast: str = "claude-haiku-5-5"

    @field_validator("api_jwt_secret")
    @classmethod
    def _secret_long_enough(cls, v: SecretStr) -> SecretStr:
        if len(v.get_secret_value()) < 32:
            raise ValueError("API_JWT_SECRET must be at least 32 characters")
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
