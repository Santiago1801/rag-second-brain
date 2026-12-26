"""Segregated domain ports for logical backup persistence and user file archiving."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol


class BackupDataPort(Protocol):
    """Port for exporting and restoring logical database records (excluding embeddings)."""

    def export_logical_snapshot(self) -> dict[str, object]:
        """Export logical records as JSON-serializable tables."""
        ...

    def restore_logical_snapshot(self, snapshot: dict[str, object]) -> dict[str, int]:
        """Replace logical tables transactionally and return per-table restored counts."""
        ...


class BackupFileArchivePort(Protocol):
    """Port for reading user files and replacing them in two phases (stage, then commit)."""

    def list_user_files(self) -> list[tuple[str, bytes]]:
        """List relative POSIX paths and raw bytes for all user notes and imports."""
        ...

    def stage_user_files(self, files: Sequence[tuple[str, bytes]]) -> int:
        """Validate and write files to a staging area without touching live files."""
        ...

    def commit_staged_files(self) -> None:
        """Swap staged files in place of live ones; undo the partial swap on failure."""
        ...

    def discard_staged_files(self) -> None:
        """Delete any staged files, leaving live files untouched."""
        ...


class SafetyBackupStoragePort(Protocol):
    """Port for keeping an automatic backup of the current state before a restore."""

    def save_safety_backup(self, filename: str, zip_bytes: bytes) -> str:
        """Persist the archive and return its path relative to the data directory."""
        ...
