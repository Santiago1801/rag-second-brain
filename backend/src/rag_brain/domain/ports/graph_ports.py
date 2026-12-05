"""Segregated domain ports for reading document embeddings and caching semantic graph edges."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from rag_brain.domain.entities.graph import GraphEdge


class DocumentVectorReadPort(Protocol):
    """Read-only port returning persisted chunk embeddings grouped by document_id."""

    def list_document_chunk_embeddings(self) -> dict[str, list[tuple[float, ...]]]:
        """Return a mapping of document_id to its list of chunk embedding vectors."""


class SemanticEdgeCachePort(Protocol):
    """Persistence contract for the precomputed semantic similarity edge cache."""

    def replace_semantic_edges(self, edges: Sequence[GraphEdge]) -> int:
        """Atomically replace all cached semantic edges and return the stored edge count."""

    def list_semantic_edges(self, *, min_similarity: float) -> list[GraphEdge]:
        """Return cached semantic edges whose similarity weight is >= min_similarity."""
