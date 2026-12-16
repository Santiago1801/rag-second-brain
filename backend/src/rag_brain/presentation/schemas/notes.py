"""HTTP request and response DTOs for Markdown notes endpoints."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from rag_brain.domain.entities.note import DEFAULT_GROUP_NAME, Note
from rag_brain.domain.services.markdown_frontmatter import extract_wikilinks


class CreateNoteRequest(BaseModel):
    """Payload to create a new Markdown note."""

    title: str = Field(..., min_length=1, max_length=255)
    group_name: str = Field(default=DEFAULT_GROUP_NAME, max_length=120)
    tags: list[str] = Field(default_factory=list)
    content: str = Field(default="")


class UpdateNoteRequest(BaseModel):
    """Payload to update an existing Markdown note."""

    title: str | None = Field(default=None, max_length=255)
    group_name: str | None = Field(default=None, max_length=120)
    tags: list[str] | None = None
    content: str | None = None


class NoteResponse(BaseModel):
    """Serialized representation of a Markdown note."""

    id: str
    title: str
    slug: str
    group_name: str
    tags: list[str]
    content: str
    content_hash: str
    file_path: str
    source_type: str
    indexing_status: str
    wikilinks: list[str]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(cls, note: Note) -> NoteResponse:
        return cls(
            id=note.id,
            title=note.title,
            slug=note.slug,
            group_name=note.group_name,
            tags=list(note.tags),
            content=note.content,
            content_hash=note.content_hash,
            file_path=note.file_path,
            source_type=note.source_type.value,
            indexing_status=note.indexing_status.value,
            wikilinks=list(extract_wikilinks(note.content)),
            created_at=note.created_at,
            updated_at=note.updated_at,
        )


class NoteListResponse(BaseModel):
    """Collection of notes alongside all distinct groups and tags for filtering and selectors."""

    items: list[NoteResponse]
    groups: list[str]
    tags: list[str] = Field(default_factory=list)
