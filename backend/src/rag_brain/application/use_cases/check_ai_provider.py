"""Use case: verify connectivity with the configured OpenAI-compatible AI provider."""

from __future__ import annotations

from rag_brain.domain.entities.ai_config import ChatProviderConfig, EmbeddingProviderConfig
from rag_brain.domain.entities.health import AIProviderHealth
from rag_brain.domain.exceptions import ProviderConnectionError
from rag_brain.domain.ports.ai_ports import ChatModelPort


class CheckAIProviderUseCase:
    """Probes the configured AI endpoint without crashing on transient unavailability."""

    def __init__(
        self,
        chat_model_port: ChatModelPort,
        chat_config: ChatProviderConfig,
        embedding_config: EmbeddingProviderConfig,
    ) -> None:
        self._chat_model_port = chat_model_port
        self._chat_config = chat_config
        self._embedding_config = embedding_config

    def execute(self) -> AIProviderHealth:
        try:
            models = self._chat_model_port.check_connection()
            return AIProviderHealth(
                provider=self._chat_config.provider,
                base_url=self._chat_config.base_url,
                chat_model=self._chat_config.model,
                embedding_model=self._embedding_config.model,
                embedding_dimensions=self._embedding_config.dimensions,
                reachable=True,
                available_models=models,
                detail=None,
            )
        except ProviderConnectionError as exc:
            return AIProviderHealth(
                provider=self._chat_config.provider,
                base_url=self._chat_config.base_url,
                chat_model=self._chat_config.model,
                embedding_model=self._embedding_config.model,
                embedding_dimensions=self._embedding_config.dimensions,
                reachable=False,
                available_models=(),
                detail=str(exc),
            )
