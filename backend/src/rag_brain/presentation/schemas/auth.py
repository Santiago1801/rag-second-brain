"""HTTP DTOs for authentication endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AuthStatusResponse(BaseModel):
    """Whether a login is required and the current request already has a session."""

    auth_required: bool
    authenticated: bool


class LoginRequest(BaseModel):
    """Login credentials."""

    username: str = Field(max_length=256)
    password: str = Field(max_length=1024)
