"""Unit tests for pure Reciprocal Rank Fusion (RRF) hybrid search merging."""

from __future__ import annotations

import pytest

from rag_brain.domain.entities.chunk import SearchHit
from rag_brain.domain.exceptions import DomainError
from rag_brain.domain.services.hybrid_fusion import fuse_hybrid_results


def _hit(chunk_id: str, score: float, *, title: str = "Doc") -> SearchHit:
    return SearchHit(
        chunk_id=chunk_id,
        document_id=f"doc-{chunk_id}",
        document_title=title,
        group_name="Engineering",
        file_path=f"notes/{chunk_id}.md",
        section_title="Overview",
        content=f"Content for {chunk_id}",
        score=score,
    )


def test_rrf_boosts_chunk_present_in_both_vector_and_lexical_results() -> None:
    vector_hits = [
        _hit("c-vec-only", 0.95),
        _hit("c-both", 0.88),
        _hit("c-vec-low", 0.70),
    ]
    lexical_hits = [
        _hit("c-lex-only", 0.99),
        _hit("c-both", 0.65),
    ]

    fused = fuse_hybrid_results(vector_hits, lexical_hits, rrf_k=60, top_k=6)

    assert [item.chunk_id for item in fused] == [
        "c-both",
        "c-vec-only",
        "c-lex-only",
        "c-vec-low",
    ]
    assert fused[0].score == pytest.approx((1 / 62) + (1 / 62))
    assert fused[0].vector_score == pytest.approx(0.88)
    assert fused[0].lexical_score == pytest.approx(0.65)

    assert fused[1].vector_score == pytest.approx(0.95)
    assert fused[1].lexical_score is None

    assert fused[2].vector_score is None
    assert fused[2].lexical_score == pytest.approx(0.99)


def test_rrf_deduplicates_within_each_list_and_respects_top_k() -> None:
    vector_hits = [
        _hit("c1", 0.9),
        _hit("c1", 0.85),  # duplicate should be ignored
        _hit("c2", 0.8),
        _hit("c3", 0.7),
    ]
    lexical_hits = [
        _hit("c4", 0.5),
        _hit("c2", 0.4),
    ]

    fused = fuse_hybrid_results(vector_hits, lexical_hits, rrf_k=60, top_k=2)

    assert len(fused) == 2
    assert fused[0].chunk_id == "c2"  # appears in both lists
    assert fused[1].chunk_id == "c1"  # rank 1 in vector, deduplicated cleanly
    assert fused[1].score == pytest.approx(1 / 61)


def test_rrf_handles_empty_inputs_and_validates_params() -> None:
    assert fuse_hybrid_results([], [], top_k=5) == []
    assert fuse_hybrid_results([_hit("c1", 0.9)], [], top_k=0) == []

    with pytest.raises(DomainError):
        fuse_hybrid_results([], [], rrf_k=0)
    with pytest.raises(DomainError):
        fuse_hybrid_results([], [], top_k=-1)
