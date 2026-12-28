"""Unit tests for RAG ingestion, indexing, reindexing, and cited chat use cases."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from rag_brain.application.use_cases.chat import (
    AskRagUseCase,
    DeleteConversationUseCase,
    GetConversationUseCase,
    ListConversationsUseCase,
)
from rag_brain.application.use_cases.ingestion import (
    ImportDocumentUseCase,
    IndexDocumentUseCase,
    ReindexAllDocumentsUseCase,
)
from rag_brain.application.use_cases.notes import DeleteNoteUseCase
from rag_brain.domain.entities.chat import ChatConversation, ChatMessage, ChatRole
from rag_brain.domain.entities.chunk import DocumentChunk, SearchHit
from rag_brain.domain.entities.note import DocumentSourceType, IndexingStatus, Note
from rag_brain.domain.exceptions import (
    ConversationNotFoundError,
    EmbeddingModelMismatchError,
    EmptyDocumentContentError,
    NoteNotFoundError,
    ProviderConnectionError,
    UnsupportedFileFormatError,
)
from rag_brain.domain.ports.ai_ports import ChatMessage as LLMChatMessage
from rag_brain.presentation.main import create_app
from rag_brain.presentation.schemas.rag import AskRagRequest


class _FakeNoteRepo:
    def __init__(self, *, fail_on_save: bool = False) -> None:
        self.items: dict[str, Note] = {}
        self.fail_on_save = fail_on_save

    def save(self, note: Note) -> Note:
        if self.fail_on_save:
            raise RuntimeError("Simulated DB error")
        self.items[note.id] = note
        return note

    def get_by_id(self, note_id: str) -> Note | None:
        return self.items.get(note_id)

    def list_all(
        self,
        *,
        group_name: str | None = None,
        tag: str | None = None,
    ) -> list[Note]:
        rows = list(self.items.values())
        if group_name is not None:
            rows = [n for n in rows if n.group_name == group_name]
        if tag is not None:
            rows = [n for n in rows if tag in n.tags]
        return rows

    def delete(self, note_id: str) -> bool:
        return self.items.pop(note_id, None) is not None


class _FakeNoteFileStorage:
    def __init__(self) -> None:
        self.deleted: list[str] = []

    def write_note(self, note: Note) -> str:
        return note.file_path

    def read_note(self, relative_path: str) -> str:
        return ""

    def delete_note(self, relative_path: str) -> None:
        self.deleted.append(relative_path)


class _FakeImportStorage:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    def save_import(self, document_id: str, filename: str, raw_bytes: bytes) -> str:
        rel = f"imports/{document_id[:8]}-{filename}"
        self.files[rel] = raw_bytes
        return rel

    def delete_import(self, relative_path: str) -> None:
        self.files.pop(relative_path, None)


class _FakeParser:
    def __init__(self, text_by_filename: dict[str, str] | None = None) -> None:
        self._overrides = text_by_filename or {}

    def supported_extensions(self) -> frozenset[str]:
        return frozenset({".md", ".txt", ".pdf"})

    def extract_text(self, filename: str, raw_bytes: bytes) -> str:
        if filename in self._overrides:
            return self._overrides[filename]
        return raw_bytes.decode("utf-8")


class _FakeEmbeddingPort:
    def __init__(
        self,
        *,
        model_name: str = "nomic-embed-text-v1.5",
        dimensions: int = 3,
        offline: bool = False,
    ) -> None:
        self._model_name = model_name
        self._dimensions = dimensions
        self.offline = offline
        self.calls: list[list[str]] = []

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimensions(self) -> int:
        return self._dimensions

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        if self.offline:
            raise ProviderConnectionError("LM Studio is offline")
        self.calls.append(list(texts))
        return [[0.1 * (i + 1)] * self._dimensions for i in range(len(texts))]


class _FakeChunkRepo:
    def __init__(self) -> None:
        self.chunks_by_doc: dict[str, list[DocumentChunk]] = {}
        self.vector_hits: list[SearchHit] = []
        self.lexical_hits: list[SearchHit] = []
        self.last_vector_filter: tuple[str | None, Sequence[str] | None] | None = None
        self.last_lexical_filter: tuple[str | None, Sequence[str] | None] | None = None

    def replace_document_chunks(
        self,
        document_id: str,
        chunks: Sequence[DocumentChunk],
    ) -> int:
        self.chunks_by_doc[document_id] = list(chunks)
        return len(chunks)

    def delete_document_chunks(self, document_id: str) -> None:
        self.chunks_by_doc.pop(document_id, None)

    def delete_all_chunks(self) -> int:
        count = sum(len(v) for v in self.chunks_by_doc.values())
        self.chunks_by_doc.clear()
        return count

    def get_active_embedding_metadata(self) -> tuple[str, int] | None:
        for chunk_list in self.chunks_by_doc.values():
            if chunk_list:
                first = chunk_list[0]
                return (first.embedding_model, first.embedding_dimensions)
        return None

    def search_vector(
        self,
        query_embedding: Sequence[float],
        *,
        top_k: int,
        group_name: str | None = None,
        document_ids: Sequence[str] | None = None,
    ) -> list[SearchHit]:
        self.last_vector_filter = (group_name, document_ids)
        hits = self.vector_hits
        if group_name:
            hits = [h for h in hits if h.group_name == group_name]
        if document_ids:
            allowed = set(document_ids)
            hits = [h for h in hits if h.document_id in allowed]
        return hits[:top_k]

    def search_lexical(
        self,
        query_text: str,
        *,
        top_k: int,
        group_name: str | None = None,
        document_ids: Sequence[str] | None = None,
    ) -> list[SearchHit]:
        self.last_lexical_filter = (group_name, document_ids)
        hits = self.lexical_hits
        if group_name:
            hits = [h for h in hits if h.group_name == group_name]
        if document_ids:
            allowed = set(document_ids)
            hits = [h for h in hits if h.document_id in allowed]
        return hits[:top_k]


class _FakeChatModel:
    def __init__(
        self,
        reply: str = "pgvector combines cosine search with RRF [1].",
        *,
        offline: bool = False,
    ) -> None:
        self.reply = reply
        self.offline = offline
        self.received_messages: list[LLMChatMessage] = []

    def generate_reply(
        self,
        messages: Sequence[LLMChatMessage],
        *,
        temperature: float = 0.2,
    ) -> str:
        if self.offline:
            raise ProviderConnectionError("LM Studio chat model is offline")
        self.received_messages = list(messages)
        return self.reply

    def check_connection(self) -> tuple[str, ...]:
        return ("local-model",)


class _FakeChatRepo:
    def __init__(self) -> None:
        self.conversations: dict[str, ChatConversation] = {}
        self.messages: dict[str, list[ChatMessage]] = {}

    def create_conversation(self, conversation: ChatConversation) -> ChatConversation:
        self.conversations[conversation.id] = conversation
        self.messages.setdefault(conversation.id, [])
        return conversation

    def update_conversation(self, conversation: ChatConversation) -> ChatConversation:
        self.conversations[conversation.id] = conversation
        return conversation

    def get_conversation(self, conversation_id: str) -> ChatConversation | None:
        return self.conversations.get(conversation_id)

    def list_conversations(self) -> list[ChatConversation]:
        return sorted(self.conversations.values(), key=lambda c: c.updated_at, reverse=True)

    def add_message(self, message: ChatMessage) -> ChatMessage:
        self.messages.setdefault(message.conversation_id, []).append(message)
        return message

    def list_messages(self, conversation_id: str) -> list[ChatMessage]:
        return list(self.messages.get(conversation_id, []))

    def delete_conversation(self, conversation_id: str) -> bool:
        existed = self.conversations.pop(conversation_id, None) is not None
        self.messages.pop(conversation_id, None)
        return existed


def test_import_rejects_unsupported_extension_and_empty_scanned_pdf() -> None:
    note_repo = _FakeNoteRepo()
    import_storage = _FakeImportStorage()
    chunk_repo = _FakeChunkRepo()
    embedder = _FakeEmbeddingPort()
    index_uc = IndexDocumentUseCase(note_repo, chunk_repo, embedder)
    parser = _FakeParser({"scanned.pdf": "   \n  short  "})
    import_uc = ImportDocumentUseCase(parser, import_storage, note_repo, index_uc)

    with pytest.raises(UnsupportedFileFormatError):
        import_uc.execute(filename="slides.pptx", raw_bytes=b"binary")

    with pytest.raises(EmptyDocumentContentError):
        import_uc.execute(filename="scanned.pdf", raw_bytes=b"%PDF-empty")

    assert import_storage.files == {}
    assert note_repo.items == {}


def test_import_rolls_back_stored_file_when_db_save_fails() -> None:
    note_repo = _FakeNoteRepo(fail_on_save=True)
    import_storage = _FakeImportStorage()
    chunk_repo = _FakeChunkRepo()
    embedder = _FakeEmbeddingPort()
    index_uc = IndexDocumentUseCase(note_repo, chunk_repo, embedder)
    import_uc = ImportDocumentUseCase(_FakeParser(), import_storage, note_repo, index_uc)

    with pytest.raises(RuntimeError, match="Simulated DB error"):
        import_uc.execute(
            filename="guide.md",
            raw_bytes=b"# RAG Guide\n\nDetailed notes about hybrid search and embeddings.",
        )

    assert import_storage.files == {}


def test_import_keeps_document_when_ai_provider_is_offline() -> None:
    note_repo = _FakeNoteRepo()
    import_storage = _FakeImportStorage()
    chunk_repo = _FakeChunkRepo()
    embedder = _FakeEmbeddingPort(offline=True)
    index_uc = IndexDocumentUseCase(note_repo, chunk_repo, embedder)
    import_uc = ImportDocumentUseCase(_FakeParser(), import_storage, note_repo, index_uc)

    result = import_uc.execute(
        filename="architecture_notes.md",
        raw_bytes=b"# Hexagonal\n\nDomain layer has zero infrastructure dependencies.",
        group_name="Architecture",
        tags=["clean-arch"],
    )

    assert result.document.source_type == DocumentSourceType.IMPORT
    assert result.document.indexing_status == IndexingStatus.FAILED
    assert result.chunks_indexed == 0
    assert result.indexing_warning is not None
    assert "LM Studio is offline" in result.indexing_warning
    assert result.document.id in note_repo.items
    assert result.document.file_path in import_storage.files


def test_index_document_enforces_embedding_model_mismatch_and_reindex_recovers() -> None:
    note_repo = _FakeNoteRepo()
    chunk_repo = _FakeChunkRepo()
    note = Note.create(
        title="PostgreSQL Vectors",
        content="## pgvector\n\nStores dense embeddings alongside relational metadata.",
        group_name="Databases",
    )
    note_repo.save(note)

    embedder_v1 = _FakeEmbeddingPort(model_name="embed-v1", dimensions=3)
    index_v1 = IndexDocumentUseCase(note_repo, chunk_repo, embedder_v1)
    first_result = index_v1.execute(note.id)

    assert first_result.chunks_indexed == 1
    assert note_repo.items[note.id].indexing_status == IndexingStatus.INDEXED

    # Switching embedding model without full reindex raises EmbeddingModelMismatchError
    embedder_v2 = _FakeEmbeddingPort(model_name="embed-v2", dimensions=4)
    index_v2 = IndexDocumentUseCase(note_repo, chunk_repo, embedder_v2)
    with pytest.raises(EmbeddingModelMismatchError):
        index_v2.execute(note.id)

    # ReindexAllDocumentsUseCase(force=True) clears old vectors and rebuilds cleanly
    reindex_uc = ReindexAllDocumentsUseCase(note_repo, chunk_repo, index_v2, embedder_v2)
    summary = reindex_uc.execute(force=True)

    assert summary.total_documents == 1
    assert summary.indexed_documents == 1
    assert summary.failed_documents == 0
    assert summary.embedding_model == "embed-v2"
    assert summary.embedding_dimensions == 4
    assert chunk_repo.get_active_embedding_metadata() == ("embed-v2", 4)


def test_index_document_missing_raises_not_found() -> None:
    index_uc = IndexDocumentUseCase(_FakeNoteRepo(), _FakeChunkRepo(), _FakeEmbeddingPort())
    with pytest.raises(NoteNotFoundError):
        index_uc.execute("does-not-exist")


def test_index_document_skips_when_already_indexed_unless_forced() -> None:
    note_repo = _FakeNoteRepo()
    chunk_repo = _FakeChunkRepo()
    embedder = _FakeEmbeddingPort()
    note = Note.create(
        title="Idempotent Indexing",
        content="## Overview\n\nAlready indexed documents should not be re-embedded unless forced.",
        group_name="Architecture",
    )
    note_repo.save(note)

    index_uc = IndexDocumentUseCase(note_repo, chunk_repo, embedder)
    first = index_uc.execute(note.id)

    assert first.skipped is False
    assert first.chunks_indexed == 1
    assert len(embedder.calls) == 1
    original_chunks = list(chunk_repo.chunks_by_doc[note.id])

    second = index_uc.execute(note.id, force=False)

    assert second.skipped is True
    assert second.chunks_indexed == 0
    assert second.embedding_model == embedder.model_name
    assert second.embedding_dimensions == embedder.dimensions
    assert len(embedder.calls) == 1
    assert chunk_repo.chunks_by_doc[note.id] == original_chunks

    forced = index_uc.execute(note.id, force=True)

    assert forced.skipped is False
    assert forced.chunks_indexed == 1
    assert len(embedder.calls) == 2
    assert chunk_repo.chunks_by_doc[note.id][0].id != original_chunks[0].id


def test_index_document_embeds_the_section_title_but_stores_only_the_content() -> None:
    note_repo = _FakeNoteRepo()
    chunk_repo = _FakeChunkRepo()
    embedder = _FakeEmbeddingPort()
    note = Note.create(
        title="Business plan",
        content="Intro without heading.\n\n## Prices\n\n| Pyme | 6000 |",
        group_name="Work",
    )
    note_repo.save(note)

    IndexDocumentUseCase(note_repo, chunk_repo, embedder).execute(note.id)

    assert embedder.calls == [["Intro without heading.", "Prices\n\n| Pyme | 6000 |"]]
    assert [chunk.content for chunk in chunk_repo.chunks_by_doc[note.id]] == [
        "Intro without heading.",
        "| Pyme | 6000 |",
    ]


def test_ask_request_sends_twelve_passages_by_default() -> None:
    assert AskRagRequest(question="Prices?").top_k == 12


def test_ask_rag_builds_grounded_prompt_persists_citations_and_applies_scope() -> None:
    chat_repo = _FakeChatRepo()
    chunk_repo = _FakeChunkRepo()
    embedder = _FakeEmbeddingPort(model_name="nomic-embed-text-v1.5", dimensions=3)
    chat_model = _FakeChatModel(reply="Hybrid search uses pgvector and tsvector with RRF [1].")

    chunk_repo.vector_hits = [
        SearchHit(
            chunk_id="chunk-1",
            document_id="doc-1",
            document_title="Hybrid RAG Architecture",
            group_name="AI",
            file_path="notes/hybrid-rag-12345678.md",
            section_title="Retrieval",
            content="Reciprocal Rank Fusion combines pgvector cosine similarity with tsvector.",
            score=0.92,
        ),
        SearchHit(
            chunk_id="chunk-2",
            document_id="doc-2",
            document_title="Cooking Recipes",
            group_name="Personal",
            file_path="notes/cooking-87654321.md",
            section_title="Pasta",
            content="Boil water before adding pasta.",
            score=0.40,
        ),
    ]
    chunk_repo.lexical_hits = [chunk_repo.vector_hits[0]]

    ask_uc = AskRagUseCase(
        chat_repository=chat_repo,
        chunk_repository=chunk_repo,
        hybrid_search=chunk_repo,
        embedding_port=embedder,
        chat_model=chat_model,
    )

    result = ask_uc.execute(
        question="How does hybrid search combine pgvector and tsvector?",
        group_name="AI",
        top_k=4,
    )

    assert result.conversation.group_filter == "AI"
    assert result.user_message.role == ChatRole.USER
    assert result.assistant_message.role == ChatRole.ASSISTANT
    assert len(result.assistant_message.citations) == 1
    assert result.assistant_message.citations[0].document_id == "doc-1"
    assert result.assistant_message.citations[0].section_title == "Retrieval"

    # Prompt contains strict citation instructions and source [1]
    assert chat_model.received_messages[0].role == "system"
    assert "[1]" in chat_model.received_messages[-1].content
    assert "Hybrid RAG Architecture" in chat_model.received_messages[-1].content
    assert chunk_repo.last_vector_filter == ("AI", None)

    # Conversation history & CRUD
    listed = ListConversationsUseCase(chat_repo).execute()
    assert len(listed) == 1
    detail = GetConversationUseCase(chat_repo).execute(result.conversation.id)
    assert len(detail.messages) == 2

    DeleteConversationUseCase(chat_repo).execute(result.conversation.id)
    with pytest.raises(ConversationNotFoundError):
        GetConversationUseCase(chat_repo).execute(result.conversation.id)


def test_ask_rag_does_not_create_orphan_conversation_when_provider_fails() -> None:
    chat_repo = _FakeChatRepo()
    chunk_repo = _FakeChunkRepo()

    offline_embedder = _FakeEmbeddingPort(offline=True)
    ask_offline_embed = AskRagUseCase(
        chat_repository=chat_repo,
        chunk_repository=chunk_repo,
        hybrid_search=chunk_repo,
        embedding_port=offline_embedder,
        chat_model=_FakeChatModel(),
    )
    with pytest.raises(ProviderConnectionError):
        ask_offline_embed.execute(question="What is hybrid search?", conversation_id=None)

    assert chat_repo.conversations == {}
    assert chat_repo.messages == {}

    online_embedder = _FakeEmbeddingPort()
    ask_offline_chat = AskRagUseCase(
        chat_repository=chat_repo,
        chunk_repository=chunk_repo,
        hybrid_search=chunk_repo,
        embedding_port=online_embedder,
        chat_model=_FakeChatModel(offline=True),
    )
    with pytest.raises(ProviderConnectionError):
        ask_offline_chat.execute(question="What is hybrid search?", conversation_id=None)

    assert chat_repo.conversations == {}
    assert chat_repo.messages == {}

    # Existing conversation_id still fails fast before contacting AI providers
    fresh_embedder = _FakeEmbeddingPort()
    ask_missing_conv = AskRagUseCase(
        chat_repository=chat_repo,
        chunk_repository=chunk_repo,
        hybrid_search=chunk_repo,
        embedding_port=fresh_embedder,
        chat_model=_FakeChatModel(),
    )
    with pytest.raises(ConversationNotFoundError):
        ask_missing_conv.execute(question="Follow-up", conversation_id="non-existent-id")

    assert fresh_embedder.calls == []


def test_delete_note_use_case_removes_imported_file_from_import_storage() -> None:
    note_repo = _FakeNoteRepo()
    note_storage = _FakeNoteFileStorage()
    import_storage = _FakeImportStorage()
    imported_path = import_storage.save_import("doc-12345678", "paper.pdf", b"%PDF-1.4")
    doc = Note.create_imported(
        document_id="doc-12345678",
        title="Paper",
        content="Extracted text from paper with enough characters.",
        file_path=imported_path,
    )
    note_repo.save(doc)

    DeleteNoteUseCase(note_repo, note_storage, import_storage).execute(doc.id)

    assert doc.id not in note_repo.items
    assert imported_path not in import_storage.files
    assert note_storage.deleted == []


def test_rag_openapi_routes_and_exception_handlers_registered() -> None:
    app = create_app()
    paths = app.openapi()["paths"]

    assert "/api/v1/documents/import" in paths
    assert "/api/v1/documents/{document_id}/index" in paths
    assert "/api/v1/documents/reindex" in paths
    assert "/api/v1/chat/ask" in paths
    assert "/api/v1/chat/conversations" in paths
    assert "/api/v1/chat/conversations/{conversation_id}" in paths

    assert UnsupportedFileFormatError in app.exception_handlers
    assert EmptyDocumentContentError in app.exception_handlers
    assert EmbeddingModelMismatchError in app.exception_handlers
    assert ConversationNotFoundError in app.exception_handlers
