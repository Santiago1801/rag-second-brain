"""Pydantic HTTP schemas for document categories (groups) CRUD."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from rag_brain.domain.entities.group import (
    DEFAULT_GROUP_NAME,
    DeleteGroupResult,
    GroupWithUsage,
)


class CreateGroupRequest(BaseModel):
    """Payload to create a new category in Settings."""

    name: str = Field(..., min_length=1, max_length=120)
    color: str | None = Field(
        default=None,
        description="Optional 6-digit hex color such as '#3b82f6'.",
    )
    description: str = Field(default="", max_length=300)


class UpdateGroupRequest(BaseModel):
    """Payload to update a category's name, color, and/or description."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    color: str | None = Field(
        default=None,
        description="Optional 6-digit hex color such as '#3b82f6', or null to clear.",
    )
    description: str | None = Field(default=None, max_length=300)


class GroupResponse(BaseModel):
    """Serialized category returned by the API."""

    id: str
    name: str
    color: str | None
    description: str
    is_default: bool
    document_count: int
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(cls, item: GroupWithUsage) -> GroupResponse:
        group = item.group
        return cls(
            id=group.id,
            name=group.name,
            color=group.color,
            description=group.description,
            is_default=group.is_default,
            document_count=item.document_count,
            created_at=group.created_at,
            updated_at=group.updated_at,
        )


class GroupListResponse(BaseModel):
    """Collection response for all configured categories."""

    items: list[GroupResponse]
    total: int


class DeleteGroupResponse(BaseModel):
    """Summary returned when a category is deleted and its references reassigned."""

    deleted_id: str
    deleted_name: str
    reassigned_documents: int
    fallback_group: str = DEFAULT_GROUP_NAME

    @classmethod
    def from_domain(cls, result: DeleteGroupResult) -> DeleteGroupResponse:
        return cls(
            deleted_id=result.deleted_id,
            deleted_name=result.deleted_name,
            reassigned_documents=result.reassigned_documents,
            fallback_group=result.fallback_group,
        )
