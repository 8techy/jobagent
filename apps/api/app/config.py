"""Runtime configuration. Every field is documented in the repo-root `.env.example`."""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

DEFAULT_SIMPLIFY_FEEDS = ("SimplifyJobs/Summer2027-Internships@dev",)
DEFAULT_JOBRIGHT_REPOS = (
    "jobright-ai/2026-Software-Engineer-Internship@master",
    "jobright-ai/2026-Data-Analysis-Internship@master",
)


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
    # Comma-separated in the environment; empty means "use the default".
    simplify_feeds: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: list(DEFAULT_SIMPLIFY_FEEDS)
    )
    jobright_repos: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: list(DEFAULT_JOBRIGHT_REPOS)
    )
    ingest_user_agent: str = "jobagent-ingest/0.1 (self-hosted)"

    llm_model_strong: str = "claude-sonnet-5-5"
    llm_model_fast: str = "claude-haiku-5-5"

    @field_validator("simplify_feeds", "jobright_repos", mode="before")
    @classmethod
    def _split_csv(cls, v: object, info: ValidationInfo) -> object:
        if isinstance(v, str):
            items = [x.strip() for x in v.split(",") if x.strip()]
            if not items:
                return list(
                    DEFAULT_SIMPLIFY_FEEDS
                    if info.field_name == "simplify_feeds"
                    else DEFAULT_JOBRIGHT_REPOS
                )
            return items
        return v

    @field_validator("api_jwt_secret")
    @classmethod
    def _secret_long_enough(cls, v: SecretStr) -> SecretStr:
        if len(v.get_secret_value()) < 32:
            raise ValueError("API_JWT_SECRET must be at least 32 characters")
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
