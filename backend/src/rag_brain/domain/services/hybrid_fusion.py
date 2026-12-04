"""Pure Reciprocal Rank Fusion (RRF) for combining vector and lexical hits."""

from __future__ import annotations

from collections.abc import Sequence

from rag_brain.domain.entities.chunk import RetrievedChunk, SearchHit
from rag_brain.domain.exceptions import DomainError


def fuse_hybrid_results(
    vector_hits: Sequence[SearchHit],
    lexical_hits: Sequence[SearchHit],
    *,
    rrf_k: int = 60,
    top_k: int = 6,
) -> list[RetrievedChunk]:
    """Fuse vector and lexical SearchHit sequences using Reciprocal Rank Fusion.

    Each hit contributes `1 / (rrf_k + rank)` (1-based rank) to its chunk's combined
    score. Chunks appearing in both lists naturally receive a strong rank boost while
    remaining insensitive to differing raw score scales between cosine similarity and
    PostgreSQL `ts_rank_cd`.
    """
    if rrf_k <= 0:
        raise DomainError("rrf_k must be positive.")
    if top_k < 0:
        raise DomainError("top_k cannot be negative.")
    if top_k == 0:
        return []

    hits_by_id: dict[str, SearchHit] = {}
    rrf_scores: dict[str, float] = {}
    vector_scores: dict[str, float] = {}
    lexical_scores: dict[str, float] = {}

    seen_vector: set[str] = set()
    vec_rank = 0
    for hit in vector_hits:
        if hit.chunk_id in seen_vector:
            continue
        seen_vector.add(hit.chunk_id)
        vec_rank += 1
        hits_by_id.setdefault(hit.chunk_id, hit)
        rrf_scores[hit.chunk_id] = rrf_scores.get(hit.chunk_id, 0.0) + (1.0 / (rrf_k + vec_rank))
        vector_scores[hit.chunk_id] = float(hit.score)

    seen_lexical: set[str] = set()
    lex_rank = 0
    for hit in lexical_hits:
        if hit.chunk_id in seen_lexical:
            continue
        seen_lexical.add(hit.chunk_id)
        lex_rank += 1
        hits_by_id.setdefault(hit.chunk_id, hit)
        rrf_scores[hit.chunk_id] = rrf_scores.get(hit.chunk_id, 0.0) + (1.0 / (rrf_k + lex_rank))
        lexical_scores[hit.chunk_id] = float(hit.score)

    ranked_ids = sorted(
        hits_by_id.keys(),
        key=lambda cid: (
            -rrf_scores[cid],
            -(vector_scores.get(cid, -1.0)),
            -(lexical_scores.get(cid, -1.0)),
            cid,
        ),
    )

    fused: list[RetrievedChunk] = []
    for chunk_id in ranked_ids[:top_k]:
        hit = hits_by_id[chunk_id]
        fused.append(
            RetrievedChunk(
                chunk_id=hit.chunk_id,
                document_id=hit.document_id,
                document_title=hit.document_title,
                group_name=hit.group_name,
                file_path=hit.file_path,
                section_title=hit.section_title,
                content=hit.content,
                score=rrf_scores[chunk_id],
                vector_score=vector_scores.get(chunk_id),
                lexical_score=lexical_scores.get(chunk_id),
            )
        )

    return fused
