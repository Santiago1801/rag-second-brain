"""PostgreSQL implementation of NoteRepositoryPort using SQLAlchemy 2.0."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import cast, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session, sessionmaker

from rag_brain.domain.entities.note import DocumentSourceType, IndexingStatus, Note
from rag_brain.infrastructure.db.models import DocumentModel


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _to_domain(model: DocumentModel) -> Note:
    return Note(
        id=model.id,
        title=model.title,
        slug=model.slug,
        group_name=model.group_name,
        tags=tuple(model.tags or ()),
        content=model.content,
        content_hash=model.content_hash,
        file_path=model.file_path,
        source_type=DocumentSourceType(model.source_type),
        indexing_status=IndexingStatus(model.indexing_status),
        created_at=_ensure_utc(model.created_at),
        updated_at=_ensure_utc(model.updated_at),
    )


def _to_model(note: Note) -> DocumentModel:
    return DocumentModel(
        id=note.id,
        title=note.title,
        slug=note.slug,
        source_type=note.source_type.value,
        file_path=note.file_path,
        group_name=note.group_name,
        tags=list(note.tags),
        content=note.content,
        content_hash=note.content_hash,
        indexing_status=note.indexing_status.value,
        created_at=_ensure_utc(note.created_at),
        updated_at=_ensure_utc(note.updated_at),
    )


class PostgresNoteRepository:
    """Implements NoteRepositoryPort over the PostgreSQL `documents` table."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def save(self, note: Note) -> Note:
        with self._session_factory() as session:
            try:
                merged = session.merge(_to_model(note))
                session.commit()
                return _to_domain(merged)
            except Exception:
                session.rollback()
                raise

    def get_by_id(self, note_id: str) -> Note | None:
        with self._session_factory() as session:
            stmt = select(DocumentModel).where(
                DocumentModel.id == note_id,
                DocumentModel.source_type == DocumentSourceType.NOTE.value,
            )
            row = session.execute(stmt).scalar_one_or_none()
            return _to_domain(row) if row is not None else None

    def list_all(
        self,
        *,
        group_name: str | None = None,
        tag: str | None = None,
    ) -> list[Note]:
        with self._session_factory() as session:
            stmt = select(DocumentModel).where(
                DocumentModel.source_type == DocumentSourceType.NOTE.value
            )
            if group_name is not None:
                stmt = stmt.where(DocumentModel.group_name == group_name)

            dialect_name = session.bind.dialect.name if session.bind is not None else ""
            filter_tag_in_python = False
            if tag is not None:
                if dialect_name == "postgresql":
                    stmt = stmt.where(cast(DocumentModel.tags, JSONB).contains([tag]))
                else:
                    filter_tag_in_python = True

            stmt = stmt.order_by(DocumentModel.updated_at.desc(), DocumentModel.created_at.desc())
            rows = session.execute(stmt).scalars().all()
            notes = [_to_domain(row) for row in rows]
            if filter_tag_in_python and tag is not None:
                notes = [note for note in notes if tag in note.tags]
            return notes

    def delete(self, note_id: str) -> bool:
        with self._session_factory() as session:
            try:
                stmt = select(DocumentModel).where(
                    DocumentModel.id == note_id,
                    DocumentModel.source_type == DocumentSourceType.NOTE.value,
                )
                row = session.execute(stmt).scalar_one_or_none()
                if row is None:
                    return False
                session.delete(row)
                session.commit()
                return True
            except Exception:
                session.rollback()
                raise
