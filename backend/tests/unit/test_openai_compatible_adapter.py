"""Unit tests for OpenAI-compatible adapters using lightweight in-memory fakes."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from openai import OpenAIError

from rag_brain.domain.entities.ai_config import (
    AIProviderType,
    ChatProviderConfig,
    EmbeddingProviderConfig,
)
from rag_brain.domain.exceptions import (
    EmbeddingDimensionMismatchError,
    ProviderConnectionError,
)
from rag_brain.domain.ports.ai_ports import ChatMessage
from rag_brain.infrastructure.ai.openai_compatible_adapter import (
    OpenAICompatibleChatAdapter,
    OpenAICompatibleEmbeddingAdapter,
)


class _FakeModelsAPI:
    def __init__(self, *, model_ids: list[str] | None = None, error: Exception | None = None):
        self._model_ids = model_ids or []
        self._error = error

    def list(self) -> SimpleNamespace:
        if self._error:
            raise self._error
        return SimpleNamespace(data=[SimpleNamespace(id=mid) for mid in self._model_ids])


class _FakeCompletionsAPI:
    def __init__(self, *, reply: str = "", error: Exception | None = None):
        self._reply = reply
        self._error = error
        self.last_request: dict[str, object] = {}

    def create(self, **kwargs: object) -> SimpleNamespace:
        self.last_request = kwargs
        if self._error:
            raise self._error
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self._reply))]
        )


class _FakeEmbeddingsAPI:
    def __init__(
        self,
        *,
        vectors: list[tuple[int, list[float]]] | None = None,
        error: Exception | None = None,
    ):
        self._vectors = vectors or []
        self._error = error

    def create(self, **kwargs: object) -> SimpleNamespace:
        if self._error:
            raise self._error
        return SimpleNamespace(
            data=[
                SimpleNamespace(index=idx, embedding=vec)
                for idx, vec in self._vectors
            ]
        )


def _fake_client(
    *,
    model_ids: list[str] | None = None,
    reply: str = "",
    vectors: list[tuple[int, list[float]]] | None = None,
    error: Exception | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        models=_FakeModelsAPI(model_ids=model_ids, error=error),
        chat=SimpleNamespace(completions=_FakeCompletionsAPI(reply=reply, error=error)),
        embeddings=_FakeEmbeddingsAPI(vectors=vectors, error=error),
    )


def test_chat_adapter_check_connection_returns_model_ids() -> None:
    cfg = ChatProviderConfig(
        provider=AIProviderType.LMSTUDIO,
        base_url="http://localhost:1234/v1",
        api_key="lm-studio",
        model="local-model",
    )
    adapter = OpenAICompatibleChatAdapter(
        config=cfg,
        client=_fake_client(model_ids=["model-a", "model-b"]),
    )

    assert adapter.check_connection() == ("model-a", "model-b")


def test_chat_adapter_translates_openai_error_to_domain_error() -> None:
    cfg = ChatProviderConfig(
        provider=AIProviderType.LMSTUDIO,
        base_url="http://localhost:1234/v1",
        api_key="lm-studio",
        model="local-model",
    )
    adapter = OpenAICompatibleChatAdapter(
        config=cfg,
        client=_fake_client(error=OpenAIError("connection refused")),
    )

    with pytest.raises(ProviderConnectionError, match="Could not reach provider"):
        adapter.check_connection()

    with pytest.raises(ProviderConnectionError, match="Chat completion failed"):
        adapter.generate_reply([ChatMessage(role="user", content="hello")])


def test_chat_adapter_generates_reply() -> None:
    cfg = ChatProviderConfig(
        provider=AIProviderType.OPENAI,
        base_url="https://api.openai.com/v1",
        api_key="key",
        model="gpt-4o-mini",
    )
    adapter = OpenAICompatibleChatAdapter(
        config=cfg,
        client=_fake_client(reply="Hello from RAG!"),
    )

    reply = adapter.generate_reply([ChatMessage(role="user", content="Hi")])
    assert reply == "Hello from RAG!"


@pytest.mark.parametrize(
    ("model", "expected"),
    [("openai/gpt-oss-20b", "medium"), ("gpt-4o-mini", None), ("qwen/qwen3.5-9b", None)],
)
def test_chat_adapter_asks_only_gpt_oss_for_more_reasoning(
    model: str, expected: str | None
) -> None:
    client = _fake_client(reply="ok")
    adapter = OpenAICompatibleChatAdapter(
        config=ChatProviderConfig(
            provider=AIProviderType.LMSTUDIO,
            base_url="http://localhost:1234/v1",
            api_key="lm-studio",
            model=model,
        ),
        client=client,
    )

    adapter.generate_reply([ChatMessage(role="user", content="Hi")])

    assert client.chat.completions.last_request.get("reasoning_effort") == expected


def test_embedding_adapter_validates_and_orders_vectors() -> None:
    cfg = EmbeddingProviderConfig(
        provider=AIProviderType.LMSTUDIO,
        base_url="http://localhost:1234/v1",
        api_key="lm-studio",
        model="nomic-embed",
        dimensions=3,
    )
    adapter = OpenAICompatibleEmbeddingAdapter(
        config=cfg,
        client=_fake_client(vectors=[(1, [0.4, 0.5, 0.6]), (0, [0.1, 0.2, 0.3])]),
    )

    vectors = adapter.embed_texts(["first", "second"])
    assert vectors == [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]
    assert adapter.embed_texts([]) == []


def test_embedding_adapter_raises_on_dimension_mismatch() -> None:
    cfg = EmbeddingProviderConfig(
        provider=AIProviderType.LMSTUDIO,
        base_url="http://localhost:1234/v1",
        api_key="lm-studio",
        model="nomic-embed",
        dimensions=768,
    )
    adapter = OpenAICompatibleEmbeddingAdapter(
        config=cfg,
        client=_fake_client(vectors=[(0, [0.1, 0.2, 0.3])]),
    )

    with pytest.raises(EmbeddingDimensionMismatchError) as exc_info:
        adapter.embed_texts(["sample"])

    assert exc_info.value.expected == 768
    assert exc_info.value.actual == 3


def test_embedding_adapter_translates_openai_error() -> None:
    cfg = EmbeddingProviderConfig(
        provider=AIProviderType.NVIDIA,
        base_url="https://integrate.api.nvidia.com/v1",
        api_key="key",
        model="nvidia/nv-embedqa-e5-v5",
        dimensions=1024,
    )
    adapter = OpenAICompatibleEmbeddingAdapter(
        config=cfg,
        client=_fake_client(error=OpenAIError("timeout")),
    )

    with pytest.raises(ProviderConnectionError, match="Embedding request failed"):
        adapter.embed_texts(["sample"])
