"""Domain value objects describing system and AI provider health."""

from __future__ import annotations

from dataclasses import dataclass

from rag_brain.domain.entities.ai_config import AIProviderType


@dataclass(frozen=True, slots=True)
class DatabaseHealth:
    """Connectivity and pgvector extension status for PostgreSQL."""

    connected: bool
    pgvector_enabled: bool
    detail: str | None = None


@dataclass(frozen=True, slots=True)
class AIProviderHealth:
    """Connectivity and discovered model status for the active AI provider."""

    provider: AIProviderType
    base_url: str
    chat_model: str
    embedding_model: str
    embedding_dimensions: int
    reachable: bool
    available_models: tuple[str, ...] = ()
    detail: str | None = None


@dataclass(frozen=True, slots=True)
class SystemHealth:
    """Aggregated backend health snapshot."""

    status: str
    service: str
    database: DatabaseHealth
    ai_provider: AIProviderType
    chat_model: str
    embedding_model: str
    embedding_dimensions: int
