"""SQLAlchemy 2 models for the S3-SOP / S2-IAM stub.

Every business table carries the platform-wide columns: id (UUID string), org_id,
site_id, created_at, created_by, updated_at, deleted_at. Timestamps that prove the
audit trail (completed_at, occurred_at) are stored as timezone-aware ISO-8601 strings
ending in +00:00, produced by the server with datetime.now(timezone.utc).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from mock_sop_iam.db import Base


def utc_now_iso() -> str:
    """Server-side UTC timestamp with an explicit +00:00 offset."""
    return datetime.now(timezone.utc).isoformat()


class Member(Base):
    __tablename__ = "members"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(40), index=True)
    site_id: Mapped[str] = mapped_column(String(40), index=True)
    name: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(40), default="member_manager")
    token: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    created_at: Mapped[str] = mapped_column(String(40), default=utc_now_iso)
    created_by: Mapped[str] = mapped_column(String(40), default="seed")
    updated_at: Mapped[str] = mapped_column(String(40), default=utc_now_iso)
    deleted_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class SopInstance(Base):
    __tablename__ = "sop_instances"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(40), index=True)
    site_id: Mapped[str] = mapped_column(String(40), index=True)
    title: Mapped[str] = mapped_column(String(120))
    assignee_id: Mapped[str] = mapped_column(String(40), index=True)
    status: Mapped[str] = mapped_column(String(24), default="in_progress")
    created_at: Mapped[str] = mapped_column(String(40), default=utc_now_iso)
    created_by: Mapped[str] = mapped_column(String(40), default="seed")
    updated_at: Mapped[str] = mapped_column(String(40), default=utc_now_iso)
    deleted_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    completed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class SopStep(Base):
    """Per-instance step state (the definition is fixed by the template seed)."""

    __tablename__ = "sop_steps"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(40), index=True)
    site_id: Mapped[str] = mapped_column(String(40), index=True)
    instance_id: Mapped[str] = mapped_column(String(40), index=True)
    seq: Mapped[int] = mapped_column()
    title: Mapped[str] = mapped_column(String(120))
    require_attachment: Mapped[bool] = mapped_column(default=False)
    require_text: Mapped[bool] = mapped_column(default=False)
    min_text_len: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(String(24), default="pending")
    text_record: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_by: Mapped[str | None] = mapped_column(String(40), nullable=True)
    completed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[str] = mapped_column(String(40), default=utc_now_iso)
    created_by: Mapped[str] = mapped_column(String(40), default="seed")
    updated_at: Mapped[str] = mapped_column(String(40), default=utc_now_iso)
    deleted_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class SopAttachment(Base):
    __tablename__ = "sop_attachments"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(40), index=True)
    site_id: Mapped[str] = mapped_column(String(40), index=True)
    instance_id: Mapped[str] = mapped_column(String(40), index=True)
    seq: Mapped[int] = mapped_column()
    filename: Mapped[str] = mapped_column(String(200))
    mime_type: Mapped[str] = mapped_column(String(80))
    size: Mapped[int] = mapped_column()
    sha256: Mapped[str] = mapped_column(String(64))
    content: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[str] = mapped_column(String(40), default=utc_now_iso)
    created_by: Mapped[str] = mapped_column(String(40), default="seed")
    updated_at: Mapped[str] = mapped_column(String(40), default=utc_now_iso)
    deleted_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class TimelineEvent(Base):
    __tablename__ = "timeline_events"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(40), index=True)
    site_id: Mapped[str] = mapped_column(String(40), index=True)
    instance_id: Mapped[str] = mapped_column(String(40), index=True)
    seq: Mapped[int] = mapped_column()
    event_type: Mapped[str] = mapped_column(String(60))
    actor_id: Mapped[str] = mapped_column(String(40))
    occurred_at: Mapped[str] = mapped_column(String(40), default=utc_now_iso)
    created_at: Mapped[str] = mapped_column(String(40), default=utc_now_iso)
    created_by: Mapped[str] = mapped_column(String(40), default="seed")
    updated_at: Mapped[str] = mapped_column(String(40), default=utc_now_iso)
    deleted_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
