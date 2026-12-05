"""Composition root wiring infrastructure adapters into application use cases."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session, sessionmaker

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
from rag_brain.infrastructure.ai.openai_compatible_adapter import (
    OpenAICompatibleChatAdapter,
    OpenAICompatibleEmbeddingAdapter,
)
from rag_brain.infrastructure.ai.structured_learning_adapter import (
    StructuredLearningGeneratorAdapter,
)
from rag_brain.infrastructure.config.settings import Settings
from rag_brain.infrastructure.db.postgres_chat_repository import PostgresChatRepository
from rag_brain.infrastructure.db.postgres_chunk_repository import PostgresChunkRepository
from rag_brain.infrastructure.db.postgres_graph_repository import PostgresGraphRepository
from rag_brain.infrastructure.db.postgres_health import PostgresHealthAdapter
from rag_brain.infrastructure.db.postgres_learning_repository import (
    PostgresFlashcardRepository,
    PostgresQuizRepository,
    PostgresStudyDeckRepository,
)
from rag_brain.infrastructure.db.postgres_note_repository import PostgresNoteRepository
from rag_brain.infrastructure.db.session import create_session_factory
from rag_brain.infrastructure.parsers.document_parsers import DocumentParserRegistry
from rag_brain.infrastructure.storage.local_import_storage import LocalImportStorage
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
    embedding_adapter = OpenAICompatibleEmbeddingAdapter(
        config=settings.to_embedding_config(),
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
    )


def get_reindex_all_documents_use_case(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ReindexAllDocumentsUseCase:
    """Assemble ReindexAllDocumentsUseCase to rebuild vectors across all documents."""
    embedding_adapter = OpenAICompatibleEmbeddingAdapter(
        config=settings.to_embedding_config(),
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
    chat_adapter = OpenAICompatibleChatAdapter(
        config=settings.to_chat_config(),
        timeout_seconds=120.0,
    )
    embedding_adapter = OpenAICompatibleEmbeddingAdapter(
        config=settings.to_embedding_config(),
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
    chat_adapter = OpenAICompatibleChatAdapter(
        config=settings.to_chat_config(),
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
