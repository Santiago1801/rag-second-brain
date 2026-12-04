"""Composition root wiring infrastructure adapters into application use cases."""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from rag_brain.application.use_cases.check_ai_provider import CheckAIProviderUseCase
from rag_brain.application.use_cases.check_system_health import CheckSystemHealthUseCase
from rag_brain.infrastructure.ai.openai_compatible_adapter import OpenAICompatibleChatAdapter
from rag_brain.infrastructure.config.settings import Settings
from rag_brain.infrastructure.db.postgres_health import PostgresHealthAdapter


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached environment-backed settings."""
    return Settings()


@lru_cache(maxsize=1)
def _get_postgres_health_adapter(database_url: str) -> PostgresHealthAdapter:
    return PostgresHealthAdapter(database_url=database_url)


def get_check_system_health_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> CheckSystemHealthUseCase:
    """Assemble CheckSystemHealthUseCase with PostgreSQL health adapter."""
    db_adapter = _get_postgres_health_adapter(settings.database_url)
    return CheckSystemHealthUseCase(
        db_health_port=db_adapter,
        chat_config=settings.to_chat_config(),
        embedding_config=settings.to_embedding_config(),
    )


def get_check_ai_provider_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> CheckAIProviderUseCase:
    """Assemble CheckAIProviderUseCase with the OpenAI-compatible chat adapter."""
    chat_config = settings.to_chat_config()
    embedding_config = settings.to_embedding_config()
    chat_adapter = OpenAICompatibleChatAdapter(config=chat_config)
    return CheckAIProviderUseCase(
        chat_model_port=chat_adapter,
        chat_config=chat_config,
        embedding_config=embedding_config,
    )
