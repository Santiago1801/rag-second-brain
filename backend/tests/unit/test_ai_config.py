"""Unit tests for ChatProviderConfig and EmbeddingProviderConfig domain invariants."""

from __future__ import annotations

import pytest

from rag_brain.domain.entities.ai_config import (
    AIProviderType,
    ChatProviderConfig,
    EmbeddingProviderConfig,
)
from rag_brain.domain.exceptions import ConfigurationError


def test_chat_provider_config_accepts_valid_values() -> None:
    config = ChatProviderConfig(
        provider=AIProviderType.LMSTUDIO,
        base_url="http://localhost:1234/v1",
        api_key="lm-studio",
        model="qwen2.5-7b-instruct",
    )
    assert config.provider is AIProviderType.LMSTUDIO
    assert config.model == "qwen2.5-7b-instruct"


@pytest.mark.parametrize("bad_url", ["", "   ", "localhost:1234/v1", "ftp://example.com"])
def test_chat_provider_config_rejects_invalid_base_url(bad_url: str) -> None:
    with pytest.raises(ConfigurationError, match="base_url"):
        ChatProviderConfig(
            provider=AIProviderType.OPENAI,
            base_url=bad_url,
            api_key="key",
            model="gpt-4o-mini",
        )


def test_chat_provider_config_rejects_empty_model() -> None:
    with pytest.raises(ConfigurationError, match="chat model"):
        ChatProviderConfig(
            provider=AIProviderType.NVIDIA,
            base_url="https://integrate.api.nvidia.com/v1",
            api_key="key",
            model="   ",
        )


def test_embedding_provider_config_accepts_valid_values() -> None:
    config = EmbeddingProviderConfig(
        provider=AIProviderType.LMSTUDIO,
        base_url="http://localhost:1234/v1",
        api_key="lm-studio",
        model="text-embedding-nomic-embed-text-v1.5",
        dimensions=768,
    )
    assert config.dimensions == 768


@pytest.mark.parametrize("bad_dimensions", [0, -1, -768])
def test_embedding_provider_config_rejects_non_positive_dimensions(bad_dimensions: int) -> None:
    with pytest.raises(ConfigurationError, match="dimensions"):
        EmbeddingProviderConfig(
            provider=AIProviderType.LMSTUDIO,
            base_url="http://localhost:1234/v1",
            api_key="lm-studio",
            model="text-embedding-nomic-embed-text-v1.5",
            dimensions=bad_dimensions,
        )


def test_embedding_provider_config_rejects_empty_model() -> None:
    with pytest.raises(ConfigurationError, match="embedding model"):
        EmbeddingProviderConfig(
            provider=AIProviderType.OPENAI,
            base_url="https://api.openai.com/v1",
            api_key="key",
            model="",
            dimensions=1536,
        )
