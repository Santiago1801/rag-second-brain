"""Unit tests for pure structural Markdown and plain/PDF document chunking."""

from __future__ import annotations

import pytest

from rag_brain.domain.exceptions import DomainError
from rag_brain.domain.services.chunking import chunk_document_text, estimate_tokens


def test_chunk_empty_or_whitespace_returns_empty_list() -> None:
    assert chunk_document_text("") == []
    assert chunk_document_text("   \n\t\n  ") == []
    assert chunk_document_text("   \n  ", is_markdown=False) == []


def test_chunk_invalid_parameters_raise_domain_error() -> None:
    with pytest.raises(DomainError):
        chunk_document_text("hello", max_chars=0)
    with pytest.raises(DomainError):
        chunk_document_text("hello", max_chars=100, overlap_chars=100)
    with pytest.raises(DomainError):
        chunk_document_text("hello", max_chars=100, overlap_chars=-1)


def test_chunk_markdown_splits_by_headings_and_preserves_fenced_code() -> None:
    markdown = (
        "# Architecture\n\n"
        "Hexagonal architecture isolates the pure domain core.\n\n"
        "## Hybrid Search\n\n"
        "We combine pgvector cosine search with PostgreSQL tsvector.\n\n"
        "```python\n"
        "# This comment inside a code fence is NOT a Markdown heading\n"
        "def rrf(rank: int) -> float:\n"
        "    return 1.0 / (60 + rank)\n"
        "```\n\n"
        "### Tuning\n\n"
        "Use rrf_k=60 for stable rank fusion.\n"
    )

    chunks = chunk_document_text(markdown, is_markdown=True, max_chars=1200, overlap_chars=100)

    assert len(chunks) == 3
    assert [c.chunk_index for c in chunks] == [0, 1, 2]
    assert chunks[0].section_title == "Architecture"
    assert "Hexagonal architecture" in chunks[0].content

    assert chunks[1].section_title == "Architecture > Hybrid Search"
    assert "# This comment inside a code fence is NOT a Markdown heading" in chunks[1].content
    assert "def rrf" in chunks[1].content

    assert chunks[2].section_title == "Architecture > Hybrid Search > Tuning"
    assert "rrf_k=60" in chunks[2].content
    assert all(c.token_estimate == estimate_tokens(c.content) for c in chunks)


def test_chunk_markdown_oversized_section_splits_with_overlap() -> None:
    para_a = "Alpha paragraph explaining vector similarity indexing in detail. " * 4
    para_b = "Beta paragraph describing full-text GIN indexes with simple config. " * 4
    para_c = "Gamma paragraph covering Reciprocal Rank Fusion deduplication. " * 4
    markdown = f"## Long Section\n\n{para_a.strip()}\n\n{para_b.strip()}\n\n{para_c.strip()}"

    chunks = chunk_document_text(markdown, is_markdown=True, max_chars=360, overlap_chars=60)

    assert len(chunks) >= 3
    assert all(c.section_title == "Long Section" for c in chunks)
    assert all(len(c.content) <= 360 for c in chunks)
    # Overlap tail from chunk 0 should appear at start of chunk 1
    assert "detail." in chunks[0].content
    assert "detail." in chunks[1].content


def test_chunk_plain_text_normalizes_blank_lines_and_splits_with_overlap() -> None:
    p1 = "First PDF page paragraph covering PostgreSQL storage internals. " * 3
    p2 = "Second PDF page paragraph explaining WAL durability guarantees. " * 3
    p3 = "Third PDF page paragraph detailing MVCC snapshot isolation rules. " * 3
    plain = f"{p1.strip()}\n\n\n\n\n{p2.strip()}\r\n\r\n\r\n{p3.strip()}"

    chunks = chunk_document_text(plain, is_markdown=False, max_chars=280, overlap_chars=50)

    assert len(chunks) >= 3
    assert all(c.section_title == "" for c in chunks)
    assert all(len(c.content) <= 280 for c in chunks)
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert "internals." in chunks[0].content
    assert "internals." in chunks[1].content
