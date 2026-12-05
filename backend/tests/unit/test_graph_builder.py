"""Unit tests for pure domain graph builder functions (centroids, similarity, edges, assembly)."""

from __future__ import annotations

import math
from datetime import UTC, datetime

import pytest

from rag_brain.domain.entities.graph import (
    DocumentVectorProfile,
    EdgeKind,
    GraphEdge,
)
from rag_brain.domain.entities.note import IndexingStatus, Note
from rag_brain.domain.services.graph_builder import (
    assemble_knowledge_graph,
    build_explicit_edges,
    build_semantic_edges,
    compute_document_centroid,
    cosine_similarity,
)

NOW = datetime(2026, 4, 15, 12, 0, tzinfo=UTC)


def _make_note(
    note_id: str,
    title: str,
    *,
    content: str = "",
    group_name: str = "General",
    tags: tuple[str, ...] = (),
    indexing_status: IndexingStatus = IndexingStatus.INDEXED,
) -> Note:
    note = Note.create(
        note_id=note_id,
        title=title,
        content=content,
        group_name=group_name,
        tags=tags,
        now=NOW,
    )
    if indexing_status != note.indexing_status:
        return Note(
            id=note.id,
            title=note.title,
            slug=note.slug,
            group_name=note.group_name,
            tags=note.tags,
            content=note.content,
            content_hash=note.content_hash,
            file_path=note.file_path,
            source_type=note.source_type,
            indexing_status=indexing_status,
            created_at=note.created_at,
            updated_at=note.updated_at,
        )
    return note


def test_compute_document_centroid_l2_normalizes_average() -> None:
    centroid = compute_document_centroid([[3.0, 0.0], [3.0, 8.0]])
    # Mean is (3.0, 4.0), norm is 5.0 -> (0.6, 0.8)
    assert len(centroid) == 2
    assert math.isclose(centroid[0], 0.6, rel_tol=1e-9)
    assert math.isclose(centroid[1], 0.8, rel_tol=1e-9)
    norm = math.sqrt(sum(v * v for v in centroid))
    assert math.isclose(norm, 1.0, rel_tol=1e-9)


def test_compute_document_centroid_handles_empty_and_zero_norm() -> None:
    assert compute_document_centroid([]) == ()
    assert compute_document_centroid([[], []]) == ()
    assert compute_document_centroid([[0.0, 0.0, 0.0]]) == ()
    assert compute_document_centroid([[1.0, 0.0], [-1.0, 0.0]]) == ()


def test_cosine_similarity_handles_normal_and_edge_cases() -> None:
    assert math.isclose(cosine_similarity([1.0, 0.0], [1.0, 0.0]), 1.0)
    assert math.isclose(cosine_similarity([1.0, 0.0], [-1.0, 0.0]), -1.0)
    assert math.isclose(cosine_similarity([1.0, 0.0], [0.0, 1.0]), 0.0)
    assert cosine_similarity([], [1.0, 0.0]) == 0.0
    assert cosine_similarity([1.0, 0.0], [1.0]) == 0.0
    assert cosine_similarity([0.0, 0.0], [1.0, 0.0]) == 0.0


def test_build_explicit_edges_resolves_wikilinks_by_title_accent_slug_and_alias() -> None:
    note_a = _make_note(
        "doc-a",
        "Árboles Binarios",
        content=(
            "Ver [[Grafos Dirigidos|DAGs]], [[busqueda-en-anchura]], "
            "[[Árboles Binarios]] y ```\n[[Nota En Codigo]]\n```"
        ),
        group_name="Algoritmos",
    )
    note_b = _make_note(
        "doc-b",
        "Grafos Dirigidos",
        content="Relacionado con [[arboles binarios]] para recorridos.",
        group_name="Algoritmos",
    )
    note_c = _make_note(
        "doc-c",
        "Búsqueda en Anchura",
        content="Algoritmo BFS.",
        group_name="Algoritmos",
    )
    note_code = _make_note(
        "doc-code",
        "Nota En Codigo",
        content="No debería enlazarse desde bloque de código.",
        group_name="Otros",
    )

    edges = build_explicit_edges(
        [note_a, note_b, note_c, note_code],
        include_tag_edges=False,
        include_group_edges=False,
    )

    assert len(edges) == 2
    pairs = {tuple(sorted((edge.source_id, edge.target_id))) for edge in edges}
    assert pairs == {("doc-a", "doc-b"), ("doc-a", "doc-c")}
    for edge in edges:
        assert edge.kind == EdgeKind.WIKILINK
        assert edge.weight == 1.0
        assert edge.is_semantic is False


def test_build_explicit_edges_shared_tags_and_optional_group_edges() -> None:
    note_a = _make_note("doc-a", "Note A", group_name="Backend", tags=("python", "sql"))
    note_b = _make_note("doc-b", "Note B", group_name="Backend", tags=("python", "fastapi"))
    note_c = _make_note("doc-c", "Note C", group_name="Frontend", tags=("react",))

    edges_default = build_explicit_edges([note_a, note_b, note_c])
    assert len(edges_default) == 1
    tag_edge = edges_default[0]
    assert tag_edge.kind == EdgeKind.SHARED_TAG
    assert tag_edge.weight == pytest.approx(1 / 3)
    assert tag_edge.label == "#python"
    assert tag_edge.is_semantic is False

    edges_with_groups = build_explicit_edges(
        [note_a, note_b, note_c],
        include_tag_edges=True,
        include_group_edges=True,
    )
    kinds = {edge.kind for edge in edges_with_groups}
    assert kinds == {EdgeKind.SHARED_TAG, EdgeKind.SAME_GROUP}
    group_edge = next(e for e in edges_with_groups if e.kind == EdgeKind.SAME_GROUP)
    assert group_edge.weight == 0.5
    assert group_edge.label == "Backend"
    assert group_edge.is_semantic is False


def test_build_semantic_edges_respects_threshold_and_neighbor_cap() -> None:
    profiles = [
        DocumentVectorProfile("doc-a", (1.0, 0.0)),
        DocumentVectorProfile("doc-b", (0.98, 0.199)),
        DocumentVectorProfile("doc-c", (0.85, 0.5268)),
        DocumentVectorProfile("doc-d", (0.60, 0.80)),
        DocumentVectorProfile("doc-e", (0.0, 1.0)),
    ]

    edges = build_semantic_edges(profiles, threshold=0.55, max_neighbors_per_node=1)

    # Pairs are deduplicated unordered pairs; each edge has semantic metadata
    assert edges
    seen_pairs: set[tuple[str, str]] = set()
    for edge in edges:
        assert edge.kind == EdgeKind.SEMANTIC
        assert edge.is_semantic is True
        assert edge.weight >= 0.55
        assert edge.label.endswith("% similar")
        pair = tuple(sorted((edge.source_id, edge.target_id)))
        assert pair not in seen_pairs
        seen_pairs.add(pair)

    # doc-a and doc-e are orthogonal (similarity 0.0) -> never connected
    assert ("doc-a", "doc-e") not in seen_pairs
    # Strongest neighbor of doc-a is doc-b (~0.98)
    assert ("doc-a", "doc-b") in seen_pairs


def test_assemble_knowledge_graph_filters_nodes_prunes_dangling_edges_and_counts_connections() -> (
    None
):
    doc_a = _make_note(
        "doc-a",
        "PostgreSQL Indexing",
        content="B-Tree and HNSW vector indexes.",
        group_name="Databases",
        tags=("postgres", "vectors"),
    )
    doc_b = _make_note(
        "doc-b",
        "pgvector Tuning",
        content="Cosine distance and HNSW parameters.",
        group_name="Databases",
        tags=("postgres",),
    )
    doc_c = _make_note(
        "doc-c",
        "React Hooks",
        content="State management in frontend components.",
        group_name="Frontend",
        tags=("react",),
    )

    explicit_edges = [
        GraphEdge("doc-a", "doc-b", EdgeKind.WIKILINK, 1.0, "[[pgvector Tuning]]", False),
        GraphEdge("doc-a", "doc-c", EdgeKind.WIKILINK, 1.0, "[[React Hooks]]", False),
    ]
    semantic_edges = [
        GraphEdge("doc-a", "doc-b", EdgeKind.SEMANTIC, 0.88, "88% similar", True),
        GraphEdge("doc-b", "doc-c", EdgeKind.SEMANTIC, 0.52, "52% similar", True),
    ]

    graph = assemble_knowledge_graph(
        [doc_a, doc_b, doc_c],
        explicit_edges,
        semantic_edges,
        semantic_threshold=0.72,
        group_filter="Databases",
    )

    # Filter dropdown metadata preserves all groups and tags from full dataset
    assert graph.groups == ("Databases", "Frontend")
    assert graph.tags == ("postgres", "react", "vectors")

    # Only Databases nodes remain; edges pointing to doc-c are pruned
    assert {node.id for node in graph.nodes} == {"doc-a", "doc-b"}
    assert graph.total_explicit_edges == 1
    assert graph.total_semantic_edges == 1
    assert len(graph.edges) == 2

    node_by_id = {node.id: node for node in graph.nodes}
    assert node_by_id["doc-a"].connection_count == 2
    assert node_by_id["doc-b"].connection_count == 2

    # Search query matches excerpt and filters further
    search_graph = assemble_knowledge_graph(
        [doc_a, doc_b, doc_c],
        explicit_edges,
        semantic_edges,
        semantic_threshold=0.72,
        search_query="cosine distance",
    )
    assert [node.id for node in search_graph.nodes] == ["doc-b"]
    assert search_graph.edges == ()
    assert search_graph.nodes[0].connection_count == 0
