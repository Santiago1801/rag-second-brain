"""FastAPI application factory with CORS and domain exception translation."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from rag_brain.domain.exceptions import (
    ConfigurationError,
    ConversationNotFoundError,
    DomainError,
    EmbeddingDimensionMismatchError,
    EmbeddingModelMismatchError,
    EmptyDocumentContentError,
    InvalidNoteError,
    NoteNotFoundError,
    ProviderConnectionError,
    UnsupportedFileFormatError,
)
from rag_brain.infrastructure.config.settings import Settings
from rag_brain.presentation.dependencies import get_settings
from rag_brain.presentation.routers.chat import router as chat_router
from rag_brain.presentation.routers.documents import router as documents_router
from rag_brain.presentation.routers.health import router as health_router
from rag_brain.presentation.routers.notes import router as notes_router


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()

    app = FastAPI(
        title="Second Brain RAG API",
        version="0.1.0",
        description="Local-first Second Brain and active learning backend.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origin_list(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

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

    @app.exception_handler(InvalidNoteError)
    async def handle_invalid_note_error(
        _request: Request,
        exc: InvalidNoteError,
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(DomainError)
    async def handle_domain_error(
        _request: Request,
        exc: DomainError,
    ) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    app.include_router(health_router)
    app.include_router(notes_router)
    app.include_router(documents_router)
    app.include_router(chat_router)
    return app


app = create_app()
