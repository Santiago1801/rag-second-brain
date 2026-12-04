"""Unit tests for health use cases and FastAPI health endpoints using in-memory fakes."""

from __future__ import annotations

from collections.abc import Sequence

from rag_brain.application.use_cases.check_ai_provider import CheckAIProviderUseCase
from rag_brain.application.use_cases.check_system_health import CheckSystemHealthUseCase
from rag_brain.domain.entities.ai_config import (
    AIProviderType,
    ChatProviderConfig,
    EmbeddingProviderConfig,
)
from rag_brain.domain.entities.health import DatabaseHealth
from rag_brain.domain.exceptions import ProviderConnectionError
from rag_brain.domain.ports.ai_ports import ChatMessage
from rag_brain.presentation.main import create_app
from rag_brain.presentation.routers.health import (
    get_ai_provider_health,
    get_system_health,
)


class FakeDatabaseHealthPort:
    def __init__(self, result: DatabaseHealth) -> None:
        self._result = result

    def check_database(self) -> DatabaseHealth:
        return self._result


class FakeChatModelPort:
    def __init__(
        self,
        *,
        models: tuple[str, ...] = (),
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
        return "fake-reply"

    def check_connection(self) -> tuple[str, ...]:
        if self._error is not None:
            raise self._error
        return self._models


def _sample_configs() -> tuple[ChatProviderConfig, EmbeddingProviderConfig]:
    chat_cfg = ChatProviderConfig(
        provider=AIProviderType.LMSTUDIO,
        base_url="http://localhost:1234/v1",
        api_key="lm-studio",
        model="qwen2.5-7b",
    )
    embed_cfg = EmbeddingProviderConfig(
        provider=AIProviderType.LMSTUDIO,
        base_url="http://localhost:1234/v1",
        api_key="lm-studio",
        model="text-embedding-nomic-embed-text-v1.5",
        dimensions=768,
    )
    return chat_cfg, embed_cfg


def test_check_system_health_returns_ok_when_db_and_pgvector_ready() -> None:
    chat_cfg, embed_cfg = _sample_configs()
    use_case = CheckSystemHealthUseCase(
        db_health_port=FakeDatabaseHealthPort(
            DatabaseHealth(connected=True, pgvector_enabled=True, detail=None)
        ),
        chat_config=chat_cfg,
        embedding_config=embed_cfg,
    )

    result = use_case.execute()

    assert result.status == "ok"
    assert result.database.connected is True
    assert result.database.pgvector_enabled is True
    assert result.embedding_dimensions == 768


def test_check_system_health_returns_degraded_when_pgvector_missing() -> None:
    chat_cfg, embed_cfg = _sample_configs()
    use_case = CheckSystemHealthUseCase(
        db_health_port=FakeDatabaseHealthPort(
            DatabaseHealth(
                connected=True,
                pgvector_enabled=False,
                detail="pgvector extension is not enabled yet.",
            )
        ),
        chat_config=chat_cfg,
        embedding_config=embed_cfg,
    )

    result = use_case.execute()

    assert result.status == "degraded"
    assert result.database.connected is True
    assert result.database.pgvector_enabled is False


def test_check_ai_provider_returns_reachable_with_discovered_models() -> None:
    chat_cfg, embed_cfg = _sample_configs()
    use_case = CheckAIProviderUseCase(
        chat_model_port=FakeChatModelPort(models=("qwen2.5-7b", "nomic-embed-text")),
        chat_config=chat_cfg,
        embedding_config=embed_cfg,
    )

    result = use_case.execute()

    assert result.reachable is True
    assert result.available_models == ("qwen2.5-7b", "nomic-embed-text")
    assert result.detail is None


def test_check_ai_provider_handles_connection_error_gracefully() -> None:
    chat_cfg, embed_cfg = _sample_configs()
    use_case = CheckAIProviderUseCase(
        chat_model_port=FakeChatModelPort(error=ProviderConnectionError("LM Studio offline")),
        chat_config=chat_cfg,
        embedding_config=embed_cfg,
    )

    result = use_case.execute()

    assert result.reachable is False
    assert result.available_models == ()
    assert result.detail == "LM Studio offline"


def test_health_http_endpoints_return_expected_contracts() -> None:
    chat_cfg, embed_cfg = _sample_configs()
    app = create_app()
    openapi_paths = set(app.openapi()["paths"].keys())
    assert "/api/v1/health" in openapi_paths
    assert "/api/v1/health/ai" in openapi_paths

    system_use_case = CheckSystemHealthUseCase(
        db_health_port=FakeDatabaseHealthPort(
            DatabaseHealth(connected=True, pgvector_enabled=True, detail=None)
        ),
        chat_config=chat_cfg,
        embedding_config=embed_cfg,
    )
    ai_use_case = CheckAIProviderUseCase(
        chat_model_port=FakeChatModelPort(models=("qwen2.5-7b",)),
        chat_config=chat_cfg,
        embedding_config=embed_cfg,
    )

    system_resp = get_system_health(use_case=system_use_case).model_dump()
    assert system_resp["status"] == "ok"
    assert system_resp["database"]["pgvector_enabled"] is True

    ai_resp = get_ai_provider_health(use_case=ai_use_case).model_dump()
    assert ai_resp["reachable"] is True
    assert ai_resp["available_models"] == ["qwen2.5-7b"]
