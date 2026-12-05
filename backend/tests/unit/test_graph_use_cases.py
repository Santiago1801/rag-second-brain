"""Unit tests for Hybrid Knowledge Graph use cases, repository parsing, and HTTP routes."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime

from rag_brain.application.use_cases.graph import (
    GetKnowledgeGraphUseCase,
    RebuildSemanticGraphCacheUseCase,
)
from rag_brain.domain.entities.graph import EdgeKind, GraphEdge
from rag_brain.domain.entities.note import IndexingStatus, Note
from rag_brain.infrastructure.db.postgres_graph_repository import _parse_embedding_vector
from rag_brain.presentation.main import create_app
from rag_brain.presentation.routers.graph import (
    get_knowledge_graph,
    rebuild_semantic_graph,
)

NOW = datetime(2026, 4, 15, 14, 0, tzinfo=UTC)


def _make_note(
    note_id: str,
    title: str,
    *,
    content: str = "",
    group_name: str = "General",
    tags: tuple[str, ...] = (),
    indexing_status: IndexingStatus = IndexingStatus.INDEXED,
) -> Note:
    base = Note.create(
        note_id=note_id,
        title=title,
        content=content,
        group_name=group_name,
        tags=tags,
        now=NOW,
    )
    return Note(
        id=base.id,
        title=base.title,
        slug=base.slug,
        group_name=base.group_name,
        tags=base.tags,
        content=base.content,
        content_hash=base.content_hash,
        file_path=base.file_path,
        source_type=base.source_type,
        indexing_status=indexing_status,
        created_at=base.created_at,
        updated_at=base.updated_at,
    )


class InMemoryNoteRepo:
    def __init__(self, notes: Sequence[Note]) -> None:
        self._notes = list(notes)

    def save(self, note: Note) -> Note:
        self._notes.append(note)
        return note

    def get_by_id(self, note_id: str) -> Note | None:
        return next((n for n in self._notes if n.id == note_id), None)

    def list_all(
        self,
        *,
        group_name: str | None = None,
        tag: str | None = None,
    ) -> list[Note]:
        return list(self._notes)

    def delete(self, note_id: str) -> bool:
        return False


class FakeVectorReadPort:
    def __init__(self, vectors: dict[str, list[tuple[float, ...]]]) -> None:
        self._vectors = vectors
        self.read_calls = 0

    def list_document_chunk_embeddings(self) -> dict[str, list[tuple[float, ...]]]:
        self.read_calls += 1
        return {doc_id: list(vecs) for doc_id, vecs in self._vectors.items()}


class InMemorySemanticCachePort:
    def __init__(self, initial_edges: Sequence[GraphEdge] = ()) -> None:
        self._edges: list[GraphEdge] = list(initial_edges)
        self.replace_calls = 0

    def replace_semantic_edges(self, edges: Sequence[GraphEdge]) -> int:
        self.replace_calls += 1
        self._edges = list(edges)
        return len(self._edges)

    def list_semantic_edges(self, *, min_similarity: float) -> list[GraphEdge]:
        return [edge for edge in self._edges if edge.weight >= min_similarity]


def test_rebuild_semantic_graph_cache_computes_centroids_and_persists_edges() -> None:
    vector_port = FakeVectorReadPort(
        {
            "doc-1": [(1.0, 0.0), (0.8, 0.2)],
            "doc-2": [(0.95, 0.05)],
            "doc-3": [(0.0, 1.0)],
            "doc-zero": [(0.0, 0.0)],
        }
    )
    cache_port = InMemorySemanticCachePort()

    use_case = RebuildSemanticGraphCacheUseCase(
        vector_read_port=vector_port,
        semantic_cache_port=cache_port,
    )
    result = use_case.execute(cache_floor=0.45, max_neighbors_per_node=8)

    assert result.documents_with_vectors == 3
    assert result.semantic_edges_cached == 1
    assert result.cache_floor == 0.45
    assert cache_port.replace_calls == 1
    cached = cache_port.list_semantic_edges(min_similarity=0.45)
    assert len(cached) == 1
    assert {cached[0].source_id, cached[0].target_id} == {"doc-1", "doc-2"}
    assert cached[0].kind == EdgeKind.SEMANTIC
    assert cached[0].is_semantic is True


def test_get_knowledge_graph_lazily_builds_cache_when_empty_and_indexed_docs_exist() -> None:
    notes = [
        _make_note("doc-1", "Neural Networks", content="See [[Backpropagation]].", group_name="AI"),
        _make_note("doc-2", "Backpropagation", content="Gradient descent.", group_name="AI"),
        _make_note("doc-3", "SQL Joins", content="Relational algebra.", group_name="DB"),
    ]
    vector_port = FakeVectorReadPort(
        {
            "doc-1": [(1.0, 0.0)],
            "doc-2": [(0.9, 0.4359)],  # similarity ~0.90
            "doc-3": [(0.0, 1.0)],
        }
    )
    cache_port = InMemorySemanticCachePort()

    use_case = GetKnowledgeGraphUseCase(
        note_repository=InMemoryNoteRepo(notes),
        vector_read_port=vector_port,
        semantic_cache_port=cache_port,
    )

    graph = use_case.execute(semantic_threshold=0.72)

    assert cache_port.replace_calls == 1
    assert vector_port.read_calls == 1
    assert graph.total_explicit_edges == 1
    assert graph.total_semantic_edges == 1

    # Second call with high threshold does NOT rebuild cache again because cache is populated
    strict_graph = use_case.execute(semantic_threshold=0.99)
    assert cache_port.replace_calls == 1
    assert strict_graph.total_semantic_edges == 0
    assert strict_graph.total_explicit_edges == 1


def test_get_knowledge_graph_skips_lazy_rebuild_when_fewer_than_two_indexed() -> None:
    notes = [
        _make_note("doc-1", "Draft A", indexing_status=IndexingStatus.INDEXED),
        _make_note("doc-2", "Draft B", indexing_status=IndexingStatus.PENDING),
    ]
    vector_port = FakeVectorReadPort({"doc-1": [(1.0, 0.0)]})
    cache_port = InMemorySemanticCachePort()

    use_case = GetKnowledgeGraphUseCase(
        note_repository=InMemoryNoteRepo(notes),
        vector_read_port=vector_port,
        semantic_cache_port=cache_port,
    )

    graph = use_case.execute(semantic_threshold=0.72)

    assert cache_port.replace_calls == 0
    assert vector_port.read_calls == 0
    assert len(graph.nodes) == 2
    assert graph.total_semantic_edges == 0


def test_parse_embedding_vector_handles_list_string_and_array_like() -> None:
    class FakeNdArray:
        def tolist(self) -> list[float]:
            return [0.25, 0.75]

    assert _parse_embedding_vector([1, 2.5]) == (1.0, 2.5)
    assert _parse_embedding_vector("[0.1, -0.2, 0.3]") == (0.1, -0.2, 0.3)
    assert _parse_embedding_vector(FakeNdArray()) == (0.25, 0.75)
    assert _parse_embedding_vector(None) == ()
    assert _parse_embedding_vector("[]") == ()


def test_graph_router_endpoints_and_openapi_registration() -> None:
    notes = [
        _make_note(
            "doc-1",
            "FastAPI",
            content="Links to [[Hexagonal]].",
            group_name="Backend",
            tags=("python",),
        ),
        _make_note(
            "doc-2",
            "Hexagonal",
            content="Ports and adapters.",
            group_name="Backend",
            tags=("architecture",),
        ),
        _make_note(
            "doc-3",
            "React Canvas",
            content="Force-directed graph.",
            group_name="Frontend",
            tags=("react",),
        ),
    ]
    vector_port = FakeVectorReadPort(
        {
            "doc-1": [(1.0, 0.0)],
            "doc-2": [(0.92, 0.3919)],
            "doc-3": [(0.0, 1.0)],
        }
    )
    cache_port = InMemorySemanticCachePort()

    app = create_app()
    openapi_paths = app.openapi()["paths"]
    assert "/api/v1/graph" in openapi_paths
    assert "get" in openapi_paths["/api/v1/graph"]
    assert "/api/v1/graph/rebuild" in openapi_paths
    assert "post" in openapi_paths["/api/v1/graph/rebuild"]

    rebuild_uc = RebuildSemanticGraphCacheUseCase(
        vector_read_port=vector_port,
        semantic_cache_port=cache_port,
    )
    get_graph_uc = GetKnowledgeGraphUseCase(
        note_repository=InMemoryNoteRepo(notes),
        vector_read_port=vector_port,
        semantic_cache_port=cache_port,
    )

    rebuild_resp = rebuild_semantic_graph(use_case=rebuild_uc)
    assert rebuild_resp.model_dump() == {
        "documents_with_vectors": 3,
        "semantic_edges_cached": 1,
        "cache_floor": 0.45,
    }

    graph_resp = get_knowledge_graph(
        use_case=get_graph_uc,
        semantic_threshold=0.75,
        group="Backend",
        include_group_edges=True,
    )
    assert len(graph_resp.nodes) == 2
    assert graph_resp.total_explicit_edges == 2  # wikilink + same_group
    assert graph_resp.total_semantic_edges == 1
    assert graph_resp.groups == ["Backend", "Frontend"]
    assert graph_resp.tags == ["architecture", "python", "react"]

    filtered_search = get_knowledge_graph(
        use_case=get_graph_uc,
        semantic_threshold=0.75,
        search="force-directed",
    )
    assert [node.id for node in filtered_search.nodes] == ["doc-3"]
    assert filtered_search.edges == []
