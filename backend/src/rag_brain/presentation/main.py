"""FastAPI application factory with CORS and domain exception translation."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from rag_brain.domain.exceptions import (
    BackupRestoreFailedError,
    ConfigurationError,
    ConversationNotFoundError,
    DeckNotFoundError,
    DomainError,
    EmbeddingDimensionMismatchError,
    EmbeddingModelMismatchError,
    EmptyDocumentContentError,
    FlashcardNotFoundError,
    GroupAlreadyExistsError,
    GroupNotFoundError,
    InsufficientStudyMaterialError,
    InvalidBackupArchiveError,
    InvalidCredentialsError,
    InvalidGroupError,
    InvalidNoteError,
    NoteNotFoundError,
    PayloadTooLargeError,
    ProtectedGroupError,
    ProviderConnectionError,
    QuizNotFoundError,
    StructuredGenerationError,
    TooManyLoginAttemptsError,
    UnsupportedFileFormatError,
)
from rag_brain.infrastructure.config.settings import Settings
from rag_brain.presentation.auth_middleware import AuthenticationMiddleware
from rag_brain.presentation.dependencies import build_auth_services, get_settings
from rag_brain.presentation.routers.auth import router as auth_router
from rag_brain.presentation.routers.backup import router as backup_router
from rag_brain.presentation.routers.chat import router as chat_router
from rag_brain.presentation.routers.documents import router as documents_router
from rag_brain.presentation.routers.graph import router as graph_router
from rag_brain.presentation.routers.groups import router as groups_router
from rag_brain.presentation.routers.health import router as health_router
from rag_brain.presentation.routers.learning import router as learning_router
from rag_brain.presentation.routers.notes import router as notes_router
from rag_brain.presentation.routers.settings import router as settings_router


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()

    app = FastAPI(
        title="Second Brain RAG API",
        version="0.1.0",
        description="Local-first Second Brain and active learning backend.",
    )

    auth = build_auth_services(resolved_settings)
    app.state.auth = auth
    if auth is not None:
        app.add_middleware(
            AuthenticationMiddleware,
            tokens=auth.tokens,
            trusted_origins=resolved_settings.cors_origin_list(),
        )

    # Added last so it is outermost: 401 responses also need the CORS headers.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origin_list(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        # Same body as FastAPI's default minus `input`: it would echo passwords and API keys,
        # and values such as lone surrogates or NaN cannot be serialized back.
        errors = [
            {key: value for key, value in error.items() if key != "input"}
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})

    @app.exception_handler(ConfigurationError)
    async def handle_configuration_error(
        _request: Request,
        exc: ConfigurationError,
    ) -> JSONResponse:
        return JSONResponse(status_code=500, content={"detail": str(exc)})

    @app.exception_handler(ProviderConnectionError)
    async def handle_provider_connection_error(
        _request: Request,
        exc: ProviderConnectionError,
    ) -> JSONResponse:
        return JSONResponse(status_code=502, content={"detail": str(exc)})

    @app.exception_handler(EmbeddingDimensionMismatchError)
    async def handle_embedding_dimension_error(
        _request: Request,
        exc: EmbeddingDimensionMismatchError,
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(EmbeddingModelMismatchError)
    async def handle_embedding_model_mismatch_error(
        _request: Request,
        exc: EmbeddingModelMismatchError,
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(UnsupportedFileFormatError)
    async def handle_unsupported_file_format_error(
        _request: Request,
        exc: UnsupportedFileFormatError,
    ) -> JSONResponse:
        return JSONResponse(status_code=415, content={"detail": str(exc)})

    @app.exception_handler(EmptyDocumentContentError)
    async def handle_empty_document_content_error(
        _request: Request,
        exc: EmptyDocumentContentError,
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(NoteNotFoundError)
    async def handle_note_not_found_error(
        _request: Request,
        exc: NoteNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(ConversationNotFoundError)
    async def handle_conversation_not_found_error(
        _request: Request,
        exc: ConversationNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(DeckNotFoundError)
    async def handle_deck_not_found_error(
        _request: Request,
        exc: DeckNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(FlashcardNotFoundError)
    async def handle_flashcard_not_found_error(
        _request: Request,
        exc: FlashcardNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(QuizNotFoundError)
    async def handle_quiz_not_found_error(
        _request: Request,
        exc: QuizNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(InsufficientStudyMaterialError)
    async def handle_insufficient_study_material_error(
        _request: Request,
        exc: InsufficientStudyMaterialError,
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(StructuredGenerationError)
    async def handle_structured_generation_error(
        _request: Request,
        exc: StructuredGenerationError,
    ) -> JSONResponse:
        return JSONResponse(status_code=502, content={"detail": str(exc)})

    @app.exception_handler(InvalidNoteError)
    async def handle_invalid_note_error(
        _request: Request,
        exc: InvalidNoteError,
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(GroupNotFoundError)
    async def handle_group_not_found_error(
        _request: Request,
        exc: GroupNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(GroupAlreadyExistsError)
    async def handle_group_already_exists_error(
        _request: Request,
        exc: GroupAlreadyExistsError,
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(InvalidGroupError)
    async def handle_invalid_group_error(
        _request: Request,
        exc: InvalidGroupError,
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(ProtectedGroupError)
    async def handle_protected_group_error(
        _request: Request,
        exc: ProtectedGroupError,
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(InvalidBackupArchiveError)
    async def handle_invalid_backup_archive_error(
        _request: Request,
        exc: InvalidBackupArchiveError,
    ) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(BackupRestoreFailedError)
    async def handle_backup_restore_failed_error(
        _request: Request,
        exc: BackupRestoreFailedError,
    ) -> JSONResponse:
        return JSONResponse(status_code=500, content={"detail": str(exc)})

    @app.exception_handler(PayloadTooLargeError)
    async def handle_payload_too_large_error(
        _request: Request,
        exc: PayloadTooLargeError,
    ) -> JSONResponse:
        return JSONResponse(status_code=413, content={"detail": str(exc)})

    @app.exception_handler(InvalidCredentialsError)
    async def handle_invalid_credentials_error(
        _request: Request,
        exc: InvalidCredentialsError,
    ) -> JSONResponse:
        return JSONResponse(status_code=401, content={"detail": str(exc)})

    @app.exception_handler(TooManyLoginAttemptsError)
    async def handle_too_many_login_attempts_error(
        _request: Request,
        exc: TooManyLoginAttemptsError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=429,
            content={"detail": str(exc)},
            headers={"Retry-After": str(exc.retry_after_seconds)},
        )

    @app.exception_handler(DomainError)
    async def handle_domain_error(
        _request: Request,
        exc: DomainError,
    ) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    app.include_router(auth_router)
    app.include_router(health_router)
    app.include_router(groups_router)
    app.include_router(notes_router)
    app.include_router(documents_router)
    app.include_router(chat_router)
    app.include_router(learning_router)
    app.include_router(graph_router)
    app.include_router(backup_router)
    app.include_router(settings_router)
    return app


app = create_app()
