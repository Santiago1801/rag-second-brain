"""Local filesystem adapter storing Markdown notes inside `<data_dir>/notes/`."""

from __future__ import annotations

from pathlib import Path, PurePosixPath

from rag_brain.domain.entities.note import Note, build_note_file_path
from rag_brain.domain.exceptions import InvalidNoteError, NoteNotFoundError
from rag_brain.domain.services.markdown_frontmatter import render_markdown_with_frontmatter


class LocalMarkdownNoteStorage:
    """Implements NoteFileStoragePort with strict path traversal protection."""

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir.resolve()
        self._notes_dir = (self._data_dir / "notes").resolve()

    def _resolve_safe_path(self, relative_path: str) -> Path:
        normalized = relative_path.replace("\\", "/").strip()
        if not normalized or normalized.startswith("/") or normalized.startswith("~"):
            raise InvalidNoteError(f"Invalid relative note path: '{relative_path}'.")

        posix = PurePosixPath(normalized)
        if posix.is_absolute() or ".." in posix.parts:
            raise InvalidNoteError(f"Path traversal is not allowed: '{relative_path}'.")
        if len(posix.parts) < 2 or posix.parts[0] != "notes":
            raise InvalidNoteError(
                f"Note path must reside inside 'notes/': '{relative_path}'."
            )

        candidate = (self._data_dir / Path(*posix.parts)).resolve()
        if not candidate.is_relative_to(self._notes_dir) or candidate == self._notes_dir:
            raise InvalidNoteError(
                f"Resolved note path escapes notes directory: '{relative_path}'."
            )
        return candidate

    def write_note(self, note: Note) -> str:
        """Write a note as Markdown with YAML frontmatter and return its POSIX relative path."""
        relative_path = note.file_path or build_note_file_path(note.slug, note.id)
        target = self._resolve_safe_path(relative_path)
        self._notes_dir.mkdir(parents=True, exist_ok=True)
        rendered = render_markdown_with_frontmatter(note)
        target.write_text(rendered, encoding="utf-8")
        return target.relative_to(self._data_dir).as_posix()

    def read_note(self, relative_path: str) -> str:
        """Read raw Markdown contents of a stored note."""
        target = self._resolve_safe_path(relative_path)
        if not target.is_file():
            raise NoteNotFoundError(relative_path)
        return target.read_text(encoding="utf-8")

    def delete_note(self, relative_path: str) -> None:
        """Remove a stored note file if it exists."""
        target = self._resolve_safe_path(relative_path)
        target.unlink(missing_ok=True)
