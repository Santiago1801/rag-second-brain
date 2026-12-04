"""PostgreSQL implementation of ChatRepositoryPort using SQLAlchemy 2.0."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from rag_brain.domain.entities.chat import (
    ChatCitation,
    ChatConversation,
    ChatMessage,
    ChatRole,
)
from rag_brain.infrastructure.db.models import ChatConversationModel, ChatMessageModel


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _conversation_to_domain(model: ChatConversationModel) -> ChatConversation:
    return ChatConversation(
        id=model.id,
        title=model.title,
        group_filter=model.group_filter,
        document_ids_filter=tuple(model.document_ids_filter or ()),
        created_at=_ensure_utc(model.created_at),
        updated_at=_ensure_utc(model.updated_at),
    )


def _citation_to_dict(citation: ChatCitation) -> dict[str, Any]:
    return {
        "document_id": citation.document_id,
        "document_title": citation.document_title,
        "file_path": citation.file_path,
        "section_title": citation.section_title,
        "excerpt": citation.excerpt,
        "score": citation.score,
    }


def _dict_to_citation(raw: dict[str, Any]) -> ChatCitation:
    return ChatCitation(
        document_id=str(raw.get("document_id", "")),
        document_title=str(raw.get("document_title", "")),
        file_path=str(raw.get("file_path", "")),
        section_title=str(raw.get("section_title", "")),
        excerpt=str(raw.get("excerpt", "")),
        score=float(raw.get("score", 0.0)),
    )


def _message_to_domain(model: ChatMessageModel) -> ChatMessage:
    return ChatMessage(
        id=model.id,
        conversation_id=model.conversation_id,
        role=ChatRole(model.role),
        content=model.content,
        citations=tuple(_dict_to_citation(item) for item in (model.citations or ())),
        created_at=_ensure_utc(model.created_at),
    )


class PostgresChatRepository:
    """Implements ChatRepositoryPort over `chat_conversations` and `chat_messages`."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def create_conversation(self, conversation: ChatConversation) -> ChatConversation:
        with self._session_factory() as session:
            try:
                model = ChatConversationModel(
                    id=conversation.id,
                    title=conversation.title,
                    group_filter=conversation.group_filter,
                    document_ids_filter=list(conversation.document_ids_filter),
                    created_at=_ensure_utc(conversation.created_at),
                    updated_at=_ensure_utc(conversation.updated_at),
                )
                session.add(model)
                session.commit()
                return _conversation_to_domain(model)
            except Exception:
                session.rollback()
                raise

    def update_conversation(self, conversation: ChatConversation) -> ChatConversation:
        with self._session_factory() as session:
            try:
                model = ChatConversationModel(
                    id=conversation.id,
                    title=conversation.title,
                    group_filter=conversation.group_filter,
                    document_ids_filter=list(conversation.document_ids_filter),
                    created_at=_ensure_utc(conversation.created_at),
                    updated_at=_ensure_utc(conversation.updated_at),
                )
                merged = session.merge(model)
                session.commit()
                return _conversation_to_domain(merged)
            except Exception:
                session.rollback()
                raise

    def get_conversation(self, conversation_id: str) -> ChatConversation | None:
        with self._session_factory() as session:
            stmt = select(ChatConversationModel).where(ChatConversationModel.id == conversation_id)
            row = session.execute(stmt).scalar_one_or_none()
            return _conversation_to_domain(row) if row is not None else None

    def list_conversations(self) -> list[ChatConversation]:
        with self._session_factory() as session:
            stmt = select(ChatConversationModel).order_by(
                ChatConversationModel.updated_at.desc(),
                ChatConversationModel.created_at.desc(),
            )
            rows = session.execute(stmt).scalars().all()
            return [_conversation_to_domain(row) for row in rows]

    def add_message(self, message: ChatMessage) -> ChatMessage:
        with self._session_factory() as session:
            try:
                model = ChatMessageModel(
                    id=message.id,
                    conversation_id=message.conversation_id,
                    role=message.role.value,
                    content=message.content,
                    citations=[_citation_to_dict(c) for c in message.citations],
                    created_at=_ensure_utc(message.created_at),
                )
                session.add(model)
                session.commit()
                return _message_to_domain(model)
            except Exception:
                session.rollback()
                raise

    def list_messages(self, conversation_id: str) -> list[ChatMessage]:
        with self._session_factory() as session:
            stmt = (
                select(ChatMessageModel)
                .where(ChatMessageModel.conversation_id == conversation_id)
                .order_by(ChatMessageModel.created_at.asc())
            )
            rows = session.execute(stmt).scalars().all()
            return [_message_to_domain(row) for row in rows]

    def delete_conversation(self, conversation_id: str) -> bool:
        with self._session_factory() as session:
            try:
                stmt = select(ChatConversationModel).where(
                    ChatConversationModel.id == conversation_id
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
