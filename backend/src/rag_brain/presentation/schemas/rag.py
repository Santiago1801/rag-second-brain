"""HTTP request and response DTOs for document ingestion, indexing, and RAG chat."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from rag_brain.application.use_cases.chat import AskRagResult, ConversationDetail
from rag_brain.application.use_cases.ingestion import (
    ImportDocumentResult,
    IndexDocumentResult,
    ReindexAllResult,
    ReindexDocumentItem,
)
from rag_brain.domain.entities.chat import ChatCitation, ChatConversation, ChatMessage
from rag_brain.presentation.schemas.notes import NoteResponse


class IndexDocumentResponse(BaseModel):
    """Response payload after indexing a single document."""

    document_id: str
    chunks_indexed: int
    embedding_model: str
    embedding_dimensions: int

    @classmethod
    def from_domain(cls, result: IndexDocumentResult) -> IndexDocumentResponse:
        return cls(
            document_id=result.document_id,
            chunks_indexed=result.chunks_indexed,
            embedding_model=result.embedding_model,
            embedding_dimensions=result.embedding_dimensions,
        )


class ImportDocumentResponse(BaseModel):
    """Response payload after importing an external file."""

    document: NoteResponse
    chunks_indexed: int
    embedding_model: str | None = None
    embedding_dimensions: int | None = None
    indexing_warning: str | None = None

    @classmethod
    def from_domain(cls, result: ImportDocumentResult) -> ImportDocumentResponse:
        return cls(
            document=NoteResponse.from_domain(result.document),
            chunks_indexed=result.chunks_indexed,
            embedding_model=result.embedding_model,
            embedding_dimensions=result.embedding_dimensions,
            indexing_warning=result.indexing_warning,
        )


class ReindexDocumentItemResponse(BaseModel):
    """Per-document outcome inside a full reindex response."""

    document_id: str
    title: str
    status: str
    chunks_indexed: int
    error: str | None = None

    @classmethod
    def from_domain(cls, item: ReindexDocumentItem) -> ReindexDocumentItemResponse:
        return cls(
            document_id=item.document_id,
            title=item.title,
            status=item.status,
            chunks_indexed=item.chunks_indexed,
            error=item.error,
        )


class ReindexAllResponse(BaseModel):
    """Aggregate summary returned after reindexing all stored documents."""

    total_documents: int
    indexed_documents: int
    failed_documents: int
    total_chunks: int
    embedding_model: str
    embedding_dimensions: int
    results: list[ReindexDocumentItemResponse]

    @classmethod
    def from_domain(cls, result: ReindexAllResult) -> ReindexAllResponse:
        return cls(
            total_documents=result.total_documents,
            indexed_documents=result.indexed_documents,
            failed_documents=result.failed_documents,
            total_chunks=result.total_chunks,
            embedding_model=result.embedding_model,
            embedding_dimensions=result.embedding_dimensions,
            results=[ReindexDocumentItemResponse.from_domain(item) for item in result.results],
        )


class AskRagRequest(BaseModel):
    """Payload to ask a grounded RAG question over all or scoped documents."""

    question: str = Field(..., min_length=1, max_length=4000)
    conversation_id: str | None = None
    group_name: str | None = Field(default=None, max_length=120)
    document_ids: list[str] | None = None
    top_k: int = Field(default=12, ge=1, le=20)


class CitationResponse(BaseModel):
    """Verifiable citation pointing back to a source document and excerpt."""

    document_id: str
    document_title: str
    file_path: str
    section_title: str
    excerpt: str
    score: float

    @classmethod
    def from_domain(cls, citation: ChatCitation) -> CitationResponse:
        return cls(
            document_id=citation.document_id,
            document_title=citation.document_title,
            file_path=citation.file_path,
            section_title=citation.section_title,
            excerpt=citation.excerpt,
            score=citation.score,
        )


class ChatMessageResponse(BaseModel):
    """Serialized user or assistant message."""

    id: str
    conversation_id: str
    role: str
    content: str
    citations: list[CitationResponse]
    created_at: datetime

    @classmethod
    def from_domain(cls, message: ChatMessage) -> ChatMessageResponse:
        return cls(
            id=message.id,
            conversation_id=message.conversation_id,
            role=message.role.value,
            content=message.content,
            citations=[CitationResponse.from_domain(c) for c in message.citations],
            created_at=message.created_at,
        )


class ConversationSummaryResponse(BaseModel):
    """Serialized RAG conversation metadata."""

    id: str
    title: str
    group_filter: str | None
    document_ids_filter: list[str]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(cls, conversation: ChatConversation) -> ConversationSummaryResponse:
        return cls(
            id=conversation.id,
            title=conversation.title,
            group_filter=conversation.group_filter,
            document_ids_filter=list(conversation.document_ids_filter),
            created_at=conversation.created_at,
            updated_at=conversation.updated_at,
        )


class ConversationDetailResponse(BaseModel):
    """Conversation summary paired with its chronological messages."""

    conversation: ConversationSummaryResponse
    messages: list[ChatMessageResponse]

    @classmethod
    def from_domain(cls, detail: ConversationDetail) -> ConversationDetailResponse:
        return cls(
            conversation=ConversationSummaryResponse.from_domain(detail.conversation),
            messages=[ChatMessageResponse.from_domain(m) for m in detail.messages],
        )


class AskRagResponse(BaseModel):
    """Response returned after executing a RAG chat turn."""

    conversation: ConversationSummaryResponse
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse

    @classmethod
    def from_domain(cls, result: AskRagResult) -> AskRagResponse:
        return cls(
            conversation=ConversationSummaryResponse.from_domain(result.conversation),
            user_message=ChatMessageResponse.from_domain(result.user_message),
            assistant_message=ChatMessageResponse.from_domain(result.assistant_message),
        )
