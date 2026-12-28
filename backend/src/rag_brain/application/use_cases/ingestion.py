"""Application use cases for document import, chunking, embedding, and reindexing."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import PurePosixPath

from rag_brain.application.use_cases.groups import resolve_catalog_group_name
from rag_brain.domain.entities.chunk import DocumentChunk
from rag_brain.domain.entities.note import DocumentSourceType, IndexingStatus, Note
from rag_brain.domain.exceptions import (
    DomainError,
    EmbeddingDimensionMismatchError,
    EmbeddingModelMismatchError,
    EmptyDocumentContentError,
    NoteNotFoundError,
    ProviderConnectionError,
    UnsupportedFileFormatError,
)
from rag_brain.domain.ports.ai_ports import EmbeddingPort
from rag_brain.domain.ports.group_port import GroupRepositoryPort
from rag_brain.domain.ports.note_ports import NoteRepositoryPort
from rag_brain.domain.ports.rag_ports import (
    ChunkRepositoryPort,
    DocumentParserPort,
    ImportedFileStoragePort,
)
from rag_brain.domain.services.chunking import chunk_document_text

MIN_NON_WHITESPACE_CHARS = 20


def _extract_extension(filename: str) -> str:
    normalized = filename.replace("\\", "/").strip()
    return PurePosixPath(normalized).suffix.lower()


def _derive_title_from_filename(filename: str) -> str:
    normalized = filename.replace("\\", "/").strip()
    stem = PurePosixPath(normalized).stem
    cleaned = " ".join(stem.replace("_", " ").replace("-", " ").split())
    return cleaned or "Imported Document"


@dataclass(frozen=True, slots=True)
class IndexDocumentResult:
    """Summary returned after indexing a single document."""

    document_id: str
    chunks_indexed: int
    embedding_model: str
    embedding_dimensions: int
    skipped: bool = False


@dataclass(frozen=True, slots=True)
class ImportDocumentResult:
    """Result returned after importing and optionally indexing an uploaded file."""

    document: Note
    chunks_indexed: int
    embedding_model: str | None
    embedding_dimensions: int | None
    indexing_warning: str | None


@dataclass(frozen=True, slots=True)
class ReindexDocumentItem:
    """Per-document status entry produced during a full reindex run."""

    document_id: str
    title: str
    status: str
    chunks_indexed: int
    error: str | None = None


@dataclass(frozen=True, slots=True)
class ReindexAllResult:
    """Aggregate summary for ReindexAllDocumentsUseCase."""

    total_documents: int
    indexed_documents: int
    failed_documents: int
    total_chunks: int
    embedding_model: str
    embedding_dimensions: int
    results: tuple[ReindexDocumentItem, ...]


class IndexDocumentUseCase:
    """Chunk, embed, and persist vector/full-text chunks for a single document."""

    def __init__(
        self,
        note_repository: NoteRepositoryPort,
        chunk_repository: ChunkRepositoryPort,
        embedding_port: EmbeddingPort,
    ) -> None:
        self._note_repository = note_repository
        self._chunk_repository = chunk_repository
        self._embedding_port = embedding_port

    def execute(self, document_id: str, *, force: bool = False) -> IndexDocumentResult:
        document = self._note_repository.get_by_id(document_id)
        if document is None:
            raise NoteNotFoundError(document_id)

        active_meta = self._chunk_repository.get_active_embedding_metadata()
        if active_meta is not None:
            indexed_model, indexed_dims = active_meta
            if (
                indexed_model != self._embedding_port.model_name
                or indexed_dims != self._embedding_port.dimensions
            ):
                raise EmbeddingModelMismatchError(
                    indexed_model=indexed_model,
                    indexed_dimensions=indexed_dims,
                    configured_model=self._embedding_port.model_name,
                    configured_dimensions=self._embedding_port.dimensions,
                )

        if not force and document.indexing_status == IndexingStatus.INDEXED:
            return IndexDocumentResult(
                document_id=document.id,
                chunks_indexed=0,
                embedding_model=self._embedding_port.model_name,
                embedding_dimensions=self._embedding_port.dimensions,
                skipped=True,
            )

        is_markdown = (
            document.source_type == DocumentSourceType.NOTE
            or document.file_path.lower().endswith(".md")
        )
        drafts = chunk_document_text(document.content, is_markdown=is_markdown)
        if not drafts:
            failed_doc = replace(document, indexing_status=IndexingStatus.FAILED)
            self._note_repository.save(failed_doc)
            raise EmptyDocumentContentError(document.title)

        try:
            vectors = self._embedding_port.embed_texts([draft.text_to_embed for draft in drafts])
            if len(vectors) != len(drafts):
                raise ProviderConnectionError(
                    f"Embedding provider returned {len(vectors)} vectors for {len(drafts)} chunks."
                )

            chunks = [
                DocumentChunk(
                    id=str(uuid.uuid4()),
                    document_id=document.id,
                    chunk_index=draft.chunk_index,
                    section_title=draft.section_title,
                    content=draft.content,
                    token_estimate=draft.token_estimate,
                    embedding_model=self._embedding_port.model_name,
                    embedding_dimensions=self._embedding_port.dimensions,
                    embedding=tuple(float(v) for v in vector),
                )
                for draft, vector in zip(drafts, vectors, strict=True)
            ]
            stored_count = self._chunk_repository.replace_document_chunks(document.id, chunks)
        except Exception:
            failed_doc = replace(document, indexing_status=IndexingStatus.FAILED)
            self._note_repository.save(failed_doc)
            raise

        indexed_doc = replace(document, indexing_status=IndexingStatus.INDEXED)
        self._note_repository.save(indexed_doc)
        return IndexDocumentResult(
            document_id=document.id,
            chunks_indexed=stored_count,
            embedding_model=self._embedding_port.model_name,
            embedding_dimensions=self._embedding_port.dimensions,
        )


class ImportDocumentUseCase:
    """Validate, extract text, store raw file in `data/imports/`, persist, and index."""

    def __init__(
        self,
        parser: DocumentParserPort,
        import_storage: ImportedFileStoragePort,
        note_repository: NoteRepositoryPort,
        index_use_case: IndexDocumentUseCase,
        group_repository: GroupRepositoryPort | None = None,
    ) -> None:
        self._parser = parser
        self._import_storage = import_storage
        self._note_repository = note_repository
        self._index_use_case = index_use_case
        self._group_repository = group_repository

    def execute(
        self,
        *,
        filename: str,
        raw_bytes: bytes,
        group_name: str | None = None,
        tags: Iterable[str] = (),
        auto_index: bool = True,
    ) -> ImportDocumentResult:
        resolved_group = resolve_catalog_group_name(group_name, self._group_repository)
        extension = _extract_extension(filename)
        supported = self._parser.supported_extensions()
        if extension not in supported:
            raise UnsupportedFileFormatError(extension, tuple(sorted(supported)))

        extracted_text = self._parser.extract_text(filename, raw_bytes)
        non_ws_count = len("".join(extracted_text.split()))
        if non_ws_count < MIN_NON_WHITESPACE_CHARS:
            raise EmptyDocumentContentError(filename)

        document_id = str(uuid.uuid4())
        title = _derive_title_from_filename(filename)
        relative_path = self._import_storage.save_import(document_id, filename, raw_bytes)

        document = Note.create_imported(
            document_id=document_id,
            title=title,
            content=extracted_text,
            file_path=relative_path,
            group_name=resolved_group,
            tags=tags,
        )

        try:
            saved = self._note_repository.save(document)
        except Exception:
            try:
                self._import_storage.delete_import(relative_path)
            except Exception:
                pass
            raise

        if not auto_index:
            return ImportDocumentResult(
                document=saved,
                chunks_indexed=0,
                embedding_model=None,
                embedding_dimensions=None,
                indexing_warning=None,
            )

        try:
            index_result = self._index_use_case.execute(saved.id, force=True)
        except (
            ProviderConnectionError,
            EmbeddingModelMismatchError,
            EmbeddingDimensionMismatchError,
        ) as exc:
            failed_doc = self._note_repository.get_by_id(saved.id)
            if failed_doc is None or failed_doc.indexing_status != IndexingStatus.FAILED:
                failed_doc = self._note_repository.save(
                    replace(saved, indexing_status=IndexingStatus.FAILED)
                )
            return ImportDocumentResult(
                document=failed_doc,
                chunks_indexed=0,
                embedding_model=None,
                embedding_dimensions=None,
                indexing_warning=str(exc),
            )

        refreshed = self._note_repository.get_by_id(saved.id) or replace(
            saved, indexing_status=IndexingStatus.INDEXED
        )
        return ImportDocumentResult(
            document=refreshed,
            chunks_indexed=index_result.chunks_indexed,
            embedding_model=index_result.embedding_model,
            embedding_dimensions=index_result.embedding_dimensions,
            indexing_warning=None,
        )


class ReindexAllDocumentsUseCase:
    """Rebuild vector and lexical chunks across all stored notes and imports."""

    def __init__(
        self,
        note_repository: NoteRepositoryPort,
        chunk_repository: ChunkRepositoryPort,
        index_use_case: IndexDocumentUseCase,
        embedding_port: EmbeddingPort,
    ) -> None:
        self._note_repository = note_repository
        self._chunk_repository = chunk_repository
        self._index_use_case = index_use_case
        self._embedding_port = embedding_port

    def execute(self, *, force: bool = True) -> ReindexAllResult:
        if force:
            self._chunk_repository.delete_all_chunks()

        documents = self._note_repository.list_all()
        items: list[ReindexDocumentItem] = []
        indexed_count = 0
        failed_count = 0
        total_chunks = 0

        for doc in documents:
            if not force and doc.indexing_status == IndexingStatus.INDEXED:
                items.append(
                    ReindexDocumentItem(
                        document_id=doc.id,
                        title=doc.title,
                        status="skipped",
                        chunks_indexed=0,
                    )
                )
                continue

            try:
                result = self._index_use_case.execute(doc.id, force=force)
                indexed_count += 1
                total_chunks += result.chunks_indexed
                items.append(
                    ReindexDocumentItem(
                        document_id=doc.id,
                        title=doc.title,
                        status="indexed",
                        chunks_indexed=result.chunks_indexed,
                    )
                )
            except DomainError as exc:
                failed_count += 1
                items.append(
                    ReindexDocumentItem(
                        document_id=doc.id,
                        title=doc.title,
                        status="failed",
                        chunks_indexed=0,
                        error=str(exc),
                    )
                )

        return ReindexAllResult(
            total_documents=len(documents),
            indexed_documents=indexed_count,
            failed_documents=failed_count,
            total_chunks=total_chunks,
            embedding_model=self._embedding_port.model_name,
            embedding_dimensions=self._embedding_port.dimensions,
            results=tuple(items),
        )
