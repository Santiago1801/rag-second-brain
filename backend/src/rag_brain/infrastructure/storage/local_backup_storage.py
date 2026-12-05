"""Local filesystem adapter implementing BackupFileArchivePort over `notes/` and `imports/`."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path, PurePosixPath

from rag_brain.domain.exceptions import InvalidBackupArchiveError

ALLOWED_SUBDIRS = ("notes", "imports")
SKIPPED_FILENAMES = frozenset({".gitkeep", ".env", "settings.json"})


def _is_skipped_filename(filename: str) -> bool:
    """Return True for placeholder or secret files that must never be backed up or restored."""
    lowered = filename.lower()
    return lowered in SKIPPED_FILENAMES or lowered.startswith(".env.")


class LocalBackupFileStorage:
    """Read and replace user files strictly inside `<data_dir>/notes/` and `<data_dir>/imports/`."""

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir.resolve()
        self._allowed_roots = {
            subdir: (self._data_dir / subdir).resolve() for subdir in ALLOWED_SUBDIRS
        }

    def _resolve_safe_path(self, relative_path: str) -> Path:
        if not relative_path or "\x00" in relative_path or "\\" in relative_path:
            raise InvalidBackupArchiveError(f"Invalid backup file path: '{relative_path}'.")
        if relative_path.startswith("/") or relative_path.startswith("~") or ":" in relative_path:
            raise InvalidBackupArchiveError(f"Unsafe backup file path: '{relative_path}'.")

        posix = PurePosixPath(relative_path)
        if posix.is_absolute() or ".." in posix.parts or "." in posix.parts:
            raise InvalidBackupArchiveError(f"Path traversal blocked: '{relative_path}'.")
        if len(posix.parts) < 2 or posix.parts[0] not in self._allowed_roots:
            raise InvalidBackupArchiveError(
                f"Backup file must reside under 'notes/' or 'imports/': '{relative_path}'."
            )
        if not posix.name or _is_skipped_filename(posix.name):
            raise InvalidBackupArchiveError(f"Disallowed backup filename: '{relative_path}'.")

        allowed_root = self._allowed_roots[posix.parts[0]]
        candidate = (self._data_dir / Path(*posix.parts)).resolve()
        if not candidate.is_relative_to(allowed_root) or candidate == allowed_root:
            raise InvalidBackupArchiveError(
                f"Resolved backup file escapes allowed directory: '{relative_path}'."
            )
        return candidate

    def list_user_files(self) -> list[tuple[str, bytes]]:
        """List all user files in `notes/` and `imports/`, ignoring `.gitkeep` and secrets."""
        results: list[tuple[str, bytes]] = []
        for subdir in ALLOWED_SUBDIRS:
            root = self._allowed_roots[subdir]
            if not root.exists():
                continue
            for file_path in sorted(root.rglob("*")):
                if not file_path.is_file():
                    continue
                if _is_skipped_filename(file_path.name):
                    continue
                resolved = file_path.resolve()
                if not resolved.is_relative_to(root):
                    continue
                rel = resolved.relative_to(self._data_dir).as_posix()
                results.append((rel, resolved.read_bytes()))
        return results

    def replace_user_files(self, files: Sequence[tuple[str, bytes]]) -> int:
        """Validate every target path first, then replace `notes/` and `imports/` user files."""
        validated: list[tuple[Path, bytes]] = [
            (self._resolve_safe_path(rel_path), payload) for rel_path, payload in files
        ]

        for root in self._allowed_roots.values():
            root.mkdir(parents=True, exist_ok=True)
            for existing in sorted(root.rglob("*"), reverse=True):
                if existing.name == ".gitkeep":
                    continue
                if existing.is_file() or existing.is_symlink():
                    existing.unlink()
                elif existing.is_dir():
                    try:
                        existing.rmdir()
                    except OSError:
                        pass

        written = 0
        for target_path, payload in validated:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_bytes(payload)
            written += 1

        return written
