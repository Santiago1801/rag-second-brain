"""Unit tests for LocalMarkdownNoteStorage filesystem adapter and path safety."""

from __future__ import annotations

from pathlib import Path

import pytest

from rag_brain.domain.entities.note import Note
from rag_brain.domain.exceptions import InvalidNoteError, NoteNotFoundError
from rag_brain.domain.services.markdown_frontmatter import parse_frontmatter
from rag_brain.infrastructure.storage.local_note_storage import LocalMarkdownNoteStorage


def test_write_read_and_delete_markdown_note_on_disk(tmp_path: Path) -> None:
    storage = LocalMarkdownNoteStorage(data_dir=tmp_path)
    note = Note.create(
        title="Docker Compose Guide",
        content="# Containers\n\nRun `docker compose up`.",
        group_name="DevOps",
        tags=["docker", "local"],
        note_id="1234abcd-0000-0000-0000-000000000000",
    )

    relative_path = storage.write_note(note)
    assert relative_path == "notes/docker-compose-guide-1234abcd.md"

    disk_file = tmp_path / "notes" / "docker-compose-guide-1234abcd.md"
    assert disk_file.is_file()

    raw = storage.read_note(relative_path)
    metadata, body = parse_frontmatter(raw)
    assert metadata["title"] == "Docker Compose Guide"
    assert metadata["group"] == "DevOps"
    assert metadata["tags"] == ["docker", "local"]
    assert body == note.content

    storage.delete_note(relative_path)
    assert not disk_file.exists()

    # Deleting an already-deleted file is idempotent
    storage.delete_note(relative_path)


def test_read_missing_note_raises_not_found(tmp_path: Path) -> None:
    storage = LocalMarkdownNoteStorage(data_dir=tmp_path)
    with pytest.raises(NoteNotFoundError):
        storage.read_note("notes/does-not-exist.md")


@pytest.mark.parametrize(
    "unsafe_path",
    [
        "",
        "../secret.md",
        "notes/../../secret.md",
        "notes/sub/../../escape.md",
        "notes\\..\\..\\escape.md",
        "/etc/passwd",
        "imports/doc.md",
        "notes",
        "notes/",
        "C:/Windows/win.ini",
    ],
)
def test_path_traversal_and_outside_notes_dir_are_rejected(
    tmp_path: Path,
    unsafe_path: str,
) -> None:
    storage = LocalMarkdownNoteStorage(data_dir=tmp_path)

    with pytest.raises(InvalidNoteError):
        storage.read_note(unsafe_path)

    with pytest.raises(InvalidNoteError):
        storage.delete_note(unsafe_path)
