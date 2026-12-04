"""Local filesystem adapter storing imported files inside `<data_dir>/imports/`."""

from __future__ import annotations

from pathlib import Path, PurePosixPath

from rag_brain.domain.entities.note import slugify_title
from rag_brain.domain.exceptions import InvalidNoteError


class LocalImportStorage:
    """Implements ImportedFileStoragePort with strict path traversal protection."""

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir.resolve()
        self._imports_dir = (self._data_dir / "imports").resolve()

    def _resolve_safe_path(self, relative_path: str) -> Path:
        normalized = relative_path.replace("\\", "/").strip()
        if not normalized or normalized.startswith("/") or normalized.startswith("~"):
            raise InvalidNoteError(f"Invalid relative import path: '{relative_path}'.")

        posix = PurePosixPath(normalized)
        if posix.is_absolute() or ".." in posix.parts:
            raise InvalidNoteError(f"Path traversal is not allowed: '{relative_path}'.")
        if len(posix.parts) < 2 or posix.parts[0] != "imports":
            raise InvalidNoteError(
                f"Import path must reside inside 'imports/': '{relative_path}'."
            )

        candidate = (self._data_dir / Path(*posix.parts)).resolve()
        if not candidate.is_relative_to(self._imports_dir) or candidate == self._imports_dir:
            raise InvalidNoteError(
                f"Resolved import path escapes imports directory: '{relative_path}'."
            )
        return candidate

    def save_import(self, document_id: str, filename: str, raw_bytes: bytes) -> str:
        """Persist raw bytes inside `imports/<slug>-<id8><ext>` and return POSIX path."""
        short_id = document_id.strip()[:8]
        if not short_id:
            raise InvalidNoteError("Document id cannot be empty when saving an import.")

        posix_name = PurePosixPath(filename.replace("\\", "/").strip())
        stem = slugify_title(posix_name.stem or "document")
        ext = posix_name.suffix.lower()
        safe_ext = "".join(ch for ch in ext if ch.isalnum() or ch == ".")
        relative_path = f"imports/{stem}-{short_id}{safe_ext}"

        target = self._resolve_safe_path(relative_path)
        self._imports_dir.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw_bytes)
        return target.relative_to(self._data_dir).as_posix()

    def delete_import(self, relative_path: str) -> None:
        """Delete a stored imported file if it exists."""
        target = self._resolve_safe_path(relative_path)
        target.unlink(missing_ok=True)
