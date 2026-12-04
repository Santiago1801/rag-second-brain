"""Pure domain entity and helper functions for Markdown notes."""

from __future__ import annotations

import hashlib
import re
import unicodedata
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

from rag_brain.domain.exceptions import InvalidNoteError

DEFAULT_GROUP_NAME = "General"
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_MAX_SLUG_LENGTH = 80


class DocumentSourceType(StrEnum):
    """Origin of a document stored in the knowledge base."""

    NOTE = "note"
    IMPORT = "import"


class IndexingStatus(StrEnum):
    """Lifecycle status of a document in the vector/full-text index."""

    PENDING = "pending"
    INDEXED = "indexed"
    FAILED = "failed"


def slugify_title(title: str) -> str:
    """Convert a note title into a stable ASCII filename-safe slug."""
    normalized = unicodedata.normalize("NFKD", title)
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = _NON_ALNUM_RE.sub("-", ascii_only).strip("-")
    if len(slug) > _MAX_SLUG_LENGTH:
        slug = slug[:_MAX_SLUG_LENGTH].rstrip("-")
    return slug or "note"


def normalize_tags(tags: Iterable[str]) -> tuple[str, ...]:
    """Trim whitespace, drop blanks, and deduplicate tags preserving order."""
    seen: set[str] = set()
    normalized: list[str] = []
    for raw_tag in tags:
        cleaned = raw_tag.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            normalized.append(cleaned)
    return tuple(normalized)


def compute_content_hash(title: str, content: str) -> str:
    """Compute a deterministic SHA-256 digest over indexable note text."""
    payload = f"{title.strip()}\n\n{content}".encode()
    return hashlib.sha256(payload).hexdigest()


def build_note_file_path(slug: str, note_id: str) -> str:
    """Build the canonical POSIX relative file path inside the notes directory."""
    short_id = note_id.strip()[:8]
    if not short_id:
        raise InvalidNoteError("Note id cannot be empty when building a file path.")
    return f"notes/{slug}-{short_id}.md"


def _normalize_group(group_name: str | None) -> str:
    if group_name is None:
        return DEFAULT_GROUP_NAME
    cleaned = group_name.strip()
    return cleaned or DEFAULT_GROUP_NAME


def _validate_title(title: str) -> str:
    cleaned = title.strip()
    if not cleaned:
        raise InvalidNoteError("Note title cannot be empty or whitespace.")
    return cleaned


@dataclass(frozen=True, slots=True)
class Note:
    """Immutable domain entity representing a Markdown note."""

    id: str
    title: str
    slug: str
    group_name: str
    tags: tuple[str, ...]
    content: str
    content_hash: str
    file_path: str
    source_type: DocumentSourceType
    indexing_status: IndexingStatus
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise InvalidNoteError("Note id cannot be empty.")
        if not self.title.strip():
            raise InvalidNoteError("Note title cannot be empty or whitespace.")
        if not self.slug.strip():
            raise InvalidNoteError("Note slug cannot be empty.")
        if not self.group_name.strip():
            raise InvalidNoteError("Note group_name cannot be empty.")
        if not self.content_hash.strip():
            raise InvalidNoteError("Note content_hash cannot be empty.")
        if not self.file_path.strip():
            raise InvalidNoteError("Note file_path cannot be empty.")

    @classmethod
    def create(
        cls,
        *,
        title: str,
        content: str = "",
        group_name: str | None = None,
        tags: Iterable[str] = (),
        note_id: str | None = None,
        now: datetime | None = None,
    ) -> Note:
        """Create a validated Note ready for persistence and indexing."""
        cleaned_title = _validate_title(title)
        resolved_id = (note_id or str(uuid.uuid4())).strip()
        if not resolved_id:
            raise InvalidNoteError("Note id cannot be empty.")

        cleaned_group = _normalize_group(group_name)
        cleaned_tags = normalize_tags(tags)
        slug = slugify_title(cleaned_title)
        file_path = build_note_file_path(slug, resolved_id)
        content_hash = compute_content_hash(cleaned_title, content)
        timestamp = now or datetime.now(UTC)

        return cls(
            id=resolved_id,
            title=cleaned_title,
            slug=slug,
            group_name=cleaned_group,
            tags=cleaned_tags,
            content=content,
            content_hash=content_hash,
            file_path=file_path,
            source_type=DocumentSourceType.NOTE,
            indexing_status=IndexingStatus.PENDING,
            created_at=timestamp,
            updated_at=timestamp,
        )

    @classmethod
    def create_imported(
        cls,
        *,
        title: str,
        content: str,
        file_path: str,
        group_name: str | None = None,
        tags: Iterable[str] = (),
        document_id: str | None = None,
        now: datetime | None = None,
    ) -> Note:
        """Create a validated imported document entity backed by `data/imports/`."""
        cleaned_title = _validate_title(title)
        resolved_id = (document_id or str(uuid.uuid4())).strip()
        if not resolved_id:
            raise InvalidNoteError("Document id cannot be empty.")
        cleaned_path = file_path.strip()
        if not cleaned_path:
            raise InvalidNoteError("Imported document file_path cannot be empty.")

        cleaned_group = _normalize_group(group_name)
        cleaned_tags = normalize_tags(tags)
        slug = slugify_title(cleaned_title)
        content_hash = compute_content_hash(cleaned_title, content)
        timestamp = now or datetime.now(UTC)

        return cls(
            id=resolved_id,
            title=cleaned_title,
            slug=slug,
            group_name=cleaned_group,
            tags=cleaned_tags,
            content=content,
            content_hash=content_hash,
            file_path=cleaned_path,
            source_type=DocumentSourceType.IMPORT,
            indexing_status=IndexingStatus.PENDING,
            created_at=timestamp,
            updated_at=timestamp,
        )

    def with_updates(
        self,
        *,
        title: str | None = None,
        content: str | None = None,
        group_name: str | None = None,
        tags: Iterable[str] | None = None,
        file_path: str | None = None,
        now: datetime | None = None,
    ) -> Note:
        """Return a new Note with updated fields and incremental hash tracking."""
        new_title = self.title if title is None else _validate_title(title)
        new_content = self.content if content is None else content
        new_group = self.group_name if group_name is None else _normalize_group(group_name)
        new_tags = self.tags if tags is None else normalize_tags(tags)
        new_slug = slugify_title(new_title)
        if file_path is not None:
            new_file_path = file_path
        elif self.source_type == DocumentSourceType.IMPORT:
            new_file_path = self.file_path
        else:
            new_file_path = build_note_file_path(new_slug, self.id)
        new_hash = compute_content_hash(new_title, new_content)
        new_status = (
            IndexingStatus.PENDING if new_hash != self.content_hash else self.indexing_status
        )
        timestamp = now or datetime.now(UTC)

        return Note(
            id=self.id,
            title=new_title,
            slug=new_slug,
            group_name=new_group,
            tags=new_tags,
            content=new_content,
            content_hash=new_hash,
            file_path=new_file_path,
            source_type=self.source_type,
            indexing_status=new_status,
            created_at=self.created_at,
            updated_at=timestamp,
        )
