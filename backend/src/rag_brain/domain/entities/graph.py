"""Pure domain entities and value objects for the Hybrid Knowledge Graph."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class EdgeKind(StrEnum):
    """Classification of relationships connecting two knowledge graph nodes."""

    WIKILINK = "wikilink"
    SHARED_TAG = "shared_tag"
    SAME_GROUP = "same_group"
    SEMANTIC = "semantic"


@dataclass(frozen=True, slots=True)
class GraphNode:
    """Visual and metadata projection of a document inside the knowledge graph."""

    id: str
    title: str
    slug: str
    group_name: str
    tags: tuple[str, ...]
    source_type: str
    indexing_status: str
    connection_count: int
    excerpt: str
    file_path: str


@dataclass(frozen=True, slots=True)
class GraphEdge:
    """Weighted explicit or semantic connection between two document nodes."""

    source_id: str
    target_id: str
    kind: EdgeKind
    weight: float
    label: str
    is_semantic: bool


@dataclass(frozen=True, slots=True)
class DocumentVectorProfile:
    """Normalized document-level centroid embedding computed from chunk vectors."""

    document_id: str
    centroid_embedding: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class KnowledgeGraph:
    """Complete filtered hybrid knowledge graph ready for visualization."""

    nodes: tuple[GraphNode, ...]
    edges: tuple[GraphEdge, ...]
    groups: tuple[str, ...]
    tags: tuple[str, ...]
    semantic_threshold: float
    total_explicit_edges: int
    total_semantic_edges: int


@dataclass(frozen=True, slots=True)
class GraphRebuildResult:
    """Summary returned after rebuilding the semantic similarity edge cache."""

    documents_with_vectors: int
    semantic_edges_cached: int
    cache_floor: float
