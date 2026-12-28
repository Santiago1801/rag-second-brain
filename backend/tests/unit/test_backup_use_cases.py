"""Unit tests for manual `.zip` backup export, restore, zip-slip protection, and routes."""

from __future__ import annotations

import io
import json
import zipfile
from collections.abc import Sequence
from pathlib import Path

import pytest

from rag_brain.application.use_cases.backup import (
    ExportBackupUseCase,
    ImportBackupUseCase,
    _validate_archive_member_path,
)
from rag_brain.application.use_cases.ingestion import ReindexAllResult, ReindexDocumentItem
from rag_brain.domain.entities.graph import GraphRebuildResult
from rag_brain.domain.exceptions import InvalidBackupArchiveError, ProviderConnectionError
from rag_brain.infrastructure.config.settings import Settings
from rag_brain.infrastructure.storage.local_backup_storage import LocalBackupFileStorage
from rag_brain.presentation.main import create_app
from rag_brain.presentation.routers.backup import export_backup


class FakeBackupDataPort:
    """In-memory fake implementing BackupDataPort."""

    def __init__(self, snapshot: dict[str, object] | None = None) -> None:
        self.snapshot: dict[str, object] = snapshot or {
            "documents": [],
            "chat_conversations": [],
            "chat_messages": [],
            "study_decks": [],
            "flashcards": [],
            "flashcard_review_logs": [],
            "quiz_sessions": [],
            "quiz_attempts": [],
        }
        self.restored_snapshots: list[dict[str, object]] = []

    def export_logical_snapshot(self) -> dict[str, object]:
        return dict(self.snapshot)

    def restore_logical_snapshot(self, snapshot: dict[str, object]) -> dict[str, int]:
        self.restored_snapshots.append(snapshot)
        self.snapshot = dict(snapshot)
        return {
            table: len(rows) if isinstance(rows, list) else 0
            for table, rows in snapshot.items()
        }


class FakeBackupFilePort:
    """In-memory fake implementing BackupFileArchivePort."""

    def __init__(self, files: list[tuple[str, bytes]] | None = None) -> None:
        self.files: list[tuple[str, bytes]] = list(files or [])
        self.staged: list[tuple[str, bytes]] = []

    def list_user_files(self) -> list[tuple[str, bytes]]:
        return list(self.files)

    def stage_user_files(self, files: Sequence[tuple[str, bytes]]) -> int:
        self.staged = list(files)
        return len(self.staged)

    def commit_staged_files(self) -> None:
        self.files = self.staged

    def discard_staged_files(self) -> None:
        self.staged = []


class FakeSafetyBackupStorage:
    """In-memory fake implementing SafetyBackupStoragePort."""

    def __init__(self) -> None:
        self.saved: list[tuple[str, bytes]] = []

    def save_safety_backup(self, filename: str, zip_bytes: bytes) -> str:
        self.saved.append((filename, zip_bytes))
        return f"backups/{filename}"


class FakeReindexRunner:
    """Fake ReindexAllDocumentsUseCase supporting success, partial failure, or offline errors."""

    def __init__(
        self,
        *,
        indexed_documents: int = 1,
        failed_documents: int = 0,
        raise_error: Exception | None = None,
    ) -> None:
        self.indexed_documents = indexed_documents
        self.failed_documents = failed_documents
        self.raise_error = raise_error
        self.calls: list[bool] = []

    def execute(self, *, force: bool = True) -> ReindexAllResult:
        self.calls.append(force)
        if self.raise_error is not None:
            raise self.raise_error
        items: list[ReindexDocumentItem] = []
        if self.failed_documents > 0:
            items.append(
                ReindexDocumentItem(
                    document_id="doc-1",
                    title="Doc 1",
                    status="failed",
                    chunks_indexed=0,
                    error="LM Studio offline",
                )
            )
        return ReindexAllResult(
            total_documents=self.indexed_documents + self.failed_documents,
            indexed_documents=self.indexed_documents,
            failed_documents=self.failed_documents,
            total_chunks=self.indexed_documents * 2,
            embedding_model="nomic-embed",
            embedding_dimensions=768,
            results=tuple(items),
        )


class FakeGraphRebuilder:
    """Fake RebuildSemanticGraphCacheUseCase tracking execution count."""

    def __init__(self) -> None:
        self.call_count = 0

    def execute(self) -> GraphRebuildResult:
        self.call_count += 1
        return GraphRebuildResult(
            documents_with_vectors=1,
            semantic_edges_cached=0,
            cache_floor=0.45,
        )


def _sample_snapshot() -> dict[str, object]:
    return {
        "documents": [
            {
                "id": "doc-1",
                "title": "PostgreSQL pgvector",
                "slug": "postgresql-pgvector",
                "source_type": "note",
                "file_path": "notes/postgresql-pgvector-doc-1.md",
                "group_name": "Databases",
                "tags": ["postgres", "rag"],
                "content": "# PostgreSQL pgvector\n\nVector indexing notes.",
                "content_hash": "abc123",
                "indexing_status": "indexed",
                "created_at": "2026-01-01T10:00:00+00:00",
                "updated_at": "2026-01-01T10:00:00+00:00",
            }
        ],
        "chat_conversations": [{"id": "conv-1", "title": "RAG Q&A"}],
        "chat_messages": [{"id": "msg-1", "conversation_id": "conv-1", "role": "user"}],
        "study_decks": [{"id": "deck-1", "title": "DB Deck"}],
        "flashcards": [{"id": "card-1", "deck_id": "deck-1"}],
        "flashcard_review_logs": [{"id": "log-1", "flashcard_id": "card-1"}],
        "quiz_sessions": [{"id": "quiz-1", "title": "DB Quiz"}],
        "quiz_attempts": [{"id": "att-1", "quiz_session_id": "quiz-1"}],
    }


def _make_zip(entries: dict[str, bytes | str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in entries.items():
            info = zipfile.ZipInfo("placeholder")
            info.filename = name
            zf.writestr(info, content)
    return buf.getvalue()


def test_export_backup_builds_clean_zip_without_secrets_or_embeddings() -> None:
    data_port = FakeBackupDataPort(_sample_snapshot())
    file_port = FakeBackupFilePort(
        [
            ("notes/postgresql-pgvector-doc-1.md", b"# PostgreSQL pgvector\n"),
            ("imports/guide-1234.docx", b"docx-binary-content"),
        ]
    )

    bundle = ExportBackupUseCase(data_port, file_port).execute()

    assert bundle.filename.startswith("second-brain-backup-")
    assert bundle.filename.endswith(".zip")
    assert bundle.manifest.includes_embeddings is False
    assert bundle.manifest.document_count == 1
    assert bundle.manifest.file_count == 2

    with zipfile.ZipFile(io.BytesIO(bundle.zip_bytes), mode="r") as zf:
        names = set(zf.namelist())
        assert "manifest.json" in names
        assert "database.json" in names
        assert "files/notes/postgresql-pgvector-doc-1.md" in names
        assert "files/imports/guide-1234.docx" in names
        assert ".env" not in names
        assert "settings.json" not in names
        assert "files/settings.json" not in names

        manifest_json = json.loads(zf.read("manifest.json").decode("utf-8"))
        assert manifest_json["format_version"] == "1.0"
        assert manifest_json["includes_embeddings"] is False
        assert manifest_json["document_count"] == 1


def test_roundtrip_export_and_import_restores_records_files_and_triggers_reindex() -> None:
    source_data = FakeBackupDataPort(_sample_snapshot())
    source_files = FakeBackupFilePort(
        [("notes/postgresql-pgvector-doc-1.md", b"# Restored Note\n")]
    )
    bundle = ExportBackupUseCase(source_data, source_files).execute()

    target_data = FakeBackupDataPort()
    target_files = FakeBackupFilePort()
    reindexer = FakeReindexRunner(indexed_documents=1)
    graph_rebuilder = FakeGraphRebuilder()

    result = ImportBackupUseCase(
        target_data,
        target_files,
        reindexer,
        graph_rebuilder,
        safety_backup_port=FakeSafetyBackupStorage(),
    ).execute(bundle.zip_bytes, reindex=True)

    assert result.documents_restored == 1
    assert result.conversations_restored == 1
    assert result.messages_restored == 1
    assert result.decks_restored == 1
    assert result.flashcards_restored == 1
    assert result.review_logs_restored == 1
    assert result.quizzes_restored == 1
    assert result.quiz_attempts_restored == 1
    assert result.files_restored == 1
    assert result.reindexed_documents == 1
    assert result.reindex_warning is None
    assert reindexer.calls == [True]
    assert graph_rebuilder.call_count == 1
    assert target_files.files == [("notes/postgresql-pgvector-doc-1.md", b"# Restored Note\n")]


@pytest.mark.parametrize(
    "unsafe_member",
    [
        "../evil.txt",
        "files/notes/../../evil.txt",
        "/etc/passwd",
        "C:/Windows/evil.txt",
        "files/settings.json",
        ".env",
        "files/other/file.txt",
        "files\\notes\\..\\..\\evil.txt",
    ],
)
def test_import_backup_rejects_zip_slip_and_disallowed_paths(unsafe_member: str) -> None:
    archive_bytes = _make_zip(
        {
            "manifest.json": json.dumps({"format_version": "1.0"}),
            "database.json": json.dumps(_sample_snapshot()),
            unsafe_member: b"malicious payload",
        }
    )

    use_case = ImportBackupUseCase(
        FakeBackupDataPort(),
        FakeBackupFilePort(),
        FakeReindexRunner(),
        FakeGraphRebuilder(),
        safety_backup_port=FakeSafetyBackupStorage(),
    )

    with pytest.raises(InvalidBackupArchiveError):
        use_case.execute(archive_bytes, reindex=False)


def test_archive_member_validator_rejects_raw_backslash_paths() -> None:
    with pytest.raises(InvalidBackupArchiveError):
        _validate_archive_member_path("files\\notes\\windows-slash.md", is_dir=False)


def test_import_backup_rejects_malformed_zip_and_missing_metadata() -> None:
    use_case = ImportBackupUseCase(
        FakeBackupDataPort(),
        FakeBackupFilePort(),
        FakeReindexRunner(),
        FakeGraphRebuilder(),
        safety_backup_port=FakeSafetyBackupStorage(),
    )

    with pytest.raises(InvalidBackupArchiveError):
        use_case.execute(b"not-a-zip-archive", reindex=False)

    with pytest.raises(InvalidBackupArchiveError):
        use_case.execute(b"", reindex=False)

    missing_db = _make_zip({"manifest.json": json.dumps({"format_version": "1.0"})})
    with pytest.raises(InvalidBackupArchiveError):
        use_case.execute(missing_db, reindex=False)


def test_import_backup_preserves_restored_data_when_ai_provider_is_offline() -> None:
    bundle = ExportBackupUseCase(
        FakeBackupDataPort(_sample_snapshot()),
        FakeBackupFilePort([("notes/doc.md", b"content")]),
    ).execute()

    target_data = FakeBackupDataPort()
    target_files = FakeBackupFilePort()
    offline_reindexer = FakeReindexRunner(
        raise_error=ProviderConnectionError("LM Studio is not running on port 1234.")
    )
    graph_rebuilder = FakeGraphRebuilder()

    result = ImportBackupUseCase(
        target_data,
        target_files,
        offline_reindexer,
        graph_rebuilder,
        safety_backup_port=FakeSafetyBackupStorage(),
    ).execute(bundle.zip_bytes, reindex=True)

    assert result.documents_restored == 1
    assert result.files_restored == 1
    assert result.reindexed_documents == 0
    assert result.reindex_warning is not None
    assert "LM Studio is not running" in result.reindex_warning
    assert graph_rebuilder.call_count == 0
    assert target_files.files == [("notes/doc.md", b"content")]


def test_import_backup_surfaces_partial_reindex_failures_as_warning() -> None:
    bundle = ExportBackupUseCase(
        FakeBackupDataPort(_sample_snapshot()),
        FakeBackupFilePort([("notes/doc.md", b"content")]),
    ).execute()

    partial_reindexer = FakeReindexRunner(indexed_documents=0, failed_documents=1)
    result = ImportBackupUseCase(
        FakeBackupDataPort(),
        FakeBackupFilePort(),
        partial_reindexer,
        FakeGraphRebuilder(),
        safety_backup_port=FakeSafetyBackupStorage(),
    ).execute(bundle.zip_bytes, reindex=True)

    assert result.documents_restored == 1
    assert result.reindexed_documents == 0
    assert result.reindex_warning is not None
    assert "LM Studio offline" in result.reindex_warning


def test_local_backup_file_storage_ignores_gitkeep_and_settings_json(tmp_path: Path) -> None:
    (tmp_path / "notes").mkdir(parents=True)
    (tmp_path / "imports").mkdir(parents=True)
    (tmp_path / "notes" / ".gitkeep").write_text("", encoding="utf-8")
    (tmp_path / "notes" / ".env").write_text("SECRET=1", encoding="utf-8")
    (tmp_path / "notes" / ".env.local").write_text("SECRET=2", encoding="utf-8")
    (tmp_path / "notes" / "settings.json").write_text('{"api_key": "secret"}', encoding="utf-8")
    (tmp_path / "notes" / "first.md").write_text("# First", encoding="utf-8")
    (tmp_path / "imports" / ".env.prod").write_text("SECRET=3", encoding="utf-8")
    (tmp_path / "imports" / "sample.docx").write_bytes(b"docx-data")
    (tmp_path / "settings.json").write_text('{"api_key": "secret"}', encoding="utf-8")

    storage = LocalBackupFileStorage(data_dir=tmp_path)
    listed = storage.list_user_files()

    assert listed == [
        ("notes/first.md", b"# First"),
        ("imports/sample.docx", b"docx-data"),
    ]

    written = storage.stage_user_files([("notes/restored.md", b"# Restored")])
    storage.commit_staged_files()
    assert written == 1
    assert not (tmp_path / "notes" / "first.md").exists()
    assert (tmp_path / "notes" / ".gitkeep").exists()
    assert (tmp_path / "notes" / "restored.md").read_bytes() == b"# Restored"
    assert (tmp_path / "settings.json").exists()

    with pytest.raises(InvalidBackupArchiveError):
        storage.stage_user_files([("notes/../../escape.txt", b"bad")])


def test_backup_routes_registered_and_bad_zip_returns_http_400(tmp_path: Path) -> None:
    settings = Settings(data_dir=str(tmp_path))
    app = create_app(settings=settings)
    paths = app.openapi()["paths"]
    assert "/api/v1/backup/export" in paths
    assert "get" in paths["/api/v1/backup/export"]
    assert "/api/v1/backup/import" in paths
    assert "post" in paths["/api/v1/backup/import"]

    export_uc = ExportBackupUseCase(
        FakeBackupDataPort(_sample_snapshot()),
        FakeBackupFilePort([("notes/doc.md", b"# Hello")]),
    )
    response = export_backup(use_case=export_uc)
    assert response.media_type == "application/zip"
    assert "attachment; filename=" in response.headers["Content-Disposition"]

    assert InvalidBackupArchiveError in app.exception_handlers
    handler = app.exception_handlers[InvalidBackupArchiveError]
    coro = handler(None, InvalidBackupArchiveError("Bad archive"))  # type: ignore[arg-type]
    try:
        coro.send(None)
    except StopIteration as stop:
        err_response = stop.value
    else:
        pytest.fail("Expected exception handler coroutine to complete immediately.")
    assert err_response.status_code == 400
    assert b"Bad archive" in err_response.body
