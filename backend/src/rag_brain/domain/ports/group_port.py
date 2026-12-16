"""Domain port for persisting and managing document categories (groups)."""

from __future__ import annotations

from typing import Protocol

from rag_brain.domain.entities.group import Group, GroupWithUsage


class GroupRepositoryPort(Protocol):
    """Persistence contract for the document category/group catalog."""

    def ensure_default_group(self) -> Group:
        """Ensure the protected 'General' fallback category exists and return it."""
        ...

    def list_all_with_counts(self) -> list[GroupWithUsage]:
        """Return all categories ordered with default first, then alphabetically, with doc counts."""
        ...

    def get_by_id(self, group_id: str) -> Group | None:
        """Return a group by its identifier, or None if not found."""
        ...

    def get_by_name_ci(self, name: str) -> Group | None:
        """Return a group matching the given name case-insensitively, or None."""
        ...

    def save(self, group: Group) -> Group:
        """Insert or update a group in persistence."""
        ...

    def update_and_rename_references(self, group: Group, old_name: str) -> tuple[Group, int]:
        """Atomically save a renamed group and update case-insensitive references across tables."""
        ...

    def delete_and_reassign_references(
        self,
        group_id: str,
        old_name: str,
        fallback_name: str,
    ) -> int | None:
        """Atomically reassign references case-insensitively to fallback_name and delete group."""
        ...
