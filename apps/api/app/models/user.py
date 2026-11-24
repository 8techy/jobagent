from __future__ import annotations

from datetime import datetime, time
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Time,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class User(TimestampMixin, Base):
    """App user. Rows are visible only to themselves (RLS on `id`)."""

    __tablename__ = "users"
    __table_args__ = (CheckConstraint("email = lower(email)", name="email_lowercase"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    email: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    name: Mapped[str | None] = mapped_column(Text)
    is_admin: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), nullable=False)


class UserSettings(Base):
    __tablename__ = "user_settings"
    __table_args__ = (
        CheckConstraint("daily_submission_cap BETWEEN 1 AND 50", name="cap_range"),
        CheckConstraint("min_match_score BETWEEN 0 AND 100", name="score_range"),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    timezone: Mapped[str] = mapped_column(String(64), server_default="UTC", nullable=False)
    quiet_hours_start: Mapped[time] = mapped_column(
        Time, server_default=text("'22:00'"), nullable=False
    )
    quiet_hours_end: Mapped[time] = mapped_column(
        Time, server_default=text("'08:00'"), nullable=False
    )
    daily_submission_cap: Mapped[int] = mapped_column(
        Integer, server_default=text("15"), nullable=False
    )
    min_match_score: Mapped[int] = mapped_column(Integer, server_default=text("70"), nullable=False)
    agent_paused: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false"), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
