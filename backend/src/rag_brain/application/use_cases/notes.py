"""Application use cases for Markdown note CRUD with dual storage coordination."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

from rag_brain.domain.entities.note import DocumentSourceType, Note
from rag_brain.domain.exceptions import NoteNotFoundError
from rag_brain.domain.ports.note_ports import NoteFileStoragePort, NoteRepositoryPort
from rag_brain.domain.ports.rag_ports import ImportedFileStoragePort


class CreateNoteUseCase:
    """Create a Markdown note on disk and persist its metadata in the repository."""

    def __init__(
        self,
        repository: NoteRepositoryPort,
        file_storage: NoteFileStoragePort,
    ) -> None:
        self._repository = repository
        self._file_storage = file_storage

    def execute(
        self,
        *,
        title: str,
        content: str = "",
        group_name: str | None = None,
        tags: Iterable[str] = (),
    ) -> Note:
        note = Note.create(
            title=title,
            content=content,
            group_name=group_name,
            tags=tags,
        )
        written_path = self._file_storage.write_note(note)
        if written_path != note.file_path:
            note = replace(note, file_path=written_path)

        try:
            return self._repository.save(note)
        except Exception:
            try:
                self._file_storage.delete_note(written_path)
            except Exception:
                pass
            raise


class ListNotesUseCase:
    """List notes optionally filtered by group and/or tag."""

    def __init__(self, repository: NoteRepositoryPort) -> None:
        self._repository = repository

    def execute(
        self,
        *,
        group_name: str | None = None,
        tag: str | None = None,
    ) -> list[Note]:
        cleaned_group = group_name.strip() if group_name and group_name.strip() else None
        cleaned_tag = tag.strip() if tag and tag.strip() else None
        return self._repository.list_all(group_name=cleaned_group, tag=cleaned_tag)


class GetNoteUseCase:
    """Fetch a single note by its identifier."""

    def __init__(self, repository: NoteRepositoryPort) -> None:
        self._repository = repository

    def execute(self, note_id: str) -> Note:
        note = self._repository.get_by_id(note_id)
        if note is None:
            raise NoteNotFoundError(note_id)
        return note


class UpdateNoteUseCase:
    """Update an existing note on disk and in the repository."""

    def __init__(
        self,
        repository: NoteRepositoryPort,
        file_storage: NoteFileStoragePort,
    ) -> None:
        self._repository = repository
        self._file_storage = file_storage

    def execute(
        self,
        note_id: str,
        *,
        title: str | None = None,
        content: str | None = None,
        group_name: str | None = None,
        tags: Iterable[str] | None = None,
    ) -> Note:
        existing = self._repository.get_by_id(note_id)
        if existing is None:
            raise NoteNotFoundError(note_id)

        updated = existing.with_updates(
            title=title,
            content=content,
            group_name=group_name,
            tags=tags,
        )

        if existing.source_type == DocumentSourceType.IMPORT:
            return self._repository.save(updated)

        written_path = self._file_storage.write_note(updated)
        if written_path != updated.file_path:
            updated = replace(updated, file_path=written_path)

        try:
            saved = self._repository.save(updated)
        except Exception:
            try:
                if written_path != existing.file_path:
                    self._file_storage.delete_note(written_path)
                else:
                    self._file_storage.write_note(existing)
            except Exception:
                pass
            raise

        if existing.file_path != saved.file_path:
            self._file_storage.delete_note(existing.file_path)

        return saved


class DeleteNoteUseCase:
    """Delete an existing note or imported document from DB and remove its local file."""

    def __init__(
        self,
        repository: NoteRepositoryPort,
        file_storage: NoteFileStoragePort,
        import_storage: ImportedFileStoragePort | None = None,
    ) -> None:
        self._repository = repository
        self._file_storage = file_storage
        self._import_storage = import_storage

    def execute(self, note_id: str) -> None:
        existing = self._repository.get_by_id(note_id)
        if existing is None:
            raise NoteNotFoundError(note_id)

        deleted = self._repository.delete(note_id)
        if not deleted:
            raise NoteNotFoundError(note_id)

        if existing.source_type == DocumentSourceType.IMPORT:
            if self._import_storage is not None:
                self._import_storage.delete_import(existing.file_path)
        else:
            self._file_storage.delete_note(existing.file_path)
