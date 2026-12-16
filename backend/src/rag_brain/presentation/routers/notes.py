"""HTTP router for Markdown notes CRUD operations."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from rag_brain.application.use_cases.notes import (
    CreateNoteUseCase,
    DeleteNoteUseCase,
    GetNoteUseCase,
    ListNotesUseCase,
    UpdateNoteUseCase,
)
from rag_brain.presentation.dependencies import (
    get_create_note_use_case,
    get_delete_note_use_case,
    get_get_note_use_case,
    get_list_notes_use_case,
    get_update_note_use_case,
)
from rag_brain.presentation.schemas.notes import (
    CreateNoteRequest,
    NoteListResponse,
    NoteResponse,
    UpdateNoteRequest,
)

router = APIRouter(prefix="/api/v1/notes", tags=["notes"])


@router.get("", response_model=NoteListResponse)
def list_notes(
    use_case: Annotated[ListNotesUseCase, Depends(get_list_notes_use_case)],
    group: Annotated[str | None, Query(description="Filter notes by group name")] = None,
    tag: Annotated[str | None, Query(description="Filter notes by tag")] = None,
) -> NoteListResponse:
    """List notes optionally filtered by group and/or tag."""
    filtered_notes = use_case.execute(group_name=group, tag=tag)
    all_notes = filtered_notes if (group is None and tag is None) else use_case.execute()
    groups = use_case.list_available_groups(all_notes)
    tags = sorted(
        {note_tag for note in all_notes for note_tag in note.tags},
        key=lambda tag_value: (tag_value.casefold(), tag_value),
    )
    return NoteListResponse(
        items=[NoteResponse.from_domain(note) for note in filtered_notes],
        groups=groups,
        tags=tags,
    )


@router.post("", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
def create_note(
    payload: CreateNoteRequest,
    use_case: Annotated[CreateNoteUseCase, Depends(get_create_note_use_case)],
) -> NoteResponse:
    """Create a Markdown note on disk and persist its metadata in PostgreSQL."""
    created = use_case.execute(
        title=payload.title,
        content=payload.content,
        group_name=payload.group_name,
        tags=payload.tags,
    )
    return NoteResponse.from_domain(created)


@router.get("/{note_id}", response_model=NoteResponse)
def get_note(
    note_id: str,
    use_case: Annotated[GetNoteUseCase, Depends(get_get_note_use_case)],
) -> NoteResponse:
    """Retrieve a single note by identifier."""
    note = use_case.execute(note_id)
    return NoteResponse.from_domain(note)


@router.put("/{note_id}", response_model=NoteResponse)
def update_note(
    note_id: str,
    payload: UpdateNoteRequest,
    use_case: Annotated[UpdateNoteUseCase, Depends(get_update_note_use_case)],
) -> NoteResponse:
    """Update an existing note on disk and in PostgreSQL."""
    updated = use_case.execute(
        note_id,
        title=payload.title,
        content=payload.content,
        group_name=payload.group_name,
        tags=payload.tags,
    )
    return NoteResponse.from_domain(updated)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(
    note_id: str,
    use_case: Annotated[DeleteNoteUseCase, Depends(get_delete_note_use_case)],
) -> Response:
    """Delete an existing note from PostgreSQL and remove its Markdown file."""
    use_case.execute(note_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
