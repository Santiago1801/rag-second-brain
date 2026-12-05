"""Pure stdlib functions for computing document centroids and assembling the knowledge graph."""

from __future__ import annotations

import math
import re
import unicodedata
from collections import defaultdict
from collections.abc import Sequence

from rag_brain.domain.entities.graph import (
    DocumentVectorProfile,
    EdgeKind,
    GraphEdge,
    GraphNode,
    KnowledgeGraph,
)
from rag_brain.domain.entities.note import Note, slugify_title
from rag_brain.domain.services.markdown_frontmatter import extract_wikilinks

_ZERO_NORM_EPSILON = 1e-12
_WHITESPACE_RE = re.compile(r"\s+")
_FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
_MARKDOWN_HEADING_RE = re.compile(r"^#{1,6}\s*", re.MULTILINE)


def _fold_lookup_key(value: str) -> str:
    """Normalize a title or wikilink target by removing accents, extra spaces, and case."""
    decomposed = unicodedata.normalize("NFKD", value)
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return _WHITESPACE_RE.sub(" ", without_accents).strip().casefold()


def _build_excerpt(content: str, max_length: int = 200) -> str:
    """Produce a clean single-line excerpt from Markdown note content."""
    without_code = _FENCED_CODE_RE.sub(" ", content)
    without_headings = _MARKDOWN_HEADING_RE.sub("", without_code)
    compact = _WHITESPACE_RE.sub(" ", without_headings).strip()
    if len(compact) <= max_length:
        return compact
    return compact[: max_length - 3].rstrip() + "..."


def compute_document_centroid(chunk_embeddings: Sequence[Sequence[float]]) -> tuple[float, ...]:
    """Average chunk embeddings element-wise and L2-normalize to unit length.

    Returns an empty tuple when no non-empty vectors exist or the resulting norm is zero.
    """
    non_empty = [vec for vec in chunk_embeddings if len(vec) > 0]
    if not non_empty:
        return ()

    dimensions = len(non_empty[0])
    compatible = [vec for vec in non_empty if len(vec) == dimensions]
    if not compatible:
        return ()

    count = float(len(compatible))
    mean_vector = [
        sum(float(vec[dim]) for vec in compatible) / count for dim in range(dimensions)
    ]
    norm = math.sqrt(sum(val * val for val in mean_vector))
    if norm <= _ZERO_NORM_EPSILON:
        return ()

    return tuple(val / norm for val in mean_vector)


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Compute cosine similarity between two numeric vectors clamped to [-1.0, 1.0]."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0

    dot = 0.0
    norm_a_sq = 0.0
    norm_b_sq = 0.0
    for a_val, b_val in zip(vec_a, vec_b, strict=True):
        a_f = float(a_val)
        b_f = float(b_val)
        dot += a_f * b_f
        norm_a_sq += a_f * a_f
        norm_b_sq += b_f * b_f

    norm_a = math.sqrt(norm_a_sq)
    norm_b = math.sqrt(norm_b_sq)
    if norm_a <= _ZERO_NORM_EPSILON or norm_b <= _ZERO_NORM_EPSILON:
        return 0.0

    similarity = dot / (norm_a * norm_b)
    return max(-1.0, min(1.0, similarity))


def _resolve_wikilink_target(
    raw_target: str,
    title_index: dict[str, str],
    slug_index: dict[str, str],
) -> str | None:
    cleaned = raw_target.strip()
    if not cleaned:
        return None

    candidates = [cleaned]
    if cleaned.casefold().endswith(".md"):
        candidates.append(cleaned[:-3].strip())

    for candidate in candidates:
        if not candidate:
            continue
        folded = _fold_lookup_key(candidate)
        if folded in title_index:
            return title_index[folded]
        lowered_slug = candidate.casefold()
        if lowered_slug in slug_index:
            return slug_index[lowered_slug]
        slugified = slugify_title(candidate)
        if slugified in slug_index:
            return slug_index[slugified]

    return None


def build_explicit_edges(
    documents: Sequence[Note],
    *,
    include_tag_edges: bool = True,
    include_group_edges: bool = False,
) -> list[GraphEdge]:
    """Build explicit graph edges from [[wikilinks]], shared tags, and optional same-group links."""
    edges: list[GraphEdge] = []
    seen_keys: set[tuple[str, str, EdgeKind]] = set()

    title_index: dict[str, str] = {}
    slug_index: dict[str, str] = {}
    for doc in documents:
        folded_title = _fold_lookup_key(doc.title)
        if folded_title and folded_title not in title_index:
            title_index[folded_title] = doc.id
        lowered_slug = doc.slug.strip().casefold()
        if lowered_slug and lowered_slug not in slug_index:
            slug_index[lowered_slug] = doc.id

    # 1. Wikilink edges
    for doc in documents:
        for raw_target in extract_wikilinks(doc.content):
            target_id = _resolve_wikilink_target(raw_target, title_index, slug_index)
            if target_id is None or target_id == doc.id:
                continue
            pair_a, pair_b = (doc.id, target_id) if doc.id < target_id else (target_id, doc.id)
            dedup_key = (pair_a, pair_b, EdgeKind.WIKILINK)
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)
            edges.append(
                GraphEdge(
                    source_id=doc.id,
                    target_id=target_id,
                    kind=EdgeKind.WIKILINK,
                    weight=1.0,
                    label=f"[[{raw_target}]]",
                    is_semantic=False,
                )
            )

    # 2. Shared tag edges
    if include_tag_edges:
        normalized_doc_tags: list[dict[str, str]] = [
            {tag.casefold(): tag for tag in doc.tags if tag.strip()} for doc in documents
        ]
        for idx_a in range(len(documents)):
            tags_a = normalized_doc_tags[idx_a]
            if not tags_a:
                continue
            doc_a = documents[idx_a]
            for idx_b in range(idx_a + 1, len(documents)):
                tags_b = normalized_doc_tags[idx_b]
                if not tags_b:
                    continue
                shared_keys = sorted(tags_a.keys() & tags_b.keys())
                if not shared_keys:
                    continue
                doc_b = documents[idx_b]
                pair_a, pair_b = (
                    (doc_a.id, doc_b.id) if doc_a.id < doc_b.id else (doc_b.id, doc_a.id)
                )
                dedup_key = (pair_a, pair_b, EdgeKind.SHARED_TAG)
                if dedup_key in seen_keys:
                    continue
                seen_keys.add(dedup_key)
                union_count = len(tags_a.keys() | tags_b.keys())
                shared_labels = [tags_a[key] for key in shared_keys]
                edges.append(
                    GraphEdge(
                        source_id=pair_a,
                        target_id=pair_b,
                        kind=EdgeKind.SHARED_TAG,
                        weight=len(shared_keys) / union_count,
                        label=", ".join(f"#{tag}" for tag in shared_labels),
                        is_semantic=False,
                    )
                )

    # 3. Optional same-group edges
    if include_group_edges:
        for idx_a in range(len(documents)):
            doc_a = documents[idx_a]
            group_a = doc_a.group_name.strip()
            if not group_a:
                continue
            for idx_b in range(idx_a + 1, len(documents)):
                doc_b = documents[idx_b]
                if doc_b.group_name.strip() != group_a:
                    continue
                pair_a, pair_b = (
                    (doc_a.id, doc_b.id) if doc_a.id < doc_b.id else (doc_b.id, doc_a.id)
                )
                dedup_key = (pair_a, pair_b, EdgeKind.SAME_GROUP)
                if dedup_key in seen_keys:
                    continue
                seen_keys.add(dedup_key)
                edges.append(
                    GraphEdge(
                        source_id=pair_a,
                        target_id=pair_b,
                        kind=EdgeKind.SAME_GROUP,
                        weight=0.5,
                        label=group_a,
                        is_semantic=False,
                    )
                )

    return edges


def build_semantic_edges(
    profiles: Sequence[DocumentVectorProfile],
    *,
    threshold: float = 0.45,
    max_neighbors_per_node: int = 8,
) -> list[GraphEdge]:
    """Compute top-K semantic similarity edges between document centroid vectors."""
    if max_neighbors_per_node <= 0:
        return []

    valid_profiles = [profile for profile in profiles if len(profile.centroid_embedding) > 0]
    if len(valid_profiles) < 2:
        return []

    neighbors_by_node: dict[str, list[tuple[float, str]]] = defaultdict(list)
    for idx_a in range(len(valid_profiles)):
        prof_a = valid_profiles[idx_a]
        for idx_b in range(idx_a + 1, len(valid_profiles)):
            prof_b = valid_profiles[idx_b]
            if prof_a.document_id == prof_b.document_id:
                continue
            similarity = cosine_similarity(prof_a.centroid_embedding, prof_b.centroid_embedding)
            if similarity >= threshold:
                neighbors_by_node[prof_a.document_id].append((similarity, prof_b.document_id))
                neighbors_by_node[prof_b.document_id].append((similarity, prof_a.document_id))

    retained_pairs: dict[tuple[str, str], float] = {}
    for doc_id, candidate_neighbors in neighbors_by_node.items():
        candidate_neighbors.sort(key=lambda item: (-item[0], item[1]))
        for similarity, neighbor_id in candidate_neighbors[:max_neighbors_per_node]:
            pair = (doc_id, neighbor_id) if doc_id < neighbor_id else (neighbor_id, doc_id)
            if pair not in retained_pairs or similarity > retained_pairs[pair]:
                retained_pairs[pair] = similarity

    edges = [
        GraphEdge(
            source_id=source_id,
            target_id=target_id,
            kind=EdgeKind.SEMANTIC,
            weight=round(similarity, 4),
            label=f"{round(similarity * 100)}% similar",
            is_semantic=True,
        )
        for (source_id, target_id), similarity in retained_pairs.items()
    ]
    edges.sort(key=lambda edge: (-edge.weight, edge.source_id, edge.target_id))
    return edges


def assemble_knowledge_graph(
    documents: Sequence[Note],
    explicit_edges: Sequence[GraphEdge],
    semantic_edges: Sequence[GraphEdge],
    *,
    semantic_threshold: float = 0.72,
    group_filter: str | None = None,
    tag_filter: str | None = None,
    search_query: str | None = None,
    include_explicit: bool = True,
    include_semantic: bool = True,
) -> KnowledgeGraph:
    """Filter nodes and edges and assemble a complete KnowledgeGraph snapshot."""
    all_groups = tuple(sorted({doc.group_name for doc in documents if doc.group_name.strip()}))
    all_tags = tuple(sorted({tag for doc in documents for tag in doc.tags if tag.strip()}))

    clean_group = group_filter.strip() if group_filter else None
    clean_tag = tag_filter.strip().casefold() if tag_filter else None
    clean_search = search_query.strip().casefold() if search_query else None

    excerpts: dict[str, str] = {doc.id: _build_excerpt(doc.content) for doc in documents}

    visible_docs: list[Note] = []
    for doc in documents:
        if clean_group and doc.group_name != clean_group:
            continue
        if clean_tag and clean_tag not in {tag.casefold() for tag in doc.tags}:
            continue
        if clean_search:
            haystack = " ".join(
                [doc.title, doc.group_name, " ".join(doc.tags), excerpts[doc.id]]
            ).casefold()
            if clean_search not in haystack:
                continue
        visible_docs.append(doc)

    visible_ids = {doc.id for doc in visible_docs}

    visible_explicit = (
        [
            edge
            for edge in explicit_edges
            if edge.source_id in visible_ids
            and edge.target_id in visible_ids
            and edge.source_id != edge.target_id
        ]
        if include_explicit
        else []
    )
    visible_semantic = (
        [
            edge
            for edge in semantic_edges
            if edge.weight >= semantic_threshold
            and edge.source_id in visible_ids
            and edge.target_id in visible_ids
            and edge.source_id != edge.target_id
        ]
        if include_semantic
        else []
    )

    all_visible_edges = tuple([*visible_explicit, *visible_semantic])

    connection_counts: dict[str, int] = {doc.id: 0 for doc in visible_docs}
    for edge in all_visible_edges:
        connection_counts[edge.source_id] += 1
        connection_counts[edge.target_id] += 1

    nodes = tuple(
        GraphNode(
            id=doc.id,
            title=doc.title,
            slug=doc.slug,
            group_name=doc.group_name,
            tags=doc.tags,
            source_type=str(doc.source_type),
            indexing_status=str(doc.indexing_status),
            connection_count=connection_counts[doc.id],
            excerpt=excerpts[doc.id],
            file_path=doc.file_path,
        )
        for doc in visible_docs
    )

    return KnowledgeGraph(
        nodes=nodes,
        edges=all_visible_edges,
        groups=all_groups,
        tags=all_tags,
        semantic_threshold=semantic_threshold,
        total_explicit_edges=len(visible_explicit),
        total_semantic_edges=len(visible_semantic),
    )
