"""Domain value objects for decoupled Chat and Embedding AI provider configuration."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from rag_brain.domain.exceptions import ConfigurationError


class AIProviderType(StrEnum):
    """Supported OpenAI-compatible AI providers."""

    LMSTUDIO = "lmstudio"
    OPENAI = "openai"
    NVIDIA = "nvidia"


def _validate_base_url(base_url: str, field_name: str) -> None:
    stripped = base_url.strip()
    if not stripped:
        raise ConfigurationError(f"{field_name} must not be empty.")
    if not (stripped.startswith("http://") or stripped.startswith("https://")):
        raise ConfigurationError(f"{field_name} must start with 'http://' or 'https://'.")


def _validate_non_empty(value: str, field_name: str) -> None:
    if not value.strip():
        raise ConfigurationError(f"{field_name} must not be empty.")


@dataclass(frozen=True, slots=True)
class ChatProviderConfig:
    """Configuration for the conversational model (decoupled from embeddings)."""

    provider: AIProviderType
    base_url: str
    api_key: str
    model: str

    def __post_init__(self) -> None:
        _validate_base_url(self.base_url, "chat base_url")
        _validate_non_empty(self.model, "chat model")


@dataclass(frozen=True, slots=True)
class EmbeddingProviderConfig:
    """Configuration for the embedding model (decoupled from chat)."""

    provider: AIProviderType
    base_url: str
    api_key: str
    model: str
    dimensions: int

    def __post_init__(self) -> None:
        _validate_base_url(self.base_url, "embedding base_url")
        _validate_non_empty(self.model, "embedding model")
        if self.dimensions <= 0:
            raise ConfigurationError("embedding dimensions must be a positive integer.")


def mask_api_key(api_key: str) -> str:
    """Return a non-reversible masked representation of an API key."""
    cleaned = api_key.strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 8:
        return "****"
    return f"{cleaned[:3]}...{cleaned[-4:]}"


@dataclass(frozen=True, slots=True)
class RuntimeAIProfile:
    """Combined validated runtime profile for chat and embedding providers."""

    provider: AIProviderType
    chat: ChatProviderConfig
    embedding: EmbeddingProviderConfig
