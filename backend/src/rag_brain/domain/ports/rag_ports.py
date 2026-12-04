"""Segregated domain ports for document ingestion, hybrid search, and RAG chat (ISP)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from rag_brain.domain.entities.chat import ChatConversation, ChatMessage
from rag_brain.domain.entities.chunk import DocumentChunk, SearchHit


class DocumentParserPort(Protocol):
    """Port for extracting plain or Markdown text from uploaded document bytes."""

    def supported_extensions(self) -> frozenset[str]:
        """Return lowercase dotted extensions supported by this parser (e.g. '.pdf')."""
        ...

    def extract_text(self, filename: str, raw_bytes: bytes) -> str:
        """Extract clean UTF-8 text from raw file bytes."""
        ...


class ImportedFileStoragePort(Protocol):
    """Filesystem contract for storing and removing raw imported documents."""

    def save_import(self, document_id: str, filename: str, raw_bytes: bytes) -> str:
        """Persist raw bytes under `imports/` and return the POSIX relative path."""
        ...

    def delete_import(self, relative_path: str) -> None:
        """Delete a previously imported file if it exists."""
        ...


class ChunkRepositoryPort(Protocol):
    """Persistence contract for document chunks and their vector embeddings."""

    def replace_document_chunks(
        self,
        document_id: str,
        chunks: Sequence[DocumentChunk],
    ) -> int:
        """Atomically replace all chunks for a document and return the number stored."""
        ...

    def delete_document_chunks(self, document_id: str) -> None:
        """Remove all chunks associated with a single document."""
        ...

    def delete_all_chunks(self) -> int:
        """Remove all chunks across all documents and return count deleted."""
        ...

    def get_active_embedding_metadata(self) -> tuple[str, int] | None:
        """Return `(embedding_model, embedding_dimensions)` of existing chunks, or None."""
        ...


class HybridSearchPort(Protocol):
    """Retrieval contract combining dense vector similarity and full-text lexical search."""

    def search_vector(
        self,
        query_embedding: Sequence[float],
        *,
        top_k: int,
        group_name: str | None = None,
        document_ids: Sequence[str] | None = None,
    ) -> list[SearchHit]:
        """Return top-K chunks ranked by cosine similarity."""
        ...

    def search_lexical(
        self,
        query_text: str,
        *,
        top_k: int,
        group_name: str | None = None,
        document_ids: Sequence[str] | None = None,
    ) -> list[SearchHit]:
        """Return top-K chunks ranked by PostgreSQL full-text search relevance."""
        ...


class ChatRepositoryPort(Protocol):
    """Persistence contract for RAG chat conversations and message history."""

    def create_conversation(self, conversation: ChatConversation) -> ChatConversation:
        """Insert a new conversation record."""
        ...

    def update_conversation(self, conversation: ChatConversation) -> ChatConversation:
        """Update conversation metadata such as updated_at or title."""
        ...

    def get_conversation(self, conversation_id: str) -> ChatConversation | None:
        """Fetch a conversation by ID, or None if not found."""
        ...

    def list_conversations(self) -> list[ChatConversation]:
        """List all conversations ordered by most recently updated."""
        ...

    def add_message(self, message: ChatMessage) -> ChatMessage:
        """Persist a single user or assistant message."""
        ...

    def list_messages(self, conversation_id: str) -> list[ChatMessage]:
        """Return ordered messages for a conversation."""
        ...

    def delete_conversation(self, conversation_id: str) -> bool:
        """Delete a conversation and its messages, returning True if it existed."""
        ...
