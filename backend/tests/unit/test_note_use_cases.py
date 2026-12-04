"""Unit tests for Markdown note CRUD use cases with pure in-memory fakes."""

from __future__ import annotations

from dataclasses import replace

import pytest

from rag_brain.application.use_cases.notes import (
    CreateNoteUseCase,
    DeleteNoteUseCase,
    GetNoteUseCase,
    ListNotesUseCase,
    UpdateNoteUseCase,
)
from rag_brain.domain.entities.note import IndexingStatus, Note
from rag_brain.domain.exceptions import InvalidNoteError, NoteNotFoundError
from rag_brain.domain.services.markdown_frontmatter import render_markdown_with_frontmatter


class InMemoryNoteRepository:
    def __init__(self, *, fail_on_save: bool = False) -> None:
        self.items: dict[str, Note] = {}
        self.fail_on_save = fail_on_save

    def save(self, note: Note) -> Note:
        if self.fail_on_save:
            raise RuntimeError("Simulated database outage")
        self.items[note.id] = note
        return note

    def get_by_id(self, note_id: str) -> Note | None:
        return self.items.get(note_id)

    def list_all(
        self,
        *,
        group_name: str | None = None,
        tag: str | None = None,
    ) -> list[Note]:
        result = list(self.items.values())
        if group_name is not None:
            result = [item for item in result if item.group_name == group_name]
        if tag is not None:
            result = [item for item in result if tag in item.tags]
        result.sort(key=lambda item: item.updated_at, reverse=True)
        return result

    def delete(self, note_id: str) -> bool:
        return self.items.pop(note_id, None) is not None


class InMemoryNoteFileStorage:
    def __init__(self) -> None:
        self.files: dict[str, str] = {}

    def write_note(self, note: Note) -> str:
        self.files[note.file_path] = render_markdown_with_frontmatter(note)
        return note.file_path

    def read_note(self, relative_path: str) -> str:
        if relative_path not in self.files:
            raise NoteNotFoundError(relative_path)
        return self.files[relative_path]

    def delete_note(self, relative_path: str) -> None:
        self.files.pop(relative_path, None)


def test_create_note_writes_file_and_persists_record() -> None:
    repo = InMemoryNoteRepository()
    storage = InMemoryNoteFileStorage()
    use_case = CreateNoteUseCase(repository=repo, file_storage=storage)

    created = use_case.execute(
        title="FastAPI Dependencies",
        content="Use Depends for DI.",
        group_name="Backend",
        tags=["fastapi", "di"],
    )

    assert created.id in repo.items
    assert created.file_path in storage.files
    assert "FastAPI Dependencies" in storage.files[created.file_path]


def test_create_note_cleans_up_markdown_file_when_db_save_fails() -> None:
    repo = InMemoryNoteRepository(fail_on_save=True)
    storage = InMemoryNoteFileStorage()
    use_case = CreateNoteUseCase(repository=repo, file_storage=storage)

    with pytest.raises(RuntimeError, match="Simulated database outage"):
        use_case.execute(title="Will Rollback", content="Temporary content")

    assert storage.files == {}
    assert repo.items == {}


def test_create_note_rejects_blank_title_without_writing_file() -> None:
    repo = InMemoryNoteRepository()
    storage = InMemoryNoteFileStorage()
    use_case = CreateNoteUseCase(repository=repo, file_storage=storage)

    with pytest.raises(InvalidNoteError):
        use_case.execute(title="   ", content="Body")

    assert storage.files == {}


def test_list_and_get_notes_with_filters_and_missing_error() -> None:
    repo = InMemoryNoteRepository()
    storage = InMemoryNoteFileStorage()
    create = CreateNoteUseCase(repository=repo, file_storage=storage)

    note_a = create.execute(
        title="Python Basics",
        group_name="Programming",
        tags=["python", "core"],
    )
    create.execute(title="SQL Indexes", group_name="Databases", tags=["postgres", "core"])

    list_uc = ListNotesUseCase(repository=repo)
    assert len(list_uc.execute()) == 2
    assert [n.id for n in list_uc.execute(group_name="Programming")] == [note_a.id]
    assert len(list_uc.execute(tag="core")) == 2
    assert [n.id for n in list_uc.execute(group_name="Programming", tag="python")] == [note_a.id]

    get_uc = GetNoteUseCase(repository=repo)
    assert get_uc.execute(note_a.id).title == "Python Basics"

    with pytest.raises(NoteNotFoundError):
        get_uc.execute("missing-id")


def test_update_note_preserves_status_on_metadata_edit_and_cleans_old_slug_on_rename() -> None:
    repo = InMemoryNoteRepository()
    storage = InMemoryNoteFileStorage()
    create = CreateNoteUseCase(repository=repo, file_storage=storage)
    update = UpdateNoteUseCase(repository=repo, file_storage=storage)

    created = create.execute(
        title="Vector Search",
        content="pgvector HNSW index",
        group_name="AI",
        tags=["pgvector"],
    )
    repo.items[created.id] = replace(created, indexing_status=IndexingStatus.INDEXED)
    original_path = created.file_path

    # Metadata-only update preserves INDEXED status
    meta_updated = update.execute(created.id, group_name="Databases", tags=["pgvector", "hnsw"])
    assert meta_updated.indexing_status == IndexingStatus.INDEXED
    assert meta_updated.file_path == original_path

    # Title change updates file path, deletes old file, and resets status to PENDING
    renamed = update.execute(created.id, title="Hybrid Vector Search")
    assert renamed.file_path != original_path
    assert original_path not in storage.files
    assert renamed.file_path in storage.files
    assert renamed.indexing_status == IndexingStatus.PENDING


def test_update_note_restores_filesystem_if_db_save_fails() -> None:
    repo = InMemoryNoteRepository()
    storage = InMemoryNoteFileStorage()
    create = CreateNoteUseCase(repository=repo, file_storage=storage)
    update = UpdateNoteUseCase(repository=repo, file_storage=storage)

    created = create.execute(title="Original", content="Original body")
    original_path = created.file_path
    repo.fail_on_save = True

    with pytest.raises(RuntimeError, match="Simulated database outage"):
        update.execute(created.id, title="Renamed Title", content="New body")

    assert list(storage.files.keys()) == [original_path]


def test_update_and_delete_raise_not_found_for_unknown_note() -> None:
    repo = InMemoryNoteRepository()
    storage = InMemoryNoteFileStorage()

    with pytest.raises(NoteNotFoundError):
        UpdateNoteUseCase(repository=repo, file_storage=storage).execute("unknown", title="X")

    with pytest.raises(NoteNotFoundError):
        DeleteNoteUseCase(repository=repo, file_storage=storage).execute("unknown")


def test_delete_note_removes_record_and_markdown_file() -> None:
    repo = InMemoryNoteRepository()
    storage = InMemoryNoteFileStorage()
    create = CreateNoteUseCase(repository=repo, file_storage=storage)
    delete = DeleteNoteUseCase(repository=repo, file_storage=storage)

    created = create.execute(title="Temporary Note", content="Delete me")
    assert created.file_path in storage.files

    delete.execute(created.id)
    assert created.id not in repo.items
    assert created.file_path not in storage.files
