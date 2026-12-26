"""Composition root wiring infrastructure adapters into application use cases."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session, sessionmaker

from rag_brain.application.use_cases.auth import LoginUseCase
from rag_brain.application.use_cases.backup import (
    ArchiveLimits,
    ExportBackupUseCase,
    ImportBackupUseCase,
)
from rag_brain.application.use_cases.chat import (
    AskRagUseCase,
    DeleteConversationUseCase,
    GetConversationUseCase,
    ListConversationsUseCase,
)
from rag_brain.application.use_cases.check_ai_provider import CheckAIProviderUseCase
from rag_brain.application.use_cases.check_system_health import CheckSystemHealthUseCase
from rag_brain.application.use_cases.graph import (
    GetKnowledgeGraphUseCase,
    RebuildSemanticGraphCacheUseCase,
)
from rag_brain.application.use_cases.groups import (
    CreateGroupUseCase,
    DeleteGroupUseCase,
    ListGroupsUseCase,
    UpdateGroupUseCase,
)
from rag_brain.application.use_cases.ingestion import (
    ImportDocumentUseCase,
    IndexDocumentUseCase,
    ReindexAllDocumentsUseCase,
)
from rag_brain.application.use_cases.learning import (
    AddFlashcardsToDeckUseCase,
    CreateDeckUseCase,
    DeleteDeckUseCase,
    DeleteFlashcardUseCase,
    GenerateFlashcardDraftsUseCase,
    GenerateQuizUseCase,
    GetDeckDetailUseCase,
    GetDueFlashcardsUseCase,
    GetQuizSessionUseCase,
    ListDecksUseCase,
    ListQuizSessionsUseCase,
    ReviewFlashcardUseCase,
    SubmitQuizAnswerUseCase,
    UpdateFlashcardUseCase,
)
from rag_brain.application.use_cases.notes import (
    CreateNoteUseCase,
    DeleteNoteUseCase,
    GetNoteUseCase,
    ListNotesUseCase,
    UpdateNoteUseCase,
)
from rag_brain.application.use_cases.settings import (
    GetAISettingsUseCase,
    ResetAISettingsUseCase,
    TestAIConnectionUseCase,
    UpdateAISettingsUseCase,
    resolve_effective_ai_profile,
)
from rag_brain.domain.entities.ai_config import RuntimeAIProfile
from rag_brain.domain.ports.auth_ports import SessionTokenPort
from rag_brain.domain.services.login_throttle import LoginThrottle
from rag_brain.infrastructure.ai.openai_compatible_adapter import (
    OpenAICompatibleChatAdapter,
    OpenAICompatibleEmbeddingAdapter,
)
from rag_brain.infrastructure.ai.structured_learning_adapter import (
    StructuredLearningGeneratorAdapter,
)
from rag_brain.infrastructure.config.local_settings_store import LocalRuntimeSettingsStore
from rag_brain.infrastructure.config.settings import Settings
from rag_brain.infrastructure.db.postgres_backup_repository import PostgresBackupRepository
from rag_brain.infrastructure.db.postgres_chat_repository import PostgresChatRepository
from rag_brain.infrastructure.db.postgres_chunk_repository import PostgresChunkRepository
from rag_brain.infrastructure.db.postgres_graph_repository import PostgresGraphRepository
from rag_brain.infrastructure.db.postgres_group_repository import PostgresGroupRepository
from rag_brain.infrastructure.db.postgres_health import PostgresHealthAdapter
from rag_brain.infrastructure.db.postgres_learning_repository import (
    PostgresFlashcardRepository,
    PostgresQuizRepository,
    PostgresStudyDeckRepository,
)
from rag_brain.infrastructure.db.postgres_note_repository import PostgresNoteRepository
from rag_brain.infrastructure.db.session import create_session_factory
from rag_brain.infrastructure.parsers.document_parsers import DocumentParserRegistry
from rag_brain.infrastructure.security.hmac_session_tokens import HmacSessionTokens
from rag_brain.infrastructure.storage.local_backup_storage import (
    LocalBackupFileStorage,
    LocalSafetyBackupStorage,
)
from rag_brain.infrastructure.storage.local_import_storage import LocalImportStorage
from rag_brain.infrastructure.storage.local_note_storage import LocalMarkdownNoteStorage
from rag_brain.presentation.uploads import megabytes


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
def _get_group_repository(database_url: str) -> PostgresGroupRepository:
    return PostgresGroupRepository(session_factory=_get_session_factory(database_url))


@lru_cache(maxsize=1)
def _get_chunk_repository(database_url: str) -> PostgresChunkRepository:
    return PostgresChunkRepository(session_factory=_get_session_factory(database_url))


@lru_cache(maxsize=1)
def _get_chat_repository(database_url: str) -> PostgresChatRepository:
    return PostgresChatRepository(session_factory=_get_session_factory(database_url))


@lru_cache(maxsize=1)
def _get_study_deck_repository(database_url: str) -> PostgresStudyDeckRepository:
    return PostgresStudyDeckRepository(session_factory=_get_session_factory(database_url))


@lru_cache(maxsize=1)
def _get_flashcard_repository(database_url: str) -> PostgresFlashcardRepository:
    return PostgresFlashcardRepository(session_factory=_get_session_factory(database_url))


@lru_cache(maxsize=1)
def _get_quiz_repository(database_url: str) -> PostgresQuizRepository:
    return PostgresQuizRepository(session_factory=_get_session_factory(database_url))


@lru_cache(maxsize=1)
def _get_graph_repository(database_url: str) -> PostgresGraphRepository:
    return PostgresGraphRepository(session_factory=_get_session_factory(database_url))


@lru_cache(maxsize=1)
def _get_note_file_storage(data_dir: str) -> LocalMarkdownNoteStorage:
    return LocalMarkdownNoteStorage(data_dir=Path(data_dir))


@lru_cache(maxsize=1)
def _get_import_file_storage(data_dir: str) -> LocalImportStorage:
    return LocalImportStorage(data_dir=Path(data_dir))


@lru_cache(maxsize=1)
def _get_document_parser() -> DocumentParserRegistry:
    return DocumentParserRegistry()


@lru_cache(maxsize=1)
def _get_backup_repository(database_url: str) -> PostgresBackupRepository:
    return PostgresBackupRepository(session_factory=_get_session_factory(database_url))


@lru_cache(maxsize=1)
def _get_backup_file_storage(data_dir: str) -> LocalBackupFileStorage:
    return LocalBackupFileStorage(data_dir=Path(data_dir))


@lru_cache(maxsize=1)
def _get_runtime_settings_store(data_dir: str) -> LocalRuntimeSettingsStore:
    return LocalRuntimeSettingsStore(data_dir=Path(data_dir))


def _build_env_default_profile(settings: Settings) -> RuntimeAIProfile:
    chat_config = settings.to_chat_config()
    embedding_config = settings.to_embedding_config()
    return RuntimeAIProfile(
        provider=chat_config.provider,
        chat=chat_config,
        embedding=embedding_config,
    )


def resolve_effective_profile_for_settings(settings: Settings) -> RuntimeAIProfile:
    """Resolve effective Chat & Embedding config (UI override in data/settings.json over .env)."""
    store = _get_runtime_settings_store(settings.data_dir)
    profile, _ = resolve_effective_ai_profile(store, _build_env_default_profile(settings))
    return profile


def get_check_system_health_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> CheckSystemHealthUseCase:
    """Assemble CheckSystemHealthUseCase with PostgreSQL health adapter."""
    db_adapter = _get_postgres_health_adapter(settings.database_url)
    effective = resolve_effective_profile_for_settings(settings)
    return CheckSystemHealthUseCase(
        db_health_port=db_adapter,
        chat_config=effective.chat,
        embedding_config=effective.embedding,
    )


def get_check_ai_provider_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> CheckAIProviderUseCase:
    """Assemble CheckAIProviderUseCase with the OpenAI-compatible chat adapter."""
    effective = resolve_effective_profile_for_settings(settings)
    chat_adapter = OpenAICompatibleChatAdapter(config=effective.chat)
    return CheckAIProviderUseCase(
        chat_model_port=chat_adapter,
        chat_config=effective.chat,
        embedding_config=effective.embedding,
    )


def get_list_groups_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ListGroupsUseCase:
    """Assemble ListGroupsUseCase with PostgreSQL group repository."""
    return ListGroupsUseCase(
        group_repository=_get_group_repository(settings.database_url),
    )


def get_create_group_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> CreateGroupUseCase:
    """Assemble CreateGroupUseCase with PostgreSQL group repository."""
    return CreateGroupUseCase(
        group_repository=_get_group_repository(settings.database_url),
    )


def get_update_group_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> UpdateGroupUseCase:
    """Assemble UpdateGroupUseCase with group, note, and local Markdown storage ports."""
    return UpdateGroupUseCase(
        group_repository=_get_group_repository(settings.database_url),
        note_repository=_get_note_repository(settings.database_url),
        file_storage=_get_note_file_storage(settings.data_dir),
    )


def get_delete_group_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeleteGroupUseCase:
    """Assemble DeleteGroupUseCase with group, note, and local Markdown storage ports."""
    return DeleteGroupUseCase(
        group_repository=_get_group_repository(settings.database_url),
        note_repository=_get_note_repository(settings.database_url),
        file_storage=_get_note_file_storage(settings.data_dir),
    )


def get_create_note_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> CreateNoteUseCase:
    """Assemble CreateNoteUseCase with PostgreSQL and local Markdown storage."""
    return CreateNoteUseCase(
        repository=_get_note_repository(settings.database_url),
        file_storage=_get_note_file_storage(settings.data_dir),
        group_repository=_get_group_repository(settings.database_url),
    )


def get_list_notes_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ListNotesUseCase:
    """Assemble ListNotesUseCase with PostgreSQL repository."""
    return ListNotesUseCase(
        repository=_get_note_repository(settings.database_url),
        group_repository=_get_group_repository(settings.database_url),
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
        group_repository=_get_group_repository(settings.database_url),
    )


def get_delete_note_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeleteNoteUseCase:
    """Assemble DeleteNoteUseCase with PostgreSQL, notes storage, and imports storage."""
    return DeleteNoteUseCase(
        repository=_get_note_repository(settings.database_url),
        file_storage=_get_note_file_storage(settings.data_dir),
        import_storage=_get_import_file_storage(settings.data_dir),
    )


def get_index_document_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> IndexDocumentUseCase:
    """Assemble IndexDocumentUseCase with PostgreSQL repositories and embedding adapter."""
    effective = resolve_effective_profile_for_settings(settings)
    embedding_adapter = OpenAICompatibleEmbeddingAdapter(
        config=effective.embedding,
        timeout_seconds=60.0,
    )
    return IndexDocumentUseCase(
        note_repository=_get_note_repository(settings.database_url),
        chunk_repository=_get_chunk_repository(settings.database_url),
        embedding_port=embedding_adapter,
    )


def get_import_document_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ImportDocumentUseCase:
    """Assemble ImportDocumentUseCase with parser registry, local import storage, and indexer."""
    index_use_case = get_index_document_use_case(settings)
    return ImportDocumentUseCase(
        parser=_get_document_parser(),
        import_storage=_get_import_file_storage(settings.data_dir),
        note_repository=_get_note_repository(settings.database_url),
        index_use_case=index_use_case,
        group_repository=_get_group_repository(settings.database_url),
    )


def get_reindex_all_documents_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ReindexAllDocumentsUseCase:
    """Assemble ReindexAllDocumentsUseCase to rebuild vectors across all documents."""
    effective = resolve_effective_profile_for_settings(settings)
    embedding_adapter = OpenAICompatibleEmbeddingAdapter(
        config=effective.embedding,
        timeout_seconds=60.0,
    )
    index_use_case = IndexDocumentUseCase(
        note_repository=_get_note_repository(settings.database_url),
        chunk_repository=_get_chunk_repository(settings.database_url),
        embedding_port=embedding_adapter,
    )
    return ReindexAllDocumentsUseCase(
        note_repository=_get_note_repository(settings.database_url),
        chunk_repository=_get_chunk_repository(settings.database_url),
        index_use_case=index_use_case,
        embedding_port=embedding_adapter,
    )


def get_ask_rag_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AskRagUseCase:
    """Assemble AskRagUseCase with hybrid pgvector/tsvector retrieval and decoupled AI ports."""
    chunk_repo = _get_chunk_repository(settings.database_url)
    effective = resolve_effective_profile_for_settings(settings)
    chat_adapter = OpenAICompatibleChatAdapter(
        config=effective.chat,
        timeout_seconds=120.0,
    )
    embedding_adapter = OpenAICompatibleEmbeddingAdapter(
        config=effective.embedding,
        timeout_seconds=60.0,
    )
    return AskRagUseCase(
        chat_repository=_get_chat_repository(settings.database_url),
        chunk_repository=chunk_repo,
        hybrid_search=chunk_repo,
        embedding_port=embedding_adapter,
        chat_model=chat_adapter,
    )


def get_list_conversations_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ListConversationsUseCase:
    """Assemble ListConversationsUseCase with PostgreSQL chat repository."""
    return ListConversationsUseCase(
        chat_repository=_get_chat_repository(settings.database_url),
    )


def get_get_conversation_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> GetConversationUseCase:
    """Assemble GetConversationUseCase with PostgreSQL chat repository."""
    return GetConversationUseCase(
        chat_repository=_get_chat_repository(settings.database_url),
    )


def get_delete_conversation_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeleteConversationUseCase:
    """Assemble DeleteConversationUseCase with PostgreSQL chat repository."""
    return DeleteConversationUseCase(
        chat_repository=_get_chat_repository(settings.database_url),
    )


def _build_structured_learning_generator(
    settings: Settings,
) -> StructuredLearningGeneratorAdapter:
    effective = resolve_effective_profile_for_settings(settings)
    chat_adapter = OpenAICompatibleChatAdapter(
        config=effective.chat,
        timeout_seconds=120.0,
    )
    return StructuredLearningGeneratorAdapter(chat_model=chat_adapter, max_repair_retries=2)


def get_generate_quiz_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> GenerateQuizUseCase:
    """Assemble GenerateQuizUseCase with note/quiz repos and structured JSON generator."""
    return GenerateQuizUseCase(
        note_repository=_get_note_repository(settings.database_url),
        quiz_repository=_get_quiz_repository(settings.database_url),
        generator=_build_structured_learning_generator(settings),
    )


def get_list_quiz_sessions_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ListQuizSessionsUseCase:
    """Assemble ListQuizSessionsUseCase with PostgreSQL quiz repository."""
    return ListQuizSessionsUseCase(
        quiz_repository=_get_quiz_repository(settings.database_url),
    )


def get_get_quiz_session_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> GetQuizSessionUseCase:
    """Assemble GetQuizSessionUseCase with PostgreSQL quiz repository."""
    return GetQuizSessionUseCase(
        quiz_repository=_get_quiz_repository(settings.database_url),
    )


def get_submit_quiz_answer_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> SubmitQuizAnswerUseCase:
    """Assemble SubmitQuizAnswerUseCase with PostgreSQL quiz repository."""
    return SubmitQuizAnswerUseCase(
        quiz_repository=_get_quiz_repository(settings.database_url),
    )


def get_generate_flashcard_drafts_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> GenerateFlashcardDraftsUseCase:
    """Assemble GenerateFlashcardDraftsUseCase with note repo and structured JSON generator."""
    return GenerateFlashcardDraftsUseCase(
        note_repository=_get_note_repository(settings.database_url),
        generator=_build_structured_learning_generator(settings),
    )


def get_create_deck_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> CreateDeckUseCase:
    """Assemble CreateDeckUseCase with study deck and flashcard repositories."""
    return CreateDeckUseCase(
        deck_repository=_get_study_deck_repository(settings.database_url),
        flashcard_repository=_get_flashcard_repository(settings.database_url),
    )


def get_list_decks_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ListDecksUseCase:
    """Assemble ListDecksUseCase with study deck and flashcard repositories."""
    return ListDecksUseCase(
        deck_repository=_get_study_deck_repository(settings.database_url),
        flashcard_repository=_get_flashcard_repository(settings.database_url),
    )


def get_get_deck_detail_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> GetDeckDetailUseCase:
    """Assemble GetDeckDetailUseCase with study deck and flashcard repositories."""
    return GetDeckDetailUseCase(
        deck_repository=_get_study_deck_repository(settings.database_url),
        flashcard_repository=_get_flashcard_repository(settings.database_url),
    )


def get_delete_deck_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeleteDeckUseCase:
    """Assemble DeleteDeckUseCase with PostgreSQL study deck repository."""
    return DeleteDeckUseCase(
        deck_repository=_get_study_deck_repository(settings.database_url),
    )


def get_add_flashcards_to_deck_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AddFlashcardsToDeckUseCase:
    """Assemble AddFlashcardsToDeckUseCase with study deck and flashcard repositories."""
    return AddFlashcardsToDeckUseCase(
        deck_repository=_get_study_deck_repository(settings.database_url),
        flashcard_repository=_get_flashcard_repository(settings.database_url),
    )


def get_update_flashcard_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> UpdateFlashcardUseCase:
    """Assemble UpdateFlashcardUseCase with PostgreSQL flashcard repository."""
    return UpdateFlashcardUseCase(
        flashcard_repository=_get_flashcard_repository(settings.database_url),
    )


def get_delete_flashcard_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> DeleteFlashcardUseCase:
    """Assemble DeleteFlashcardUseCase with PostgreSQL flashcard repository."""
    return DeleteFlashcardUseCase(
        flashcard_repository=_get_flashcard_repository(settings.database_url),
    )


def get_get_due_flashcards_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> GetDueFlashcardsUseCase:
    """Assemble GetDueFlashcardsUseCase with study deck and flashcard repositories."""
    return GetDueFlashcardsUseCase(
        deck_repository=_get_study_deck_repository(settings.database_url),
        flashcard_repository=_get_flashcard_repository(settings.database_url),
    )


def get_review_flashcard_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ReviewFlashcardUseCase:
    """Assemble ReviewFlashcardUseCase with PostgreSQL flashcard repository."""
    return ReviewFlashcardUseCase(
        flashcard_repository=_get_flashcard_repository(settings.database_url),
    )


def get_knowledge_graph_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> GetKnowledgeGraphUseCase:
    """Assemble GetKnowledgeGraphUseCase with note and PostgreSQL graph repositories."""
    graph_repo = _get_graph_repository(settings.database_url)
    return GetKnowledgeGraphUseCase(
        note_repository=_get_note_repository(settings.database_url),
        vector_read_port=graph_repo,
        semantic_cache_port=graph_repo,
        group_repository=_get_group_repository(settings.database_url),
    )


def get_rebuild_semantic_graph_cache_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> RebuildSemanticGraphCacheUseCase:
    """Assemble RebuildSemanticGraphCacheUseCase with PostgreSQL graph repository."""
    graph_repo = _get_graph_repository(settings.database_url)
    return RebuildSemanticGraphCacheUseCase(
        vector_read_port=graph_repo,
        semantic_cache_port=graph_repo,
    )


def get_export_backup_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ExportBackupUseCase:
    """Assemble ExportBackupUseCase with PostgreSQL snapshot and local user file archive ports."""
    return ExportBackupUseCase(
        backup_data_port=_get_backup_repository(settings.database_url),
        backup_files_port=_get_backup_file_storage(settings.data_dir),
    )


def get_import_backup_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ImportBackupUseCase:
    """Assemble ImportBackupUseCase with transactional restore and optional reindex."""
    return ImportBackupUseCase(
        backup_data_port=_get_backup_repository(settings.database_url),
        backup_files_port=_get_backup_file_storage(settings.data_dir),
        reindex_use_case=get_reindex_all_documents_use_case(settings),
        rebuild_graph_use_case=get_rebuild_semantic_graph_cache_use_case(settings),
        safety_backup_port=LocalSafetyBackupStorage(data_dir=Path(settings.data_dir)),
        limits=ArchiveLimits(
            max_entries=settings.max_backup_entries,
            max_entry_bytes=megabytes(settings.max_backup_uncompressed_mb),
            max_total_bytes=megabytes(settings.max_backup_uncompressed_mb),
        ),
    )


def get_ai_settings_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> GetAISettingsUseCase:
    """Assemble GetAISettingsUseCase backed by local runtime override store and `.env` defaults."""
    return GetAISettingsUseCase(
        settings_store=_get_runtime_settings_store(settings.data_dir),
        env_default_profile=_build_env_default_profile(settings),
    )


def get_update_ai_settings_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> UpdateAISettingsUseCase:
    """Assemble UpdateAISettingsUseCase to persist local runtime overrides."""
    return UpdateAISettingsUseCase(
        settings_store=_get_runtime_settings_store(settings.data_dir),
        env_default_profile=_build_env_default_profile(settings),
    )


def get_reset_ai_settings_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ResetAISettingsUseCase:
    """Assemble ResetAISettingsUseCase to restore `.env` defaults."""
    return ResetAISettingsUseCase(
        settings_store=_get_runtime_settings_store(settings.data_dir),
        env_default_profile=_build_env_default_profile(settings),
    )


def get_test_ai_connection_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> TestAIConnectionUseCase:
    """Assemble TestAIConnectionUseCase with an OpenAI-compatible chat adapter factory."""
    return TestAIConnectionUseCase(
        settings_store=_get_runtime_settings_store(settings.data_dir),
        env_default_profile=_build_env_default_profile(settings),
        chat_adapter_factory=lambda config: OpenAICompatibleChatAdapter(
            config=config,
            timeout_seconds=10.0,
        ),
    )


@dataclass(frozen=True)
class AuthServices:
    """Authentication services of one application instance."""

    login: LoginUseCase
    tokens: SessionTokenPort


def build_auth_services(settings: Settings) -> AuthServices | None:
    """Wire authentication, or return None when it is disabled."""
    credentials = settings.to_auth_credentials()
    if credentials is None:
        return None
    tokens = HmacSessionTokens(credentials)
    login = LoginUseCase(credentials=credentials, tokens=tokens, throttle=LoginThrottle())
    return AuthServices(login=login, tokens=tokens)


def get_auth_services(request: Request) -> AuthServices | None:
    """Provide the services built by create_app, shared by every request."""
    return request.app.state.auth
