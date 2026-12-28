"""Pure domain entities for document chunks and hybrid search results."""

from __future__ import annotations

from dataclasses import dataclass

from rag_brain.domain.exceptions import DomainError


@dataclass(frozen=True, slots=True)
class ChunkDraft:
    """Unembedded chunk produced by pure structural document splitting."""

    chunk_index: int
    section_title: str
    content: str
    token_estimate: int

    def __post_init__(self) -> None:
        if self.chunk_index < 0:
            raise DomainError("chunk_index must be non-negative.")
        if not self.content.strip():
            raise DomainError("ChunkDraft content cannot be empty.")
        if self.token_estimate <= 0:
            raise DomainError("token_estimate must be positive.")

    @property
    def text_to_embed(self) -> str:
        """Content under its headings: a table or list alone rarely says what it is about."""
        return f"{self.section_title}\n\n{self.content}" if self.section_title else self.content


@dataclass(frozen=True, slots=True)
class DocumentChunk:
    """Persisted chunk with its vector embedding and embedding model provenance."""

    id: str
    document_id: str
    chunk_index: int
    section_title: str
    content: str
    token_estimate: int
    embedding_model: str
    embedding_dimensions: int
    embedding: tuple[float, ...]

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise DomainError("DocumentChunk id cannot be empty.")
        if not self.document_id.strip():
            raise DomainError("DocumentChunk document_id cannot be empty.")
        if self.chunk_index < 0:
            raise DomainError("DocumentChunk chunk_index must be non-negative.")
        if not self.content.strip():
            raise DomainError("DocumentChunk content cannot be empty.")
        if self.token_estimate <= 0:
            raise DomainError("DocumentChunk token_estimate must be positive.")
        if not self.embedding_model.strip():
            raise DomainError("DocumentChunk embedding_model cannot be empty.")
        if self.embedding_dimensions <= 0:
            raise DomainError("DocumentChunk embedding_dimensions must be positive.")
        if len(self.embedding) != self.embedding_dimensions:
            raise DomainError(
                f"DocumentChunk embedding length ({len(self.embedding)}) does not match "
                f"embedding_dimensions ({self.embedding_dimensions})."
            )


@dataclass(frozen=True, slots=True)
class SearchHit:
    """Single ranked hit from either vector (pgvector) or lexical (tsvector) search."""

    chunk_id: str
    document_id: str
    document_title: str
    group_name: str
    file_path: str
    section_title: str
    content: str
    score: float


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """Fused chunk returned by Reciprocal Rank Fusion (RRF) for RAG context."""

    chunk_id: str
    document_id: str
    document_title: str
    group_name: str
    file_path: str
    section_title: str
    content: str
    score: float
    vector_score: float | None
    lexical_score: float | None
