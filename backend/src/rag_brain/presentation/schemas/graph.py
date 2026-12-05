"""Pydantic v2 HTTP schemas for the Hybrid Knowledge Graph API."""

from __future__ import annotations

from pydantic import BaseModel

from rag_brain.domain.entities.graph import (
    EdgeKind,
    GraphEdge,
    GraphNode,
    GraphRebuildResult,
    KnowledgeGraph,
)


class GraphNodeResponse(BaseModel):
    """Serialized knowledge graph node for Canvas visualization and inspector."""

    id: str
    title: str
    slug: str
    group_name: str
    tags: list[str]
    source_type: str
    indexing_status: str
    connection_count: int
    excerpt: str
    file_path: str

    @classmethod
    def from_domain(cls, node: GraphNode) -> GraphNodeResponse:
        return cls(
            id=node.id,
            title=node.title,
            slug=node.slug,
            group_name=node.group_name,
            tags=list(node.tags),
            source_type=node.source_type,
            indexing_status=node.indexing_status,
            connection_count=node.connection_count,
            excerpt=node.excerpt,
            file_path=node.file_path,
        )


class GraphEdgeResponse(BaseModel):
    """Serialized explicit or semantic edge connecting two document nodes."""

    source_id: str
    target_id: str
    kind: EdgeKind
    weight: float
    label: str
    is_semantic: bool

    @classmethod
    def from_domain(cls, edge: GraphEdge) -> GraphEdgeResponse:
        return cls(
            source_id=edge.source_id,
            target_id=edge.target_id,
            kind=edge.kind,
            weight=edge.weight,
            label=edge.label,
            is_semantic=edge.is_semantic,
        )


class KnowledgeGraphResponse(BaseModel):
    """Filtered hybrid knowledge graph payload returned by GET /api/v1/graph."""

    nodes: list[GraphNodeResponse]
    edges: list[GraphEdgeResponse]
    groups: list[str]
    tags: list[str]
    semantic_threshold: float
    total_explicit_edges: int
    total_semantic_edges: int

    @classmethod
    def from_domain(cls, graph: KnowledgeGraph) -> KnowledgeGraphResponse:
        return cls(
            nodes=[GraphNodeResponse.from_domain(node) for node in graph.nodes],
            edges=[GraphEdgeResponse.from_domain(edge) for edge in graph.edges],
            groups=list(graph.groups),
            tags=list(graph.tags),
            semantic_threshold=graph.semantic_threshold,
            total_explicit_edges=graph.total_explicit_edges,
            total_semantic_edges=graph.total_semantic_edges,
        )


class RebuildGraphResponse(BaseModel):
    """Summary returned after recomputing the cached semantic similarity edges."""

    documents_with_vectors: int
    semantic_edges_cached: int
    cache_floor: float

    @classmethod
    def from_domain(cls, result: GraphRebuildResult) -> RebuildGraphResponse:
        return cls(
            documents_with_vectors=result.documents_with_vectors,
            semantic_edges_cached=result.semantic_edges_cached,
            cache_floor=result.cache_floor,
        )
