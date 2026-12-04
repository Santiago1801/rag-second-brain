"""Unit tests for pure Note domain entity, frontmatter codec, and wikilink parser."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from rag_brain.domain.entities.note import (
    DEFAULT_GROUP_NAME,
    DocumentSourceType,
    IndexingStatus,
    Note,
    compute_content_hash,
    normalize_tags,
    slugify_title,
)
from rag_brain.domain.exceptions import InvalidNoteError
from rag_brain.domain.services.markdown_frontmatter import (
    extract_wikilinks,
    parse_frontmatter,
    render_markdown_with_frontmatter,
)


def test_note_create_rejects_empty_or_whitespace_title() -> None:
    with pytest.raises(InvalidNoteError):
        Note.create(title="")

    with pytest.raises(InvalidNoteError):
        Note.create(title="   \t\n  ")


def test_note_create_defaults_group_and_normalizes_tags() -> None:
    fixed_time = datetime(2026, 4, 13, 12, 0, tzinfo=UTC)
    note = Note.create(
        title="  Arquitectura Hexagonal  ",
        content="# Principios\n\nDominio puro.",
        group_name="   ",
        tags=[" python ", "rag", "python", "", "  ", "clean-arch"],
        note_id="12345678-1234-5678-1234-567812345678",
        now=fixed_time,
    )

    assert note.title == "Arquitectura Hexagonal"
    assert note.slug == "arquitectura-hexagonal"
    assert note.group_name == DEFAULT_GROUP_NAME
    assert note.tags == ("python", "rag", "clean-arch")
    assert note.file_path == "notes/arquitectura-hexagonal-12345678.md"
    assert note.source_type == DocumentSourceType.NOTE
    assert note.indexing_status == IndexingStatus.PENDING
    assert len(note.content_hash) == 64
    assert note.created_at == fixed_time
    assert note.updated_at == fixed_time


def test_slugify_title_handles_accents_punctuation_and_fallbacks() -> None:
    assert slugify_title("Introducción a pgvector: ¡Rápido!") == "introduccion-a-pgvector-rapido"
    assert slugify_title("   ---   ") == "note"
    long_slug = slugify_title("a " * 100)
    assert len(long_slug) <= 80
    assert not long_slug.endswith("-")


def test_normalize_tags_trims_and_preserves_order() -> None:
    assert normalize_tags(["  FastAPI", "RAG", "FastAPI ", "  ", "SM-2"]) == (
        "FastAPI",
        "RAG",
        "SM-2",
    )


def test_with_updates_tracks_content_hash_and_indexing_status() -> None:
    t0 = datetime(2026, 4, 13, 12, 0, tzinfo=UTC)
    t1 = datetime(2026, 4, 13, 12, 5, tzinfo=UTC)
    t2 = datetime(2026, 4, 13, 12, 10, tzinfo=UTC)

    base = Note.create(
        title="SM-2 Algorithm",
        content="Spaced repetition basics.",
        group_name="Learning",
        tags=["anki"],
        note_id="abcdef12-0000-0000-0000-000000000000",
        now=t0,
    )
    indexed = replace(base, indexing_status=IndexingStatus.INDEXED)

    metadata_only = indexed.with_updates(
        group_name="Study",
        tags=["anki", "sm2"],
        now=t1,
    )
    assert metadata_only.content_hash == indexed.content_hash
    assert metadata_only.indexing_status == IndexingStatus.INDEXED
    assert metadata_only.group_name == "Study"
    assert metadata_only.tags == ("anki", "sm2")
    assert metadata_only.updated_at == t1

    content_changed = metadata_only.with_updates(
        content="Spaced repetition basics with ease factor.",
        now=t2,
    )
    assert content_changed.content_hash != indexed.content_hash
    assert content_changed.content_hash == compute_content_hash(
        content_changed.title, content_changed.content
    )
    assert content_changed.indexing_status == IndexingStatus.PENDING
    assert content_changed.updated_at == t2


def test_with_updates_resets_status_and_updates_slug_when_title_changes() -> None:
    base = Note.create(
        title="Original Title",
        content="Same body",
        note_id="99887766-1111-2222-3333-444455556666",
    )
    indexed = replace(base, indexing_status=IndexingStatus.INDEXED)

    renamed = indexed.with_updates(title="Renamed Title")
    assert renamed.slug == "renamed-title"
    assert renamed.file_path == "notes/renamed-title-99887766.md"
    assert renamed.content_hash != indexed.content_hash
    assert renamed.indexing_status == IndexingStatus.PENDING


def test_frontmatter_render_and_parse_round_trip_with_special_characters() -> None:
    note = Note.create(
        title='RAG Pipeline: "Chunking" & #Vectors',
        content="# Overview\n\nSee [[Hybrid Search|Search]] and [[Embeddings]].\n",
        group_name="AI: Architecture #1",
        tags=["rag:core", "tag #2", "plain-tag"],
        note_id="11223344-aaaa-bbbb-cccc-ddddeeeeffff",
        now=datetime(2026, 4, 13, 15, 30, tzinfo=UTC),
    )

    rendered = render_markdown_with_frontmatter(note)
    metadata, body = parse_frontmatter(rendered)

    assert metadata["id"] == note.id
    assert metadata["title"] == note.title
    assert metadata["group"] == note.group_name
    assert metadata["tags"] == list(note.tags)
    assert metadata["created_at"] == note.created_at.isoformat()
    assert metadata["updated_at"] == note.updated_at.isoformat()
    assert body == note.content


def test_frontmatter_round_trip_with_empty_tags_and_body() -> None:
    note = Note.create(
        title="Empty Note",
        content="",
        tags=[],
        note_id="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
    )
    rendered = render_markdown_with_frontmatter(note)
    metadata, body = parse_frontmatter(rendered)

    assert metadata["title"] == "Empty Note"
    assert metadata["tags"] == []
    assert body == ""


def test_extract_wikilinks_supports_aliases_dedup_and_ignores_code_blocks() -> None:
    markdown = """
# Knowledge Graph

Connect [[PostgreSQL]] with [[pgvector|Vector Index]] and [[PostgreSQL]].
Also link [[SM-2 Algorithm | Spaced Repetition]] and ignore [[]] or [[ | alias ]].

```markdown
Inside code block: [[Ignored Link]]
```

Final link: [[Hexagonal Architecture]].
"""
    assert extract_wikilinks(markdown) == (
        "PostgreSQL",
        "pgvector",
        "SM-2 Algorithm",
        "Hexagonal Architecture",
    )
