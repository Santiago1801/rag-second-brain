"""Pure domain entity and validation helpers for document categories (groups)."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from rag_brain.domain.entities.note import DEFAULT_GROUP_NAME
from rag_brain.domain.exceptions import InvalidGroupError

DEFAULT_GROUP_ID = "00000000-0000-0000-0000-000000000001"
DEFAULT_GROUP_COLOR = "#64748b"
DEFAULT_GROUP_DESCRIPTION = "Default category for general notes and documents."
MAX_GROUP_NAME_LENGTH = 120
MAX_GROUP_DESCRIPTION_LENGTH = 300

_WHITESPACE_RE = re.compile(r"\s+")
_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class _UnsetType:
    """Sentinel used to distinguish omitted optional fields from explicit None."""


UNSET = _UnsetType()


def normalize_group_name(raw_name: str) -> str:
    """Trim and collapse internal whitespace, validating length and non-emptiness."""
    cleaned = _WHITESPACE_RE.sub(" ", raw_name).strip()
    if not cleaned:
        raise InvalidGroupError("Group name cannot be empty or whitespace.")
    if len(cleaned) > MAX_GROUP_NAME_LENGTH:
        raise InvalidGroupError(
            f"Group name cannot exceed {MAX_GROUP_NAME_LENGTH} characters."
        )
    return cleaned


def normalize_group_color(raw_color: str | None) -> str | None:
    """Validate optional hex color (#RRGGBB) and return normalized lowercase string or None."""
    if raw_color is None:
        return None
    cleaned = raw_color.strip()
    if not cleaned:
        return None
    if not _HEX_COLOR_RE.match(cleaned):
        raise InvalidGroupError(
            f"Group color '{cleaned}' must be a valid 6-digit hex color (e.g. '#3b82f6')."
        )
    return cleaned.lower()


def normalize_group_description(raw_description: str | None) -> str:
    """Trim optional description and enforce maximum length."""
    if raw_description is None:
        return ""
    cleaned = raw_description.strip()
    if len(cleaned) > MAX_GROUP_DESCRIPTION_LENGTH:
        raise InvalidGroupError(
            f"Group description cannot exceed {MAX_GROUP_DESCRIPTION_LENGTH} characters."
        )
    return cleaned


@dataclass(frozen=True, slots=True)
class Group:
    """Immutable domain entity representing a persisted document category/group."""

    id: str
    name: str
    color: str | None
    description: str
    is_default: bool
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise InvalidGroupError("Group id cannot be empty.")
        if not self.name.strip() or len(self.name) > MAX_GROUP_NAME_LENGTH:
            raise InvalidGroupError(
                f"Group name must be between 1 and {MAX_GROUP_NAME_LENGTH} characters."
            )
        if self.color is not None and not _HEX_COLOR_RE.match(self.color):
            raise InvalidGroupError(
                f"Group color '{self.color}' must be a valid 6-digit hex color (e.g. '#3b82f6')."
            )
        if len(self.description) > MAX_GROUP_DESCRIPTION_LENGTH:
            raise InvalidGroupError(
                f"Group description cannot exceed {MAX_GROUP_DESCRIPTION_LENGTH} characters."
            )

    @classmethod
    def create(
        cls,
        *,
        name: str,
        color: str | None = None,
        description: str | None = "",
        is_default: bool = False,
        group_id: str | None = None,
        now: datetime | None = None,
    ) -> Group:
        """Create a new validated Group entity."""
        timestamp = now or datetime.now(UTC)
        return cls(
            id=group_id or str(uuid.uuid4()),
            name=normalize_group_name(name),
            color=normalize_group_color(color),
            description=normalize_group_description(description),
            is_default=is_default,
            created_at=timestamp,
            updated_at=timestamp,
        )

    @classmethod
    def create_default(cls, *, now: datetime | None = None) -> Group:
        """Create the canonical protected 'General' fallback category."""
        return cls.create(
            name=DEFAULT_GROUP_NAME,
            color=DEFAULT_GROUP_COLOR,
            description=DEFAULT_GROUP_DESCRIPTION,
            is_default=True,
            group_id=DEFAULT_GROUP_ID,
            now=now,
        )

    def with_updates(
        self,
        *,
        name: str | _UnsetType = UNSET,
        color: str | None | _UnsetType = UNSET,
        description: str | None | _UnsetType = UNSET,
        now: datetime | None = None,
    ) -> Group:
        """Return a new Group with updated attributes and refreshed timestamp."""
        resolved_name = self.name if isinstance(name, _UnsetType) else normalize_group_name(name)
        resolved_color = (
            self.color if isinstance(color, _UnsetType) else normalize_group_color(color)
        )
        resolved_description = (
            self.description
            if isinstance(description, _UnsetType)
            else normalize_group_description(description)
        )
        return Group(
            id=self.id,
            name=resolved_name,
            color=resolved_color,
            description=resolved_description,
            is_default=self.is_default,
            created_at=self.created_at,
            updated_at=now or datetime.now(UTC),
        )


@dataclass(frozen=True, slots=True)
class GroupWithUsage:
    """Group paired with the number of documents currently assigned to it."""

    group: Group
    document_count: int = 0


@dataclass(frozen=True, slots=True)
class DeleteGroupResult:
    """Outcome summary when deleting a group and reassigning references to 'General'."""

    deleted_id: str
    deleted_name: str
    reassigned_documents: int
    fallback_group: str = DEFAULT_GROUP_NAME
