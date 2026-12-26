"""Local filesystem adapters for backup files: two-phase restore and safety backups."""

from __future__ import annotations

import shutil
from collections.abc import Sequence
from pathlib import Path, PurePosixPath

from rag_brain.domain.exceptions import (
    BackupRestoreFailedError,
    FileSwapRollbackError,
    InvalidBackupArchiveError,
)

ALLOWED_SUBDIRS = ("notes", "imports")
SKIPPED_FILENAMES = frozenset({".gitkeep", ".env", "settings.json"})
STAGING_DIRNAME = ".restore-staging"
PREVIOUS_DIRNAME = ".restore-previous"
SAFETY_BACKUP_DIRNAME = "backups"
SAFETY_BACKUP_PREFIX = "pre-restore-"


def _is_skipped_filename(filename: str) -> bool:
    """Return True for placeholder or secret files that must never be backed up or restored."""
    lowered = filename.lower()
    return lowered in SKIPPED_FILENAMES or lowered.startswith(".env.")


class LocalBackupFileStorage:
    """Read and replace user files strictly inside `<data_dir>/notes/` and `<data_dir>/imports/`.

    Replacement is two-phase: files are first written to `<data_dir>/.restore-staging/`, and
    only `commit_staged_files()` swaps whole folders with renames, undoing them on failure.
    """

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir.resolve()
        self._allowed_roots = {
            subdir: (self._data_dir / subdir).resolve() for subdir in ALLOWED_SUBDIRS
        }
        self._staging_dir = self._data_dir / STAGING_DIRNAME
        self._previous_dir = self._data_dir / PREVIOUS_DIRNAME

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

    def stage_user_files(self, files: Sequence[tuple[str, bytes]]) -> int:
        """Validate every path first, then write files into the staging folder."""
        validated: list[tuple[Path, bytes]] = [
            (self._resolve_safe_path(rel_path), payload) for rel_path, payload in files
        ]
        if self._previous_dir.exists() and any(self._previous_dir.iterdir()):
            raise BackupRestoreFailedError(
                f"An interrupted restore left your previous files in '{self._previous_dir}'. "
                "Move them somewhere safe and delete that folder before restoring again."
            )

        self.discard_staged_files()
        for subdir, live_root in self._allowed_roots.items():
            staged_root = self._staging_dir / subdir
            staged_root.mkdir(parents=True, exist_ok=True)
            if (live_root / ".gitkeep").exists():
                (staged_root / ".gitkeep").touch()

        for live_path, payload in validated:
            staged_path = self._staging_dir / live_path.relative_to(self._data_dir)
            staged_path.parent.mkdir(parents=True, exist_ok=True)
            staged_path.write_bytes(payload)
        return len(validated)

    def commit_staged_files(self) -> None:
        """Swap staged folders in place of live ones, rolling back the renames on failure."""
        shutil.rmtree(self._previous_dir, ignore_errors=True)
        self._previous_dir.mkdir(parents=True)
        moved_out: list[str] = []
        swapped_in: list[str] = []
        try:
            for subdir, live_root in self._allowed_roots.items():
                if live_root.exists():
                    live_root.rename(self._previous_dir / subdir)
                    moved_out.append(subdir)
                (self._staging_dir / subdir).rename(live_root)
                swapped_in.append(subdir)
        except Exception:
            self._undo_swap(moved_out, swapped_in)
            raise

        shutil.rmtree(self._previous_dir, ignore_errors=True)
        shutil.rmtree(self._staging_dir, ignore_errors=True)

    def _undo_swap(self, moved_out: list[str], swapped_in: list[str]) -> None:
        failures: list[str] = []
        for subdir in reversed(swapped_in):
            try:
                self._allowed_roots[subdir].rename(self._staging_dir / subdir)
            except OSError as exc:
                failures.append(f"{subdir}: {exc}")
        for subdir in reversed(moved_out):
            try:
                (self._previous_dir / subdir).rename(self._allowed_roots[subdir])
            except OSError as exc:
                failures.append(f"{subdir}: {exc}")
        if failures:
            # Never delete `.restore-previous` here: it may hold the only copy of old files.
            raise FileSwapRollbackError(
                f"Could not undo the folder swap ({'; '.join(failures)}). Your previous files "
                f"are kept in '{self._previous_dir}'."
            )
        shutil.rmtree(self._previous_dir, ignore_errors=True)

    def discard_staged_files(self) -> None:
        """Delete the staging folder, leaving live files untouched."""
        shutil.rmtree(self._staging_dir, ignore_errors=True)
        if self._staging_dir.exists():
            raise OSError(
                f"Could not remove the restore staging folder '{self._staging_dir}'; "
                "close programs using it and delete it manually."
            )


class LocalSafetyBackupStorage:
    """Store automatic pre-restore archives in `<data_dir>/backups/`, keeping the latest few."""

    def __init__(self, data_dir: Path, keep_latest: int = 5) -> None:
        if keep_latest < 1:
            raise ValueError("keep_latest must be at least 1.")
        self._backups_dir = data_dir.resolve() / SAFETY_BACKUP_DIRNAME
        self._keep_latest = keep_latest

    def save_safety_backup(self, filename: str, zip_bytes: bytes) -> str:
        """Write the archive and prune older pre-restore backups beyond `keep_latest`."""
        if PurePosixPath(filename).name != filename or "\\" in filename or not filename:
            raise ValueError(f"Safety backup filename must be a plain name: '{filename}'.")
        self._backups_dir.mkdir(parents=True, exist_ok=True)
        (self._backups_dir / filename).write_bytes(zip_bytes)

        older = sorted(
            path
            for path in self._backups_dir.glob(f"{SAFETY_BACKUP_PREFIX}*.zip")
            if path.name != filename
        )
        for stale in older[: max(len(older) - (self._keep_latest - 1), 0)]:
            stale.unlink(missing_ok=True)
        return f"{SAFETY_BACKUP_DIRNAME}/{filename}"
