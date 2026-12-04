"""Pure domain entities for persisted RAG chat conversations and citations."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

from rag_brain.domain.exceptions import DomainError


class ChatRole(StrEnum):
    """Author role for a persisted chat message."""

    USER = "user"
    ASSISTANT = "assistant"


@dataclass(frozen=True, slots=True)
class ChatCitation:
    """Verifiable source reference attached to an assistant RAG response."""

    document_id: str
    document_title: str
    file_path: str
    section_title: str
    excerpt: str
    score: float


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """Single persisted turn inside a RAG conversation."""

    id: str
    conversation_id: str
    role: ChatRole
    content: str
    citations: tuple[ChatCitation, ...]
    created_at: datetime

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise DomainError("ChatMessage id cannot be empty.")
        if not self.conversation_id.strip():
            raise DomainError("ChatMessage conversation_id cannot be empty.")
        if not self.content.strip():
            raise DomainError("ChatMessage content cannot be empty.")

    @classmethod
    def create(
        cls,
        *,
        conversation_id: str,
        role: ChatRole,
        content: str,
        citations: Iterable[ChatCitation] = (),
        message_id: str | None = None,
        now: datetime | None = None,
    ) -> ChatMessage:
        """Create a validated ChatMessage entity."""
        resolved_id = (message_id or str(uuid.uuid4())).strip()
        return cls(
            id=resolved_id,
            conversation_id=conversation_id.strip(),
            role=role,
            content=content.strip(),
            citations=tuple(citations),
            created_at=now or datetime.now(UTC),
        )


@dataclass(frozen=True, slots=True)
class ChatConversation:
    """Persisted RAG conversation with optional group/document retrieval scope."""

    id: str
    title: str
    group_filter: str | None
    document_ids_filter: tuple[str, ...]
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise DomainError("ChatConversation id cannot be empty.")
        if not self.title.strip():
            raise DomainError("ChatConversation title cannot be empty.")

    @classmethod
    def create(
        cls,
        *,
        title: str,
        group_filter: str | None = None,
        document_ids_filter: Iterable[str] = (),
        conversation_id: str | None = None,
        now: datetime | None = None,
    ) -> ChatConversation:
        """Create a validated ChatConversation entity."""
        cleaned_title = " ".join(title.split())
        if not cleaned_title:
            raise DomainError("ChatConversation title cannot be empty.")
        if len(cleaned_title) > 120:
            cleaned_title = cleaned_title[:117].rstrip() + "..."

        cleaned_group = group_filter.strip() if group_filter and group_filter.strip() else None
        seen: set[str] = set()
        cleaned_doc_ids: list[str] = []
        for raw_id in document_ids_filter:
            doc_id = raw_id.strip()
            if doc_id and doc_id not in seen:
                seen.add(doc_id)
                cleaned_doc_ids.append(doc_id)

        timestamp = now or datetime.now(UTC)
        return cls(
            id=(conversation_id or str(uuid.uuid4())).strip(),
            title=cleaned_title,
            group_filter=cleaned_group,
            document_ids_filter=tuple(cleaned_doc_ids),
            created_at=timestamp,
            updated_at=timestamp,
        )
