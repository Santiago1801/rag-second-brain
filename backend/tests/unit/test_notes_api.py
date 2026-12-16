"""Presentation tests for /api/v1/notes router, OpenAPI contract, and exception mapping."""

from __future__ import annotations

from pathlib import Path

import pytest

from rag_brain.application.use_cases.notes import (
    CreateNoteUseCase,
    DeleteNoteUseCase,
    GetNoteUseCase,
    ListNotesUseCase,
    UpdateNoteUseCase,
)
from rag_brain.domain.entities.note import Note
from rag_brain.domain.exceptions import InvalidNoteError, NoteNotFoundError
from rag_brain.infrastructure.storage.local_note_storage import LocalMarkdownNoteStorage
from rag_brain.presentation.main import create_app
from rag_brain.presentation.routers.notes import (
    create_note,
    delete_note,
    get_note,
    list_notes,
    update_note,
)
from rag_brain.presentation.schemas.notes import CreateNoteRequest, UpdateNoteRequest


class _FakeRepo:
    def __init__(self) -> None:
        self._items: dict[str, Note] = {}

    def save(self, note: Note) -> Note:
        self._items[note.id] = note
        return note

    def get_by_id(self, note_id: str) -> Note | None:
        return self._items.get(note_id)

    def list_all(
        self,
        *,
        group_name: str | None = None,
        tag: str | None = None,
    ) -> list[Note]:
        rows = list(self._items.values())
        if group_name is not None:
            rows = [n for n in rows if n.group_name == group_name]
        if tag is not None:
            rows = [n for n in rows if tag in n.tags]
        rows.sort(key=lambda n: n.updated_at, reverse=True)
        return rows

    def delete(self, note_id: str) -> bool:
        return self._items.pop(note_id, None) is not None


def test_notes_openapi_routes_and_domain_exception_handlers_registered() -> None:
    app = create_app()
    paths = app.openapi()["paths"]

    assert "/api/v1/notes" in paths
    assert {"get", "post"}.issubset(paths["/api/v1/notes"].keys())
    assert "/api/v1/notes/{note_id}" in paths
    assert {"get", "put", "delete"}.issubset(paths["/api/v1/notes/{note_id}"].keys())

    assert NoteNotFoundError in app.exception_handlers
    assert InvalidNoteError in app.exception_handlers


def test_notes_router_crud_lifecycle(tmp_path: Path) -> None:
    repo = _FakeRepo()
    storage = LocalMarkdownNoteStorage(data_dir=tmp_path)

    create_uc = CreateNoteUseCase(repo, storage)
    list_uc = ListNotesUseCase(repo)
    get_uc = GetNoteUseCase(repo)
    update_uc = UpdateNoteUseCase(repo, storage)
    delete_uc = DeleteNoteUseCase(repo, storage)

    # Create note
    created = create_note(
        payload=CreateNoteRequest(
            title="PostgreSQL pgvector",
            group_name="Databases",
            tags=["postgres", "rag"],
            content="# pgvector\n\nLinks to [[Embeddings]].",
        ),
        use_case=create_uc,
    )
    assert created.group_name == "Databases"
    assert created.wikilinks == ["Embeddings"]
    assert (tmp_path / created.file_path).is_file()

    # Create second note in another group to verify groups list stays complete when filtering
    create_note(
        payload=CreateNoteRequest(
            title="FastAPI Routers",
            group_name="Backend",
            tags=["fastapi"],
            content="Router guide",
        ),
        use_case=create_uc,
    )

    # List notes filtered by group
    listed = list_notes(use_case=list_uc, group="Databases", tag=None)
    assert len(listed.items) == 1
    assert listed.items[0].id == created.id
    assert listed.groups == ["Backend", "Databases"]
    assert listed.tags == ["fastapi", "postgres", "rag"]

    # Get note
    fetched = get_note(note_id=created.id, use_case=get_uc)
    assert fetched.title == "PostgreSQL pgvector"

    # Update note
    updated = update_note(
        note_id=created.id,
        payload=UpdateNoteRequest(title="PostgreSQL Hybrid Search", content="Updated body"),
        use_case=update_uc,
    )
    assert updated.title == "PostgreSQL Hybrid Search"
    assert not (tmp_path / created.file_path).exists()
    assert (tmp_path / updated.file_path).is_file()

    # Delete note
    response = delete_note(note_id=created.id, use_case=delete_uc)
    assert response.status_code == 204
    assert not (tmp_path / updated.file_path).exists()

    # Missing note raises NoteNotFoundError (mapped to HTTP 404)
    with pytest.raises(NoteNotFoundError):
        get_note(note_id=created.id, use_case=get_uc)

    # Whitespace-only title raises InvalidNoteError (mapped to HTTP 422)
    with pytest.raises(InvalidNoteError):
        create_note(
            payload=CreateNoteRequest(title="   ", content=""),
            use_case=create_uc,
        )


def test_list_notes_returns_sorted_unique_tags_even_when_filtered(tmp_path: Path) -> None:
    repo = _FakeRepo()
    storage = LocalMarkdownNoteStorage(data_dir=tmp_path)

    create_uc = CreateNoteUseCase(repo, storage)
    list_uc = ListNotesUseCase(repo)

    create_note(
        payload=CreateNoteRequest(
            title="Hybrid Search",
            group_name="Databases",
            tags=["rag", "Postgres", "bm25"],
            content="Hybrid search notes",
        ),
        use_case=create_uc,
    )
    create_note(
        payload=CreateNoteRequest(
            title="FastAPI Dependencies",
            group_name="Backend",
            tags=["API", "RAG", "rag", "fastapi"],
            content="Dependency injection notes",
        ),
        use_case=create_uc,
    )

    unfiltered = list_notes(use_case=list_uc, group=None, tag=None)
    assert len(unfiltered.items) == 2
    assert unfiltered.groups == ["Backend", "Databases"]
    assert unfiltered.tags == ["API", "bm25", "fastapi", "Postgres", "RAG", "rag"]

    by_group = list_notes(use_case=list_uc, group="Backend", tag=None)
    assert [item.title for item in by_group.items] == ["FastAPI Dependencies"]
    assert by_group.groups == ["Backend", "Databases"]
    assert by_group.tags == ["API", "bm25", "fastapi", "Postgres", "RAG", "rag"]

    by_tag = list_notes(use_case=list_uc, group=None, tag="bm25")
    assert [item.title for item in by_tag.items] == ["Hybrid Search"]
    assert by_tag.groups == ["Backend", "Databases"]
    assert by_tag.tags == ["API", "bm25", "fastapi", "Postgres", "RAG", "rag"]
