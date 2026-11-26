"""Jobs (global, shared by all users) and per-user board/application state (tenant, RLS)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.apply.states import APPLICATION_STATES, BOARD_STATUSES, sql_in
from app.models.base import Base, TenantMixin, TimestampMixin

# --------------------------------------------------------------------------------------------
# Global tables
# --------------------------------------------------------------------------------------------


class Job(TimestampMixin, Base):
    """One real-world posting, possibly seen in several sources (deduplicated by `dedupe_key`)."""

    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_dedupe_key", "dedupe_key"),
        Index("ix_jobs_active_posted", "is_active", "date_posted"),
        Index("ix_jobs_ats", "ats"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    dedupe_key: Mapped[str] = mapped_column(Text, nullable=False)
    company: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    locations: Mapped[list[str]] = mapped_column(
        ARRAY(Text), server_default=text("'{}'"), nullable=False
    )
    terms: Mapped[list[str]] = mapped_column(
        ARRAY(Text), server_default=text("'{}'"), nullable=False
    )
    category: Mapped[str | None] = mapped_column(Text)
    sponsorship: Mapped[str | None] = mapped_column(Text)
    work_model: Mapped[str | None] = mapped_column(Text)
    # Best apply URL across sources (direct ATS link preferred over a Jobright redirect).
    url: Mapped[str] = mapped_column(Text, nullable=False)
    ats: Mapped[str] = mapped_column(Text, nullable=False)
    # True for jobs that only exist because a user pasted the URL (hidden from browse).
    is_custom: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"), nullable=False)
    date_posted: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class JobSource(Base):
    """A listing as seen in one source feed. Several sources can point at one job."""

    __tablename__ = "job_sources"
    __table_args__ = (
        UniqueConstraint("source", "source_job_id", name="uq_job_sources_source_job"),
        Index("ix_job_sources_job_id", "job_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    job_id: Mapped[UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    # e.g. "simplify:SimplifyJobs/Summer2027-Internships", "jobright:jobright-ai/...", "custom"
    source: Mapped[str] = mapped_column(Text, nullable=False)
    source_job_id: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    ats: Mapped[str] = mapped_column(Text, nullable=False)
    # Whether this source says the listing is open. Jobright rows never close by disappearing.
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"), nullable=False)
    # Authoritative sources decide whether the job is open; Jobright isn't (spec section 5).
    authoritative: Mapped[bool] = mapped_column(
        Boolean, server_default=text("true"), nullable=False
    )
    raw: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SourceState(Base):
    """Per-feed HTTP cache validators and last-run stats."""

    __tablename__ = "source_state"

    source: Mapped[str] = mapped_column(Text, primary_key=True)
    etag: Mapped[str | None] = mapped_column(Text)
    last_modified: Mapped[str | None] = mapped_column(Text)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_status: Mapped[str | None] = mapped_column(Text)
    last_count: Mapped[int | None] = mapped_column(Integer)
    last_duration_ms: Mapped[int | None] = mapped_column(Integer)


class JobDescription(Base):
    """Cached full job description (filled on demand from M3)."""

    __tablename__ = "job_descriptions"

    job_id: Mapped[UUID] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


# --------------------------------------------------------------------------------------------
# Tenant tables (forced RLS on user_id)
# --------------------------------------------------------------------------------------------


class UserJob(TenantMixin, TimestampMixin, Base):
    """A job on one user's board."""

    __tablename__ = "user_jobs"
    __table_args__ = (
        UniqueConstraint("user_id", "job_id", name="uq_user_jobs_user_job"),
        CheckConstraint(f"status IN ({sql_in(BOARD_STATUSES)})", name="status_valid"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    job_id: Mapped[UUID] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(Text, server_default="inbox", nullable=False)
    score: Mapped[float | None] = mapped_column(Float)
    score_explanation: Mapped[str | None] = mapped_column(Text)
    hidden: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), nullable=False)


class Application(TenantMixin, TimestampMixin, Base):
    """One attempt to apply to a job. State is persisted so restarts never lose progress."""

    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint(f"state IN ({sql_in(APPLICATION_STATES)})", name="state_valid"),
        # At most one non-terminal application per board card.
        Index(
            "uq_applications_one_active",
            "user_job_id",
            unique=True,
            postgresql_where=text("state NOT IN ('submitted', 'failed', 'cancelled')"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    user_job_id: Mapped[UUID] = mapped_column(
        ForeignKey("user_jobs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    job_id: Mapped[UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    state: Mapped[str] = mapped_column(Text, server_default="queued", nullable=False)
    apply_url: Mapped[str | None] = mapped_column(Text)
    awaiting_reason: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)


class ApplicationEvent(TenantMixin, Base):
    __tablename__ = "application_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    application_id: Mapped[UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True, nullable=False
    )
    from_state: Mapped[str | None] = mapped_column(Text)
    to_state: Mapped[str] = mapped_column(Text, nullable=False)
    detail: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
