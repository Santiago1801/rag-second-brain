"""Segregated domain ports for note metadata persistence and Markdown file storage."""

from __future__ import annotations

from typing import Protocol

from rag_brain.domain.entities.note import Note


class NoteRepositoryPort(Protocol):
    """Persistence contract for structured note metadata and content."""

    def save(self, note: Note) -> Note:
        """Insert or update a note record and return the persisted entity."""

    def get_by_id(self, note_id: str) -> Note | None:
        """Retrieve a note by its unique identifier, or None if missing."""

    def list_all(
        self,
        *,
        group_name: str | None = None,
        tag: str | None = None,
    ) -> list[Note]:
        """List stored notes optionally filtered by group and/or tag."""

    def delete(self, note_id: str) -> bool:
        """Delete a note by identifier, returning True if a row was removed."""


class NoteFileStoragePort(Protocol):
    """Filesystem contract for reading and writing local `.md` note files."""

    def write_note(self, note: Note) -> str:
        """Write a note as a Markdown file with frontmatter and return its relative path."""

    def read_note(self, relative_path: str) -> str:
        """Read the raw Markdown contents of a stored note file."""

    def delete_note(self, relative_path: str) -> None:
        """Delete a stored note file if it exists."""
