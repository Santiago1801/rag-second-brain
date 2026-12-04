"""HTTP response DTOs for system and AI provider health endpoints."""

from __future__ import annotations

from pydantic import BaseModel

from rag_brain.domain.entities.health import AIProviderHealth, DatabaseHealth, SystemHealth


class DatabaseHealthResponse(BaseModel):
    """Database connectivity and pgvector readiness payload."""

    connected: bool
    pgvector_enabled: bool
    detail: str | None = None

    @classmethod
    def from_domain(cls, health: DatabaseHealth) -> DatabaseHealthResponse:
        return cls(
            connected=health.connected,
            pgvector_enabled=health.pgvector_enabled,
            detail=health.detail,
        )


class SystemHealthResponse(BaseModel):
    """Overall backend health response payload."""

    status: str
    service: str
    database: DatabaseHealthResponse
    ai_provider: str
    chat_model: str
    embedding_model: str
    embedding_dimensions: int

    @classmethod
    def from_domain(cls, health: SystemHealth) -> SystemHealthResponse:
        return cls(
            status=health.status,
            service=health.service,
            database=DatabaseHealthResponse.from_domain(health.database),
            ai_provider=health.ai_provider.value,
            chat_model=health.chat_model,
            embedding_model=health.embedding_model,
            embedding_dimensions=health.embedding_dimensions,
        )


class AIProviderHealthResponse(BaseModel):
    """AI provider connectivity and discovered models response payload."""

    provider: str
    base_url: str
    chat_model: str
    embedding_model: str
    embedding_dimensions: int
    reachable: bool
    available_models: list[str]
    detail: str | None = None

    @classmethod
    def from_domain(cls, health: AIProviderHealth) -> AIProviderHealthResponse:
        return cls(
            provider=health.provider.value,
            base_url=health.base_url,
            chat_model=health.chat_model,
            embedding_model=health.embedding_model,
            embedding_dimensions=health.embedding_dimensions,
            reachable=health.reachable,
            available_models=list(health.available_models),
            detail=health.detail,
        )
