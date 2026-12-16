"""PostgreSQL implementation of GroupRepositoryPort using SQLAlchemy 2.0."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from rag_brain.domain.entities.group import (
    DEFAULT_GROUP_NAME,
    Group,
    GroupWithUsage,
)
from rag_brain.domain.exceptions import GroupAlreadyExistsError
from rag_brain.infrastructure.db.models import (
    ChatConversationModel,
    DocumentModel,
    GroupModel,
    StudyDeckModel,
)


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _to_domain(model: GroupModel) -> Group:
    return Group(
        id=model.id,
        name=model.name,
        color=model.color,
        description=model.description or "",
        is_default=bool(model.is_default),
        created_at=_ensure_utc(model.created_at),
        updated_at=_ensure_utc(model.updated_at),
    )


def _to_model(group: Group) -> GroupModel:
    return GroupModel(
        id=group.id,
        name=group.name,
        color=group.color,
        description=group.description,
        is_default=group.is_default,
        created_at=_ensure_utc(group.created_at),
        updated_at=_ensure_utc(group.updated_at),
    )


def _reassign_references_in_session(
    session: Session,
    old_name: str,
    new_name: str,
) -> int:
    """Case-insensitively update group references across documents, chats, and decks."""
    old_lower = " ".join(old_name.split()).strip().lower()
    doc_result = session.execute(
        update(DocumentModel)
        .where(func.lower(func.trim(DocumentModel.group_name)) == old_lower)
        .values(group_name=new_name)
    )
    session.execute(
        update(ChatConversationModel)
        .where(
            ChatConversationModel.group_filter.is_not(None),
            func.lower(func.trim(ChatConversationModel.group_filter)) == old_lower,
        )
        .values(group_filter=new_name)
    )
    session.execute(
        update(StudyDeckModel)
        .where(
            StudyDeckModel.group_name.is_not(None),
            func.lower(func.trim(StudyDeckModel.group_name)) == old_lower,
        )
        .values(group_name=new_name)
    )
    return int(doc_result.rowcount or 0)


class PostgresGroupRepository:
    """Implements GroupRepositoryPort over PostgreSQL `groups` and related tables."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def ensure_default_group(self) -> Group:
        with self._session_factory() as session:
            stmt = select(GroupModel).where(
                (GroupModel.is_default.is_(True))
                | (func.lower(GroupModel.name) == DEFAULT_GROUP_NAME.lower())
            )
            existing = session.execute(stmt).scalars().first()
            if existing is not None:
                return _to_domain(existing)

            default_group = Group.create_default()
            try:
                session.add(_to_model(default_group))
                session.commit()
                return default_group
            except IntegrityError:
                session.rollback()
                fallback = session.execute(stmt).scalars().first()
                if fallback is not None:
                    return _to_domain(fallback)
                raise

    def list_all_with_counts(self) -> list[GroupWithUsage]:
        with self._session_factory() as session:
            group_rows = session.execute(select(GroupModel)).scalars().all()
            count_rows = session.execute(
                select(
                    func.lower(func.trim(DocumentModel.group_name)),
                    func.count(DocumentModel.id),
                ).group_by(func.lower(func.trim(DocumentModel.group_name)))
            ).all()

            counts_by_lower: dict[str, int] = {
                str(name_lower): int(count)
                for name_lower, count in count_rows
                if name_lower is not None
            }

            items = [
                GroupWithUsage(
                    group=_to_domain(row),
                    document_count=counts_by_lower.get(row.name.lower(), 0),
                )
                for row in group_rows
            ]
            items.sort(key=lambda item: (not item.group.is_default, item.group.name.lower()))
            return items

    def get_by_id(self, group_id: str) -> Group | None:
        with self._session_factory() as session:
            stmt = select(GroupModel).where(GroupModel.id == group_id)
            row = session.execute(stmt).scalar_one_or_none()
            return _to_domain(row) if row is not None else None

    def get_by_name_ci(self, name: str) -> Group | None:
        normalized = " ".join(name.split()).strip().lower()
        if not normalized:
            return None
        with self._session_factory() as session:
            stmt = select(GroupModel).where(func.lower(GroupModel.name) == normalized)
            row = session.execute(stmt).scalar_one_or_none()
            return _to_domain(row) if row is not None else None

    def save(self, group: Group) -> Group:
        with self._session_factory() as session:
            try:
                merged = session.merge(_to_model(group))
                session.commit()
                return _to_domain(merged)
            except IntegrityError as exc:
                session.rollback()
                raise GroupAlreadyExistsError(group.name) from exc
            except Exception:
                session.rollback()
                raise

    def update_and_rename_references(self, group: Group, old_name: str) -> tuple[Group, int]:
        with self._session_factory() as session:
            try:
                merged = session.merge(_to_model(group))
                session.flush()
                updated_docs = _reassign_references_in_session(session, old_name, group.name)
                session.commit()
                return _to_domain(merged), updated_docs
            except IntegrityError as exc:
                session.rollback()
                raise GroupAlreadyExistsError(group.name) from exc
            except Exception:
                session.rollback()
                raise

    def delete_and_reassign_references(
        self,
        group_id: str,
        old_name: str,
        fallback_name: str,
    ) -> int | None:
        with self._session_factory() as session:
            try:
                stmt = select(GroupModel).where(GroupModel.id == group_id)
                row = session.execute(stmt).scalar_one_or_none()
                if row is None:
                    return None
                reassigned_docs = _reassign_references_in_session(session, old_name, fallback_name)
                session.delete(row)
                session.commit()
                return reassigned_docs
            except Exception:
                session.rollback()
                raise
