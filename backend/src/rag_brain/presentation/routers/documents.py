"""HTTP router for external document import and vector/full-text indexing."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status

from rag_brain.application.use_cases.ingestion import (
    ImportDocumentUseCase,
    IndexDocumentUseCase,
    ReindexAllDocumentsUseCase,
)
from rag_brain.domain.entities.note import DEFAULT_GROUP_NAME
from rag_brain.infrastructure.config.settings import Settings
from rag_brain.presentation.dependencies import (
    get_import_document_use_case,
    get_index_document_use_case,
    get_reindex_all_documents_use_case,
    get_settings,
)
from rag_brain.presentation.schemas.rag import (
    ImportDocumentResponse,
    IndexDocumentResponse,
    ReindexAllResponse,
)
from rag_brain.presentation.uploads import megabytes, read_upload_limited

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


def _parse_tags_csv(raw_tags: str) -> list[str]:
    return [part.strip() for part in raw_tags.split(",") if part.strip()]


@router.post(
    "/import",
    response_model=ImportDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def import_document(
    file: Annotated[UploadFile, File(description="Document file (.md, .txt, .pdf, or .docx)")],
    use_case: Annotated[ImportDocumentUseCase, Depends(get_import_document_use_case)],
    settings: Annotated[Settings, Depends(get_settings)],
    group_name: Annotated[str, Form()] = DEFAULT_GROUP_NAME,
    tags: Annotated[str, Form()] = "",
    auto_index: Annotated[bool, Form()] = True,
) -> ImportDocumentResponse:
    """Import a `.md`, `.txt`, `.pdf`, or `.docx` file into `data/imports/` and index it."""
    raw_bytes = await read_upload_limited(file, megabytes(settings.max_document_upload_mb))
    filename = file.filename or "untitled"
    result = use_case.execute(
        filename=filename,
        raw_bytes=raw_bytes,
        group_name=group_name,
        tags=_parse_tags_csv(tags),
        auto_index=auto_index,
    )
    return ImportDocumentResponse.from_domain(result)


@router.post("/{document_id}/index", response_model=IndexDocumentResponse)
def index_document(
    document_id: str,
    use_case: Annotated[IndexDocumentUseCase, Depends(get_index_document_use_case)],
    force: Annotated[bool, Query(description="Force re-chunking and re-embedding")] = False,
) -> IndexDocumentResponse:
    """Chunk, embed, and store vectors/tsvector for a single document."""
    result = use_case.execute(document_id, force=force)
    return IndexDocumentResponse.from_domain(result)


@router.post("/reindex", response_model=ReindexAllResponse)
def reindex_all_documents(
    use_case: Annotated[ReindexAllDocumentsUseCase, Depends(get_reindex_all_documents_use_case)],
    force: Annotated[
        bool,
        Query(description="Clear existing chunks before rebuilding with current embedding model"),
    ] = True,
) -> ReindexAllResponse:
    """Rebuild the vector and full-text index across all stored documents."""
    result = use_case.execute(force=force)
    return ReindexAllResponse.from_domain(result)
