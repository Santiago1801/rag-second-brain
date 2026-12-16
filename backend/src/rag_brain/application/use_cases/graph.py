"""Application use cases for the Hybrid Knowledge Graph ("Neural Network View")."""

from __future__ import annotations

from dataclasses import replace

from rag_brain.domain.entities.graph import (
    DocumentVectorProfile,
    GraphEdge,
    GraphRebuildResult,
    KnowledgeGraph,
)
from rag_brain.domain.entities.note import IndexingStatus
from rag_brain.domain.ports.graph_ports import DocumentVectorReadPort, SemanticEdgeCachePort
from rag_brain.domain.ports.group_port import GroupRepositoryPort
from rag_brain.domain.ports.note_ports import NoteRepositoryPort
from rag_brain.domain.services.graph_builder import (
    assemble_knowledge_graph,
    build_explicit_edges,
    build_semantic_edges,
    compute_document_centroid,
)

DEFAULT_SEMANTIC_CACHE_FLOOR = 0.45
DEFAULT_MAX_NEIGHBORS_PER_NODE = 8


class RebuildSemanticGraphCacheUseCase:
    """Recompute document centroid embeddings and persist cached semantic similarity edges."""

    def __init__(
        self,
        *,
        vector_read_port: DocumentVectorReadPort,
        semantic_cache_port: SemanticEdgeCachePort,
    ) -> None:
        self._vector_read_port = vector_read_port
        self._semantic_cache_port = semantic_cache_port

    def execute(
        self,
        *,
        cache_floor: float = DEFAULT_SEMANTIC_CACHE_FLOOR,
        max_neighbors_per_node: int = DEFAULT_MAX_NEIGHBORS_PER_NODE,
    ) -> GraphRebuildResult:
        """Compute L2-normalized document centroids and replace cached semantic edges."""
        embeddings_by_doc = self._vector_read_port.list_document_chunk_embeddings()

        profiles: list[DocumentVectorProfile] = []
        for document_id, chunk_vectors in sorted(embeddings_by_doc.items()):
            centroid = compute_document_centroid(chunk_vectors)
            if centroid:
                profiles.append(
                    DocumentVectorProfile(
                        document_id=document_id,
                        centroid_embedding=centroid,
                    )
                )

        semantic_edges = build_semantic_edges(
            profiles,
            threshold=cache_floor,
            max_neighbors_per_node=max_neighbors_per_node,
        )
        stored_count = self._semantic_cache_port.replace_semantic_edges(semantic_edges)

        return GraphRebuildResult(
            documents_with_vectors=len(profiles),
            semantic_edges_cached=stored_count,
            cache_floor=cache_floor,
        )


class GetKnowledgeGraphUseCase:
    """Build and filter the hybrid knowledge graph from explicit and cached semantic edges."""

    def __init__(
        self,
        *,
        note_repository: NoteRepositoryPort,
        vector_read_port: DocumentVectorReadPort,
        semantic_cache_port: SemanticEdgeCachePort,
        group_repository: GroupRepositoryPort | None = None,
    ) -> None:
        self._note_repository = note_repository
        self._vector_read_port = vector_read_port
        self._semantic_cache_port = semantic_cache_port
        self._group_repository = group_repository

    def execute(
        self,
        *,
        semantic_threshold: float = 0.72,
        group_filter: str | None = None,
        tag_filter: str | None = None,
        search_query: str | None = None,
        include_explicit: bool = True,
        include_semantic: bool = True,
        include_group_edges: bool = False,
    ) -> KnowledgeGraph:
        """Return a filtered hybrid KnowledgeGraph, lazily seeding the semantic cache if empty."""
        documents = self._note_repository.list_all()

        explicit_edges: list[GraphEdge] = (
            build_explicit_edges(
                documents,
                include_tag_edges=True,
                include_group_edges=include_group_edges,
            )
            if include_explicit
            else []
        )

        semantic_edges: list[GraphEdge] = []
        if include_semantic:
            semantic_edges = self._semantic_cache_port.list_semantic_edges(
                min_similarity=semantic_threshold
            )
            if not semantic_edges:
                indexed_count = sum(
                    1 for doc in documents if doc.indexing_status == IndexingStatus.INDEXED
                )
                if indexed_count >= 2:
                    all_cached = self._semantic_cache_port.list_semantic_edges(min_similarity=0.0)
                    if not all_cached:
                        RebuildSemanticGraphCacheUseCase(
                            vector_read_port=self._vector_read_port,
                            semantic_cache_port=self._semantic_cache_port,
                        ).execute()
                        semantic_edges = self._semantic_cache_port.list_semantic_edges(
                            min_similarity=semantic_threshold
                        )

        graph = assemble_knowledge_graph(
            documents,
            explicit_edges,
            semantic_edges,
            semantic_threshold=semantic_threshold,
            group_filter=group_filter,
            tag_filter=tag_filter,
            search_query=search_query,
            include_explicit=include_explicit,
            include_semantic=include_semantic,
        )

        if self._group_repository is None:
            return graph

        self._group_repository.ensure_default_group()
        ordered_groups: list[str] = []
        seen_lower: set[str] = set()
        for item in self._group_repository.list_all_with_counts():
            key = item.group.name.casefold()
            if key not in seen_lower:
                seen_lower.add(key)
                ordered_groups.append(item.group.name)
        for existing_group in graph.groups:
            key = existing_group.casefold()
            if key not in seen_lower:
                seen_lower.add(key)
                ordered_groups.append(existing_group)

        return replace(graph, groups=tuple(ordered_groups))
