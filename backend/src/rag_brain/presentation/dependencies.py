"""Composition root wiring infrastructure adapters into application use cases."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session, sessionmaker

from rag_brain.application.use_cases.check_ai_provider import CheckAIProviderUseCase
from rag_brain.application.use_cases.check_system_health import CheckSystemHealthUseCase
from rag_brain.application.use_cases.notes import (
    CreateNoteUseCase,
    DeleteNoteUseCase,
    GetNoteUseCase,
    ListNotesUseCase,
    UpdateNoteUseCase,
)
from rag_brain.infrastructure.ai.openai_compatible_adapter import OpenAICompatibleChatAdapter
from rag_brain.infrastructure.config.settings import Settings
from rag_brain.infrastructure.db.postgres_health import PostgresHealthAdapter
from rag_brain.infrastructure.db.postgres_note_repository import PostgresNoteRepository
from rag_brain.infrastructure.db.session import create_session_factory
from rag_brain.infrastructure.storage.local_note_storage import LocalMarkdownNoteStorage


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached environment-backed settings."""
    return Settings()


@lru_cache(maxsize=1)
def _get_postgres_health_adapter(database_url: str) -> PostgresHealthAdapter:
    return PostgresHealthAdapter(database_url=database_url)


@lru_cache(maxsize=1)
def _get_session_factory(database_url: str) -> sessionmaker[Session]:
    return create_session_factory(database_url)


@lru_cache(maxsize=1)
def _get_note_repository(database_url: str) -> PostgresNoteRepository:
    return PostgresNoteRepository(session_factory=_get_session_factory(database_url))


@lru_cache(maxsize=1)
def _get_note_file_storage(data_dir: str) -> LocalMarkdownNoteStorage:
    return LocalMarkdownNoteStorage(data_dir=Path(data_dir))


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


def get_create_note_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> CreateNoteUseCase:
    """Assemble CreateNoteUseCase with PostgreSQL and local Markdown storage."""
    return CreateNoteUseCase(
        repository=_get_note_repository(settings.database_url),
        file_storage=_get_note_file_storage(settings.data_dir),
    )


def get_list_notes_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ListNotesUseCase:
    """Assemble ListNotesUseCase with PostgreSQL repository."""
    return ListNotesUseCase(
        repository=_get_note_repository(settings.database_url),
    )


def get_get_note_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> GetNoteUseCase:
    """Assemble GetNoteUseCase with PostgreSQL repository."""
    return GetNoteUseCase(
        repository=_get_note_repository(settings.database_url),
    )


def get_update_note_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> UpdateNoteUseCase:
    """Assemble UpdateNoteUseCase with PostgreSQL and local Markdown storage."""
    return UpdateNoteUseCase(
        repository=_get_note_repository(settings.database_url),
        file_storage=_get_note_file_storage(settings.data_dir),
    )


def get_delete_note_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeleteNoteUseCase:
    """Assemble DeleteNoteUseCase with PostgreSQL and local Markdown storage."""
    return DeleteNoteUseCase(
        repository=_get_note_repository(settings.database_url),
        file_storage=_get_note_file_storage(settings.data_dir),
    )
