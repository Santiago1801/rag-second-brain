"""Application use cases for managing the persisted document categories (groups) catalog."""

from __future__ import annotations

from dataclasses import replace

from rag_brain.domain.entities.group import (
    DEFAULT_GROUP_NAME,
    UNSET,
    DeleteGroupResult,
    Group,
    GroupWithUsage,
    _UnsetType,
    normalize_group_name,
)
from rag_brain.domain.entities.note import DocumentSourceType, Note
from rag_brain.domain.exceptions import (
    GroupAlreadyExistsError,
    GroupNotFoundError,
    InvalidGroupError,
    ProtectedGroupError,
)
from rag_brain.domain.ports.group_port import GroupRepositoryPort
from rag_brain.domain.ports.note_ports import NoteFileStoragePort, NoteRepositoryPort


def resolve_catalog_group_name(
    group_name: str | None,
    group_repository: GroupRepositoryPort | None,
) -> str | None:
    """Validate and canonicalize a group name against the persisted catalog when enabled.

    Returns the canonical catalog name (preserving original casing) or raises
    InvalidGroupError when the requested group is not defined in Settings.
    """
    if group_repository is None:
        return group_name

    default_group = group_repository.ensure_default_group()
    if group_name is None or not group_name.strip():
        return default_group.name

    normalized = normalize_group_name(group_name)
    matched = group_repository.get_by_name_ci(normalized)
    if matched is None:
        raise InvalidGroupError(
            f"Group '{normalized}' does not exist. Create it in Settings before assigning notes."
        )
    return matched.name


def _list_notes_for_group_ci(
    note_repository: NoteRepositoryPort | None,
    group_name: str,
) -> list[Note]:
    """Return all notes matching group_name case-insensitively (handles legacy mixed-case rows)."""
    if note_repository is None:
        return []
    target_lower = " ".join(group_name.split()).strip().casefold()
    return [
        note
        for note in note_repository.list_all()
        if " ".join(note.group_name.split()).strip().casefold() == target_lower
    ]


def _rewrite_markdown_frontmatter_for_group(
    notes: list[Note],
    new_group_name: str,
    file_storage: NoteFileStoragePort | None,
) -> None:
    """Keep local Markdown YAML frontmatter synchronized after a group rename or deletion."""
    if file_storage is None:
        return
    for note in notes:
        if note.source_type != DocumentSourceType.NOTE:
            continue
        updated_note = replace(note, group_name=new_group_name)
        file_storage.write_note(updated_note)


class ListGroupsUseCase:
    """List all configured categories ordered with 'General' first, including document counts."""

    def __init__(self, group_repository: GroupRepositoryPort) -> None:
        self._group_repository = group_repository

    def execute(self) -> list[GroupWithUsage]:
        self._group_repository.ensure_default_group()
        return self._group_repository.list_all_with_counts()


class CreateGroupUseCase:
    """Create a new persisted category in the Settings catalog."""

    def __init__(self, group_repository: GroupRepositoryPort) -> None:
        self._group_repository = group_repository

    def execute(
        self,
        *,
        name: str,
        color: str | None = None,
        description: str | None = "",
    ) -> GroupWithUsage:
        self._group_repository.ensure_default_group()
        normalized = normalize_group_name(name)
        existing = self._group_repository.get_by_name_ci(normalized)
        if existing is not None:
            raise GroupAlreadyExistsError(existing.name)

        group = Group.create(
            name=normalized,
            color=color,
            description=description,
            is_default=False,
        )
        saved = self._group_repository.save(group)
        return GroupWithUsage(group=saved, document_count=0)


class UpdateGroupUseCase:
    """Update a category's name, color, and/or description, cascading renames across data."""

    def __init__(
        self,
        group_repository: GroupRepositoryPort,
        note_repository: NoteRepositoryPort | None = None,
        file_storage: NoteFileStoragePort | None = None,
    ) -> None:
        self._group_repository = group_repository
        self._note_repository = note_repository
        self._file_storage = file_storage

    def execute(
        self,
        group_id: str,
        *,
        name: str | _UnsetType = UNSET,
        color: str | None | _UnsetType = UNSET,
        description: str | None | _UnsetType = UNSET,
    ) -> GroupWithUsage:
        existing = self._group_repository.get_by_id(group_id)
        if existing is None:
            raise GroupNotFoundError(group_id)

        is_protected = (
            existing.is_default or existing.name.casefold() == DEFAULT_GROUP_NAME.casefold()
        )
        if not isinstance(name, _UnsetType):
            normalized_new_name = normalize_group_name(name)
            if is_protected and normalized_new_name != existing.name:
                raise ProtectedGroupError(
                    f"The default '{DEFAULT_GROUP_NAME}' category cannot be renamed."
                )
            conflict = self._group_repository.get_by_name_ci(normalized_new_name)
            if conflict is not None and conflict.id != existing.id:
                raise GroupAlreadyExistsError(conflict.name)

        updated = existing.with_updates(name=name, color=color, description=description)

        affected_notes: list[Note] = []
        if updated.name != existing.name:
            affected_notes = _list_notes_for_group_ci(self._note_repository, existing.name)
            saved, _ = self._group_repository.update_and_rename_references(updated, existing.name)
            _rewrite_markdown_frontmatter_for_group(
                affected_notes, saved.name, self._file_storage
            )
        else:
            saved = self._group_repository.save(updated)

        counts = {
            item.group.id: item.document_count
            for item in self._group_repository.list_all_with_counts()
        }
        return GroupWithUsage(
            group=saved,
            document_count=counts.get(saved.id, len(affected_notes)),
        )


class DeleteGroupUseCase:
    """Delete a non-default category and safely reassign all references to 'General'."""

    def __init__(
        self,
        group_repository: GroupRepositoryPort,
        note_repository: NoteRepositoryPort | None = None,
        file_storage: NoteFileStoragePort | None = None,
    ) -> None:
        self._group_repository = group_repository
        self._note_repository = note_repository
        self._file_storage = file_storage

    def execute(self, group_id: str) -> DeleteGroupResult:
        existing = self._group_repository.get_by_id(group_id)
        if existing is None:
            raise GroupNotFoundError(group_id)

        if existing.is_default or existing.name.casefold() == DEFAULT_GROUP_NAME.casefold():
            raise ProtectedGroupError(
                f"The default '{DEFAULT_GROUP_NAME}' category cannot be deleted."
            )

        default_group = self._group_repository.ensure_default_group()
        affected_notes = _list_notes_for_group_ci(self._note_repository, existing.name)

        reassigned_documents = self._group_repository.delete_and_reassign_references(
            existing.id,
            existing.name,
            default_group.name,
        )
        if reassigned_documents is None:
            raise GroupNotFoundError(group_id)

        _rewrite_markdown_frontmatter_for_group(
            affected_notes,
            default_group.name,
            self._file_storage,
        )

        return DeleteGroupResult(
            deleted_id=existing.id,
            deleted_name=existing.name,
            reassigned_documents=reassigned_documents,
            fallback_group=default_group.name,
        )
