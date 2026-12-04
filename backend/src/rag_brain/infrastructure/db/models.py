"""SQLAlchemy 2.0 ORM models for PostgreSQL persistence."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base for all ORM models and Alembic metadata."""


class DocumentModel(Base):
    """Unified documents table storing Markdown notes and imported files."""

    __tablename__ = "documents"
    __table_args__ = (
        Index("ix_documents_group_name", "group_name"),
        Index("ix_documents_source_type", "source_type"),
        Index("ix_documents_updated_at", "updated_at"),
        Index("ix_documents_content_hash", "content_hash"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="note")
    file_path: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    group_name: Mapped[str] = mapped_column(String(120), nullable=False, default="General")
    tags: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=False,
        default=list,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    indexing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
