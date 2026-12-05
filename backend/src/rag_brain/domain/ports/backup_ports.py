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
    """Port for reading and replacing local user files under `notes/` and `imports/`."""

    def list_user_files(self) -> list[tuple[str, bytes]]:
        """List relative POSIX paths and raw bytes for all user notes and imports."""
        ...

    def replace_user_files(self, files: Sequence[tuple[str, bytes]]) -> int:
        """Replace user files under `notes/` and `imports/` and return files written."""
        ...
