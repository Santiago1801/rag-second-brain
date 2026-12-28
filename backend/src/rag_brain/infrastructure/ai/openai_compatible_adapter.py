"""OpenAI-compatible adapters implementing ChatModelPort and EmbeddingPort.

Supports LM Studio, OpenAI, and NVIDIA NIM using the official `openai` SDK
without any RAG framework wrappers.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from openai import OpenAI, OpenAIError

from rag_brain.domain.entities.ai_config import ChatProviderConfig, EmbeddingProviderConfig
from rag_brain.domain.exceptions import (
    EmbeddingDimensionMismatchError,
    ProviderConnectionError,
)
from rag_brain.domain.ports.ai_ports import ChatMessage


def _reasoning_options(model: str) -> dict[str, Any]:
    """gpt-oss misreads tables and fills gaps with its default effort; others may reject this."""
    return {"reasoning_effort": "medium"} if "gpt-oss" in model.lower() else {}


class OpenAICompatibleChatAdapter:
    """Implements ChatModelPort for any OpenAI-compatible HTTP endpoint."""

    def __init__(
        self,
        config: ChatProviderConfig,
        *,
        client: Any | None = None,
        timeout_seconds: float = 15.0,
    ) -> None:
        self._config = config
        self._client = client or OpenAI(
            base_url=config.base_url,
            api_key=config.api_key or "not-required",
            timeout=timeout_seconds,
        )

    def generate_reply(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.2,
    ) -> str:
        payload = [{"role": msg.role, "content": msg.content} for msg in messages]
        try:
            response = self._client.chat.completions.create(
                model=self._config.model,
                messages=payload,
                temperature=temperature,
                **_reasoning_options(self._config.model),
            )
            if not response.choices:
                raise ProviderConnectionError("AI provider returned an empty choices list.")
            return response.choices[0].message.content or ""
        except ProviderConnectionError:
            raise
        except (OpenAIError, OSError) as exc:
            raise ProviderConnectionError(
                f"Chat completion failed for provider '{self._config.provider.value}' "
                f"at {self._config.base_url}: {exc}"
            ) from exc

    def check_connection(self) -> tuple[str, ...]:
        try:
            response = self._client.models.list()
            return tuple(model.id for model in response.data)
        except (OpenAIError, OSError) as exc:
            raise ProviderConnectionError(
                f"Could not reach provider '{self._config.provider.value}' "
                f"at {self._config.base_url}: {exc}"
            ) from exc


class OpenAICompatibleEmbeddingAdapter:
    """Implements EmbeddingPort with strict vector dimensionality validation."""

    def __init__(
        self,
        config: EmbeddingProviderConfig,
        *,
        client: Any | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._config = config
        self._client = client or OpenAI(
            base_url=config.base_url,
            api_key=config.api_key or "not-required",
            timeout=timeout_seconds,
        )

    @property
    def model_name(self) -> str:
        return self._config.model

    @property
    def dimensions(self) -> int:
        return self._config.dimensions

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []

        try:
            response = self._client.embeddings.create(
                model=self._config.model,
                input=list(texts),
            )
        except (OpenAIError, OSError) as exc:
            raise ProviderConnectionError(
                f"Embedding request failed for provider '{self._config.provider.value}' "
                f"at {self._config.base_url}: {exc}"
            ) from exc

        ordered_items = sorted(response.data, key=lambda item: getattr(item, "index", 0))
        vectors: list[list[float]] = []
        for item in ordered_items:
            vector = [float(value) for value in item.embedding]
            if len(vector) != self._config.dimensions:
                raise EmbeddingDimensionMismatchError(
                    expected=self._config.dimensions,
                    actual=len(vector),
                    model=self._config.model,
                )
            vectors.append(vector)

        return vectors
