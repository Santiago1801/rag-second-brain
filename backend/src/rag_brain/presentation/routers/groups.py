"""HTTP router for document categories (groups) catalog management."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status

from rag_brain.application.use_cases.groups import (
    CreateGroupUseCase,
    DeleteGroupUseCase,
    ListGroupsUseCase,
    UpdateGroupUseCase,
)
from rag_brain.domain.entities.group import UNSET
from rag_brain.presentation.dependencies import (
    get_create_group_use_case,
    get_delete_group_use_case,
    get_list_groups_use_case,
    get_update_group_use_case,
)
from rag_brain.presentation.schemas.groups import (
    CreateGroupRequest,
    DeleteGroupResponse,
    GroupListResponse,
    GroupResponse,
    UpdateGroupRequest,
)

router = APIRouter(prefix="/api/v1/groups", tags=["groups"])


@router.get("", response_model=GroupListResponse)
def list_groups(
    use_case: Annotated[ListGroupsUseCase, Depends(get_list_groups_use_case)],
) -> GroupListResponse:
    """List all configured categories ordered with 'General' first, including document counts."""
    items = [GroupResponse.from_domain(item) for item in use_case.execute()]
    return GroupListResponse(items=items, total=len(items))


@router.post("", response_model=GroupResponse, status_code=status.HTTP_201_CREATED)
def create_group(
    payload: CreateGroupRequest,
    use_case: Annotated[CreateGroupUseCase, Depends(get_create_group_use_case)],
) -> GroupResponse:
    """Create a new persisted category in Settings."""
    created = use_case.execute(
        name=payload.name,
        color=payload.color,
        description=payload.description,
    )
    return GroupResponse.from_domain(created)


@router.put("/{group_id}", response_model=GroupResponse)
def update_group(
    group_id: str,
    payload: UpdateGroupRequest,
    use_case: Annotated[UpdateGroupUseCase, Depends(get_update_group_use_case)],
) -> GroupResponse:
    """Update category name, color, and/or description, cascading renames to notes/chats/decks."""
    fields = payload.model_fields_set
    updated = use_case.execute(
        group_id,
        name=payload.name if ("name" in fields and payload.name is not None) else UNSET,
        color=payload.color if "color" in fields else UNSET,
        description=payload.description if "description" in fields else UNSET,
    )
    return GroupResponse.from_domain(updated)


@router.delete("/{group_id}", response_model=DeleteGroupResponse)
def delete_group(
    group_id: str,
    use_case: Annotated[DeleteGroupUseCase, Depends(get_delete_group_use_case)],
) -> DeleteGroupResponse:
    """Delete a non-default category and reassign its documents/chats/decks to 'General'."""
    result = use_case.execute(group_id)
    return DeleteGroupResponse.from_domain(result)
