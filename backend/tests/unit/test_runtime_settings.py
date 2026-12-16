"""Unit tests for dynamic runtime AI provider settings, key masking, and routes."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from rag_brain.application.use_cases.settings import (
    GetAISettingsUseCase,
    ResetAISettingsUseCase,
    UpdateAISettingsInput,
    UpdateAISettingsUseCase,
)
from rag_brain.application.use_cases.settings import (
    TestAIConnectionInput as ProbeAIConnectionInput,
)
from rag_brain.application.use_cases.settings import (
    TestAIConnectionUseCase as ProbeAIConnectionUseCase,
)
from rag_brain.domain.entities.ai_config import (
    AIProviderType,
    ChatProviderConfig,
    EmbeddingProviderConfig,
    RuntimeAIProfile,
    mask_api_key,
)
from rag_brain.domain.exceptions import ConfigurationError, ProviderConnectionError
from rag_brain.domain.ports.ai_ports import ChatMessage
from rag_brain.infrastructure.config.local_settings_store import LocalRuntimeSettingsStore
from rag_brain.infrastructure.config.settings import Settings
from rag_brain.presentation.main import create_app
from rag_brain.presentation.routers.settings import (
    get_ai_settings,
    reset_ai_settings,
    update_ai_settings,
)
from rag_brain.presentation.routers.settings import (
    test_ai_connection as probe_ai_connection_route,
)
from rag_brain.presentation.schemas.settings import (
    TestAIConnectionRequest as ProbeAIConnectionRequest,
)
from rag_brain.presentation.schemas.settings import UpdateAISettingsRequest


def _default_profile() -> RuntimeAIProfile:
    return RuntimeAIProfile(
        provider=AIProviderType.LMSTUDIO,
        chat=ChatProviderConfig(
            provider=AIProviderType.LMSTUDIO,
            base_url="http://host.docker.internal:1234/v1",
            api_key="lm-studio",
            model="local-model",
        ),
        embedding=EmbeddingProviderConfig(
            provider=AIProviderType.LMSTUDIO,
            base_url="http://host.docker.internal:1234/v1",
            api_key="lm-studio",
            model="text-embedding-nomic-embed-text-v1.5",
            dimensions=768,
        ),
    )


def test_mask_api_key_never_exposes_raw_secret() -> None:
    assert mask_api_key("") == ""
    assert mask_api_key("   ") == ""
    assert mask_api_key("short") == "****"
    assert mask_api_key("12345678") == "****"

    openai_key = "sk-proj-supersecretvalue9876"
    masked = mask_api_key(openai_key)
    assert masked == "sk-...9876"
    assert "supersecret" not in masked
    assert masked != openai_key


def test_local_runtime_settings_store_save_load_and_clear(tmp_path: Path) -> None:
    store = LocalRuntimeSettingsStore(data_dir=tmp_path)
    assert store.load_profile() is None

    profile = RuntimeAIProfile(
        provider=AIProviderType.NVIDIA,
        chat=ChatProviderConfig(
            provider=AIProviderType.NVIDIA,
            base_url="https://integrate.api.nvidia.com/v1",
            api_key="nvapi-test-secret-key-9999",
            model="meta/llama-3.1-8b-instruct",
        ),
        embedding=EmbeddingProviderConfig(
            provider=AIProviderType.LMSTUDIO,
            base_url="http://localhost:1234/v1",
            api_key="lm-studio",
            model="text-embedding-nomic-embed-text-v1.5",
            dimensions=768,
        ),
    )

    store.save_profile(profile)
    assert (tmp_path / "settings.json").is_file()

    loaded = store.load_profile()
    assert loaded == profile

    store.clear_profile()
    assert not (tmp_path / "settings.json").exists()
    assert store.load_profile() is None


def test_update_ai_settings_preserves_existing_api_keys_when_omitted(tmp_path: Path) -> None:
    store = LocalRuntimeSettingsStore(data_dir=tmp_path)
    env_default = _default_profile()

    initial = GetAISettingsUseCase(store, env_default).execute()
    assert initial.source == "env_default"
    assert initial.provider == AIProviderType.LMSTUDIO

    updater = UpdateAISettingsUseCase(store, env_default)
    saved = updater.execute(
        UpdateAISettingsInput(
            provider=AIProviderType.OPENAI,
            chat_base_url="https://api.openai.com/v1",
            chat_api_key="sk-live-first-secret-1111",
            chat_model="gpt-4o-mini",
            embedding_provider=AIProviderType.OPENAI,
            embedding_base_url="https://api.openai.com/v1",
            embedding_api_key="sk-live-embed-secret-2222",
            embedding_model="text-embedding-3-small",
            embedding_dimensions=1536,
        )
    )
    assert saved.source == "local_override"
    assert saved.chat_api_key_masked == "sk-...1111"
    assert saved.embedding_api_key_masked == "sk-...2222"
    assert saved.has_chat_api_key is True
    assert saved.has_embedding_api_key is True

    # Updating only model with blank/None keys must preserve stored keys
    updated_model = updater.execute(
        UpdateAISettingsInput(
            provider=AIProviderType.OPENAI,
            chat_base_url="https://api.openai.com/v1",
            chat_api_key="",
            chat_model="gpt-4.1-mini",
            embedding_provider=AIProviderType.OPENAI,
            embedding_base_url="https://api.openai.com/v1",
            embedding_api_key=None,
            embedding_model="text-embedding-3-small",
            embedding_dimensions=1536,
        )
    )
    assert updated_model.chat_model == "gpt-4.1-mini"
    assert updated_model.chat_api_key_masked == "sk-...1111"
    assert updated_model.embedding_api_key_masked == "sk-...2222"

    stored = store.load_profile()
    assert stored is not None
    assert stored.chat.api_key == "sk-live-first-secret-1111"
    assert stored.embedding.api_key == "sk-live-embed-secret-2222"

    reset_view = ResetAISettingsUseCase(store, env_default).execute()
    assert reset_view.source == "env_default"
    assert reset_view.provider == AIProviderType.LMSTUDIO
    assert store.load_profile() is None


def test_update_ai_settings_rejects_invalid_domain_configuration(tmp_path: Path) -> None:
    store = LocalRuntimeSettingsStore(data_dir=tmp_path)
    updater = UpdateAISettingsUseCase(store, _default_profile())

    with pytest.raises(ConfigurationError):
        updater.execute(
            UpdateAISettingsInput(
                provider=AIProviderType.OPENAI,
                chat_base_url="ftp://invalid-scheme",
                chat_api_key="sk-key-123456789",
                chat_model="gpt-4o-mini",
                embedding_provider=AIProviderType.OPENAI,
                embedding_base_url="https://api.openai.com/v1",
                embedding_api_key="sk-key-123456789",
                embedding_model="text-embedding-3-small",
                embedding_dimensions=1536,
            )
        )


def test_settings_ai_routes_registered_and_roundtrip_http(tmp_path: Path) -> None:
    test_settings = Settings(data_dir=str(tmp_path))
    app = create_app(settings=test_settings)

    paths = app.openapi()["paths"]
    assert "/api/v1/settings/ai" in paths
    assert {"get", "put", "delete"}.issubset(paths["/api/v1/settings/ai"].keys())
    assert "/api/v1/settings/ai/test" in paths
    assert "post" in paths["/api/v1/settings/ai/test"]

    store = LocalRuntimeSettingsStore(data_dir=tmp_path)
    env_default = _default_profile()

    initial_resp = get_ai_settings(use_case=GetAISettingsUseCase(store, env_default))
    assert initial_resp.source == "env_default"
    assert len(initial_resp.presets) == 4

    updated_resp = update_ai_settings(
        payload=UpdateAISettingsRequest(
            provider="openai",
            chat_base_url="https://api.openai.com/v1",
            chat_api_key="sk-test-secret-abcd1234",
            chat_model="gpt-4o-mini",
            embedding_provider="lmstudio",
            embedding_base_url="http://localhost:1234/v1",
            embedding_api_key="lm-studio",
            embedding_model="text-embedding-nomic-embed-text-v1.5",
            embedding_dimensions=768,
        ),
        use_case=UpdateAISettingsUseCase(store, env_default),
    )
    assert updated_resp.source == "local_override"
    assert updated_resp.chat_api_key_masked == "sk-...1234"
    assert "sk-test-secret-abcd1234" not in updated_resp.model_dump_json()

    reset_resp = reset_ai_settings(use_case=ResetAISettingsUseCase(store, env_default))
    assert reset_resp.source == "env_default"


class FakeChatModelAdapter:
    """In-memory ChatModelPort fake for probing connection behavior."""

    def __init__(
        self,
        *,
        models: tuple[str, ...] = ("local-model", "nomic-embed"),
        error: Exception | None = None,
    ) -> None:
        self._models = models
        self._error = error

    def generate_reply(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.2,
    ) -> str:
        return "unused"

    def check_connection(self) -> tuple[str, ...]:
        if self._error is not None:
            raise self._error
        return self._models


def test_test_ai_connection_use_case_resolves_overrides_and_handles_failures(
    tmp_path: Path,
) -> None:
    store = LocalRuntimeSettingsStore(data_dir=tmp_path)
    env_default = _default_profile()
    captured_configs: list[ChatProviderConfig] = []

    def ok_factory(config: ChatProviderConfig) -> FakeChatModelAdapter:
        captured_configs.append(config)
        return FakeChatModelAdapter(models=("gpt-4o-mini", "gpt-4.1-mini"))

    use_case = ProbeAIConnectionUseCase(store, env_default, ok_factory)

    # 1. Without payload, probes effective default config
    default_health = use_case.execute()
    assert default_health.reachable is True
    assert default_health.provider == AIProviderType.LMSTUDIO
    assert default_health.base_url == "http://host.docker.internal:1234/v1"
    assert default_health.chat_model == "local-model"
    assert default_health.embedding_model == "text-embedding-nomic-embed-text-v1.5"
    assert default_health.embedding_dimensions == 768
    assert default_health.available_models == ("gpt-4o-mini", "gpt-4.1-mini")
    assert default_health.detail is None

    # 2. With partial override, merges submitted values with active profile defaults
    override_health = use_case.execute(
        ProbeAIConnectionInput(
            provider=AIProviderType.OPENAI,
            base_url="https://api.openai.com/v1",
            api_key="sk-probe-secret-1234",
            model="gpt-4o-mini",
        )
    )
    assert override_health.reachable is True
    assert override_health.provider == AIProviderType.OPENAI
    assert override_health.base_url == "https://api.openai.com/v1"
    assert captured_configs[-1].api_key == "sk-probe-secret-1234"

    # 3. ProviderConnectionError yields reachable=False with detail without raising
    failing_use_case = ProbeAIConnectionUseCase(
        store,
        env_default,
        lambda _cfg: FakeChatModelAdapter(error=ProviderConnectionError("LM Studio offline")),
    )
    failed_health = failing_use_case.execute()
    assert failed_health.reachable is False
    assert failed_health.available_models == ()
    assert failed_health.detail == "LM Studio offline"

    # 4. Router delegates cleanly to TestAIConnectionUseCase
    route_resp = probe_ai_connection_route(
        use_case=use_case,
        payload=ProbeAIConnectionRequest(
            provider="nvidia",
            base_url="https://integrate.api.nvidia.com/v1",
            model="meta/llama-3.1-8b-instruct",
        ),
    )
    assert route_resp.reachable is True
    assert route_resp.provider == "nvidia"
    assert route_resp.base_url == "https://integrate.api.nvidia.com/v1"
    assert route_resp.available_models == ["gpt-4o-mini", "gpt-4.1-mini"]


def _saved_openai_input(**overrides: object) -> UpdateAISettingsInput:
    values: dict[str, object] = {
        "provider": AIProviderType.OPENAI,
        "chat_base_url": "https://api.openai.com/v1",
        "chat_api_key": "sk-live-chat-secret-1111",
        "chat_model": "gpt-4o-mini",
        "embedding_provider": AIProviderType.OPENAI,
        "embedding_base_url": "https://api.openai.com/v1",
        "embedding_api_key": "sk-live-embed-secret-2222",
        "embedding_model": "text-embedding-3-small",
        "embedding_dimensions": 1536,
    }
    values.update(overrides)
    return UpdateAISettingsInput(**values)  # type: ignore[arg-type]


def test_update_ai_settings_drops_stored_keys_when_base_url_changes(tmp_path: Path) -> None:
    store = LocalRuntimeSettingsStore(data_dir=tmp_path)
    updater = UpdateAISettingsUseCase(store, _default_profile())
    updater.execute(_saved_openai_input())

    redirected = updater.execute(
        _saved_openai_input(
            chat_base_url="http://attacker.example/v1",
            chat_api_key="",
            embedding_base_url="http://attacker.example/v1",
            embedding_api_key=None,
        )
    )

    assert redirected.has_chat_api_key is False
    assert redirected.has_embedding_api_key is False
    stored = store.load_profile()
    assert stored is not None
    assert stored.chat.api_key == ""
    assert stored.embedding.api_key == ""


def test_update_ai_settings_keeps_stored_key_when_base_url_only_differs_by_trailing_slash(
    tmp_path: Path,
) -> None:
    store = LocalRuntimeSettingsStore(data_dir=tmp_path)
    updater = UpdateAISettingsUseCase(store, _default_profile())
    updater.execute(_saved_openai_input())

    updated = updater.execute(
        _saved_openai_input(chat_base_url="https://api.openai.com/v1/ ", chat_api_key="")
    )

    assert updated.chat_api_key_masked == "sk-...1111"


def test_test_ai_connection_never_sends_stored_key_to_a_different_base_url(
    tmp_path: Path,
) -> None:
    store = LocalRuntimeSettingsStore(data_dir=tmp_path)
    UpdateAISettingsUseCase(store, _default_profile()).execute(_saved_openai_input())
    captured: list[ChatProviderConfig] = []

    def factory(config: ChatProviderConfig) -> FakeChatModelAdapter:
        captured.append(config)
        return FakeChatModelAdapter(models=("m",))

    use_case = ProbeAIConnectionUseCase(store, _default_profile(), factory)

    use_case.execute(ProbeAIConnectionInput(base_url="http://attacker.example/v1"))
    assert captured[-1].api_key == ""

    use_case.execute(ProbeAIConnectionInput(base_url="https://api.openai.com/v1"))
    assert captured[-1].api_key == "sk-live-chat-secret-1111"

    use_case.execute()
    assert captured[-1].api_key == "sk-live-chat-secret-1111"
