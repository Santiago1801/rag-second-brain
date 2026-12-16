"""Application use cases for dynamic runtime AI provider settings."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from rag_brain.domain.entities.ai_config import (
    AIProviderType,
    ChatProviderConfig,
    EmbeddingProviderConfig,
    RuntimeAIProfile,
    mask_api_key,
)
from rag_brain.domain.entities.health import AIProviderHealth
from rag_brain.domain.exceptions import ProviderConnectionError
from rag_brain.domain.ports.ai_ports import ChatModelPort
from rag_brain.domain.ports.settings_port import RuntimeSettingsStorePort


def _normalize_base_url(base_url: str) -> str:
    return base_url.strip().rstrip("/").lower()


def resolve_api_key(
    submitted_key: str | None,
    target_base_url: str,
    stored_base_url: str,
    stored_key: str,
) -> str:
    """Return the API key to use, reusing the stored key only for the same endpoint.

    A stored secret is never forwarded to a different base URL: otherwise anyone able to
    change the endpoint could make the backend send the saved key to a host they control.
    """
    if submitted_key is not None and submitted_key.strip():
        return submitted_key.strip()
    if _normalize_base_url(target_base_url) == _normalize_base_url(stored_base_url):
        return stored_key
    return ""

AISettingsSource = Literal["local_override", "env_default"]


@dataclass(frozen=True, slots=True)
class AISettingsView:
    """Safe, masked representation of active AI settings for UI/API responses."""

    source: AISettingsSource
    provider: AIProviderType
    chat_base_url: str
    chat_model: str
    chat_api_key_masked: str
    has_chat_api_key: bool
    embedding_provider: AIProviderType
    embedding_base_url: str
    embedding_model: str
    embedding_dimensions: int
    embedding_api_key_masked: str
    has_embedding_api_key: bool


@dataclass(frozen=True, slots=True)
class UpdateAISettingsInput:
    """Validated user input for updating runtime AI provider settings."""

    provider: AIProviderType
    chat_base_url: str
    chat_api_key: str | None
    chat_model: str
    embedding_provider: AIProviderType | None
    embedding_base_url: str
    embedding_api_key: str | None
    embedding_model: str
    embedding_dimensions: int


@dataclass(frozen=True, slots=True)
class TestAIConnectionInput:
    """Optional override parameters to probe AI provider connectivity before saving."""

    provider: AIProviderType | None = None
    base_url: str | None = None
    api_key: str | None = None
    model: str | None = None


def resolve_effective_ai_profile(
    settings_store: RuntimeSettingsStorePort,
    env_default: RuntimeAIProfile,
) -> tuple[RuntimeAIProfile, AISettingsSource]:
    """Return local UI override when present, otherwise fall back to `.env` defaults."""
    override = settings_store.load_profile()
    if override is not None:
        return override, "local_override"
    return env_default, "env_default"


def _to_settings_view(profile: RuntimeAIProfile, source: AISettingsSource) -> AISettingsView:
    return AISettingsView(
        source=source,
        provider=profile.provider,
        chat_base_url=profile.chat.base_url,
        chat_model=profile.chat.model,
        chat_api_key_masked=mask_api_key(profile.chat.api_key),
        has_chat_api_key=bool(profile.chat.api_key.strip()),
        embedding_provider=profile.embedding.provider,
        embedding_base_url=profile.embedding.base_url,
        embedding_model=profile.embedding.model,
        embedding_dimensions=profile.embedding.dimensions,
        embedding_api_key_masked=mask_api_key(profile.embedding.api_key),
        has_embedding_api_key=bool(profile.embedding.api_key.strip()),
    )


class GetAISettingsUseCase:
    """Read active effective AI settings with masked API keys."""

    def __init__(
        self,
        settings_store: RuntimeSettingsStorePort,
        env_default_profile: RuntimeAIProfile,
    ) -> None:
        self._settings_store = settings_store
        self._env_default_profile = env_default_profile

    def execute(self) -> AISettingsView:
        profile, source = resolve_effective_ai_profile(
            self._settings_store,
            self._env_default_profile,
        )
        return _to_settings_view(profile, source)


class UpdateAISettingsUseCase:
    """Validate and persist a local runtime AI override.

    Omitted API keys are preserved only while the base URL stays the same.
    """

    def __init__(
        self,
        settings_store: RuntimeSettingsStorePort,
        env_default_profile: RuntimeAIProfile,
    ) -> None:
        self._settings_store = settings_store
        self._env_default_profile = env_default_profile

    def execute(self, payload: UpdateAISettingsInput) -> AISettingsView:
        current_profile, _ = resolve_effective_ai_profile(
            self._settings_store,
            self._env_default_profile,
        )

        resolved_chat_key = resolve_api_key(
            payload.chat_api_key,
            payload.chat_base_url,
            current_profile.chat.base_url,
            current_profile.chat.api_key,
        )
        resolved_embedding_key = resolve_api_key(
            payload.embedding_api_key,
            payload.embedding_base_url,
            current_profile.embedding.base_url,
            current_profile.embedding.api_key,
        )
        resolved_embedding_provider = payload.embedding_provider or payload.provider

        chat_config = ChatProviderConfig(
            provider=payload.provider,
            base_url=payload.chat_base_url.strip(),
            api_key=resolved_chat_key,
            model=payload.chat_model.strip(),
        )
        embedding_config = EmbeddingProviderConfig(
            provider=resolved_embedding_provider,
            base_url=payload.embedding_base_url.strip(),
            api_key=resolved_embedding_key,
            model=payload.embedding_model.strip(),
            dimensions=payload.embedding_dimensions,
        )
        profile = RuntimeAIProfile(
            provider=payload.provider,
            chat=chat_config,
            embedding=embedding_config,
        )
        saved = self._settings_store.save_profile(profile)
        return _to_settings_view(saved, "local_override")


class ResetAISettingsUseCase:
    """Clear local runtime override so `.env` defaults take effect immediately."""

    def __init__(
        self,
        settings_store: RuntimeSettingsStorePort,
        env_default_profile: RuntimeAIProfile,
    ) -> None:
        self._settings_store = settings_store
        self._env_default_profile = env_default_profile

    def execute(self) -> AISettingsView:
        self._settings_store.clear_profile()
        return _to_settings_view(self._env_default_profile, "env_default")


class TestAIConnectionUseCase:
    """Probe connectivity and list models for submitted or active AI provider config."""

    def __init__(
        self,
        settings_store: RuntimeSettingsStorePort,
        env_default_profile: RuntimeAIProfile,
        chat_adapter_factory: Callable[[ChatProviderConfig], ChatModelPort],
    ) -> None:
        self._settings_store = settings_store
        self._env_default_profile = env_default_profile
        self._chat_adapter_factory = chat_adapter_factory

    def execute(self, payload: TestAIConnectionInput | None = None) -> AIProviderHealth:
        active_profile, _ = resolve_effective_ai_profile(
            self._settings_store,
            self._env_default_profile,
        )

        provider = (
            payload.provider
            if payload is not None and payload.provider is not None
            else active_profile.chat.provider
        )
        base_url = (
            payload.base_url.strip()
            if payload is not None and payload.base_url is not None and payload.base_url.strip()
            else active_profile.chat.base_url
        )
        api_key = resolve_api_key(
            payload.api_key if payload is not None else None,
            base_url,
            active_profile.chat.base_url,
            active_profile.chat.api_key,
        )
        model = (
            payload.model.strip()
            if payload is not None and payload.model is not None and payload.model.strip()
            else active_profile.chat.model
        )

        chat_config = ChatProviderConfig(
            provider=provider,
            base_url=base_url,
            api_key=api_key,
            model=model,
        )
        embedding_config = active_profile.embedding

        try:
            models = self._chat_adapter_factory(chat_config).check_connection()
            return AIProviderHealth(
                provider=chat_config.provider,
                base_url=chat_config.base_url,
                chat_model=chat_config.model,
                embedding_model=embedding_config.model,
                embedding_dimensions=embedding_config.dimensions,
                reachable=True,
                available_models=models,
                detail=None,
            )
        except ProviderConnectionError as exc:
            return AIProviderHealth(
                provider=chat_config.provider,
                base_url=chat_config.base_url,
                chat_model=chat_config.model,
                embedding_model=embedding_config.model,
                embedding_dimensions=embedding_config.dimensions,
                reachable=False,
                available_models=(),
                detail=str(exc),
            )
