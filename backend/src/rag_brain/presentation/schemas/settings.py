"""Pydantic HTTP DTOs and provider presets for dynamic AI provider settings."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from rag_brain.application.use_cases.settings import (
    AISettingsSource,
    AISettingsView,
    TestAIConnectionInput,
    UpdateAISettingsInput,
)
from rag_brain.domain.entities.ai_config import AIProviderType
from rag_brain.domain.entities.health import AIProviderHealth


def _validate_http_url(value: str) -> str:
    cleaned = value.strip()
    if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
        raise ValueError("Base URL must start with 'http://' or 'https://'.")
    return cleaned


class AIProviderPresetResponse(BaseModel):
    """Quick-fill preset for supported OpenAI-compatible AI providers."""

    id: str
    label: str
    provider: Literal["lmstudio", "openai", "nvidia"]
    chat_base_url: str
    chat_model: str
    embedding_base_url: str
    embedding_model: str
    embedding_dimensions: int
    requires_api_key: bool
    notes: str


DEFAULT_PROVIDER_PRESETS: tuple[AIProviderPresetResponse, ...] = (
    AIProviderPresetResponse(
        id="lmstudio_docker",
        label="LM Studio (Docker)",
        provider="lmstudio",
        chat_base_url="http://host.docker.internal:1234/v1",
        chat_model="local-model",
        embedding_base_url="http://host.docker.internal:1234/v1",
        embedding_model="text-embedding-nomic-embed-text-v1.5",
        embedding_dimensions=768,
        requires_api_key=False,
        notes="Use when backend runs in Docker Compose and LM Studio runs on your host.",
    ),
    AIProviderPresetResponse(
        id="lmstudio_local",
        label="LM Studio (Local)",
        provider="lmstudio",
        chat_base_url="http://localhost:1234/v1",
        chat_model="local-model",
        embedding_base_url="http://localhost:1234/v1",
        embedding_model="text-embedding-nomic-embed-text-v1.5",
        embedding_dimensions=768,
        requires_api_key=False,
        notes="Use when running the FastAPI backend natively on your host machine.",
    ),
    AIProviderPresetResponse(
        id="openai",
        label="OpenAI",
        provider="openai",
        chat_base_url="https://api.openai.com/v1",
        chat_model="gpt-4o-mini",
        embedding_base_url="https://api.openai.com/v1",
        embedding_model="text-embedding-3-small",
        embedding_dimensions=1536,
        requires_api_key=True,
        notes="Requires an OpenAI API key stored locally in Git-ignored data/settings.json.",
    ),
    AIProviderPresetResponse(
        id="nvidia",
        label="NVIDIA NIM",
        provider="nvidia",
        chat_base_url="https://integrate.api.nvidia.com/v1",
        chat_model="meta/llama-3.1-8b-instruct",
        embedding_base_url="https://integrate.api.nvidia.com/v1",
        embedding_model="nvidia/nv-embedqa-e5-v5",
        embedding_dimensions=1024,
        requires_api_key=True,
        notes="Requires an NVIDIA API key (nvapi-...) stored locally in data/settings.json.",
    ),
)


class AISettingsResponse(BaseModel):
    """Masked active AI provider settings accompanied by quick-fill presets."""

    source: AISettingsSource
    provider: Literal["lmstudio", "openai", "nvidia"]
    chat_base_url: str
    chat_model: str
    chat_api_key_masked: str
    has_chat_api_key: bool
    embedding_provider: Literal["lmstudio", "openai", "nvidia"]
    embedding_base_url: str
    embedding_model: str
    embedding_dimensions: int
    embedding_api_key_masked: str
    has_embedding_api_key: bool
    presets: list[AIProviderPresetResponse]

    @classmethod
    def from_domain(cls, view: AISettingsView) -> AISettingsResponse:
        return cls(
            source=view.source,
            provider=view.provider.value,  # type: ignore[arg-type]
            chat_base_url=view.chat_base_url,
            chat_model=view.chat_model,
            chat_api_key_masked=view.chat_api_key_masked,
            has_chat_api_key=view.has_chat_api_key,
            embedding_provider=view.embedding_provider.value,  # type: ignore[arg-type]
            embedding_base_url=view.embedding_base_url,
            embedding_model=view.embedding_model,
            embedding_dimensions=view.embedding_dimensions,
            embedding_api_key_masked=view.embedding_api_key_masked,
            has_embedding_api_key=view.has_embedding_api_key,
            presets=list(DEFAULT_PROVIDER_PRESETS),
        )


class UpdateAISettingsRequest(BaseModel):
    """Payload to save a local runtime AI override to `data/settings.json`."""

    provider: Literal["lmstudio", "openai", "nvidia"]
    chat_base_url: str = Field(min_length=1)
    chat_api_key: str | None = Field(default=None)
    chat_model: str = Field(min_length=1)
    embedding_provider: Literal["lmstudio", "openai", "nvidia"] | None = Field(default=None)
    embedding_base_url: str = Field(min_length=1)
    embedding_api_key: str | None = Field(default=None)
    embedding_model: str = Field(min_length=1)
    embedding_dimensions: int = Field(gt=0, le=16384)

    @field_validator("chat_base_url", "embedding_base_url")
    @classmethod
    def validate_urls(cls, value: str) -> str:
        return _validate_http_url(value)

    @field_validator("chat_model", "embedding_model")
    @classmethod
    def validate_models(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Model identifier must not be empty.")
        return cleaned

    def to_domain_input(self) -> UpdateAISettingsInput:
        return UpdateAISettingsInput(
            provider=AIProviderType(self.provider),
            chat_base_url=self.chat_base_url,
            chat_api_key=self.chat_api_key,
            chat_model=self.chat_model,
            embedding_provider=(
                AIProviderType(self.embedding_provider)
                if self.embedding_provider is not None
                else None
            ),
            embedding_base_url=self.embedding_base_url,
            embedding_api_key=self.embedding_api_key,
            embedding_model=self.embedding_model,
            embedding_dimensions=self.embedding_dimensions,
        )


class TestAIConnectionRequest(BaseModel):
    """Optional override parameters to test connectivity before saving."""

    provider: Literal["lmstudio", "openai", "nvidia"] | None = None
    base_url: str | None = None
    api_key: str | None = None
    model: str | None = None

    @field_validator("base_url")
    @classmethod
    def validate_optional_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return _validate_http_url(value)

    def to_domain_input(self) -> TestAIConnectionInput:
        return TestAIConnectionInput(
            provider=AIProviderType(self.provider) if self.provider is not None else None,
            base_url=self.base_url,
            api_key=self.api_key,
            model=self.model,
        )


class TestAIConnectionResponse(BaseModel):
    """Result of probing an OpenAI-compatible AI provider `/models` endpoint."""

    reachable: bool
    provider: str
    base_url: str
    available_models: list[str]
    detail: str | None = None

    @classmethod
    def from_domain(cls, health: AIProviderHealth) -> TestAIConnectionResponse:
        return cls(
            reachable=health.reachable,
            provider=health.provider.value,
            base_url=health.base_url,
            available_models=list(health.available_models),
            detail=health.detail,
        )
