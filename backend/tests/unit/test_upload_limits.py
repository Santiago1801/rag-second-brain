"""Unit tests for upload size limits and zip-bomb protection (backup restore and `.docx`)."""

from __future__ import annotations

import asyncio
import io
import json
import zipfile
from collections.abc import Sequence
from pathlib import Path

import docx
import pytest
from starlette.datastructures import UploadFile

from rag_brain.application.use_cases.backup import ArchiveLimits, ImportBackupUseCase
from rag_brain.application.use_cases.ingestion import ReindexAllResult
from rag_brain.domain.entities.graph import GraphRebuildResult
from rag_brain.domain.exceptions import PayloadTooLargeError
from rag_brain.infrastructure.config.settings import Settings
from rag_brain.infrastructure.parsers.document_parsers import DocxParser
from rag_brain.presentation.main import create_app
from rag_brain.presentation.uploads import read_upload_limited

_EMPTY_SNAPSHOT: dict[str, list[object]] = {
    "documents": [],
    "chat_conversations": [],
    "chat_messages": [],
    "study_decks": [],
    "flashcards": [],
    "flashcard_review_logs": [],
    "quiz_sessions": [],
    "quiz_attempts": [],
}


class RecordingDataPort:
    def __init__(self) -> None:
        self.restore_calls = 0

    def export_logical_snapshot(self) -> dict[str, object]:
        return {}

    def restore_logical_snapshot(self, snapshot: dict[str, object]) -> dict[str, int]:
        self.restore_calls += 1
        return {}


class RecordingFilePort:
    def __init__(self) -> None:
        self.replace_calls = 0

    def list_user_files(self) -> list[tuple[str, bytes]]:
        return []

    def stage_user_files(self, files: Sequence[tuple[str, bytes]]) -> int:
        self.replace_calls += 1
        return len(files)

    def commit_staged_files(self) -> None:
        return None

    def discard_staged_files(self) -> None:
        return None


class InMemorySafetyStorage:
    def save_safety_backup(self, filename: str, zip_bytes: bytes) -> str:
        return f"backups/{filename}"


class UnusedReindexRunner:
    def execute(self, force: bool = True) -> ReindexAllResult:
        raise AssertionError("Reindex must not run for a rejected archive.")


class UnusedGraphRebuilder:
    def execute(self) -> GraphRebuildResult:
        raise AssertionError("Graph rebuild must not run for a rejected archive.")


def _backup_zip(extra_files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps({"format_version": "1.0"}))
        archive.writestr("database.json", json.dumps(_EMPTY_SNAPSHOT))
        for name, payload in extra_files.items():
            archive.writestr(name, payload)
    return buffer.getvalue()


def _run_import(
    zip_bytes: bytes, limits: ArchiveLimits
) -> tuple[RecordingDataPort, RecordingFilePort]:
    data_port = RecordingDataPort()
    file_port = RecordingFilePort()
    use_case = ImportBackupUseCase(
        data_port,
        file_port,
        UnusedReindexRunner(),
        UnusedGraphRebuilder(),
        safety_backup_port=InMemorySafetyStorage(),
        limits=limits,
    )
    with pytest.raises(PayloadTooLargeError):
        use_case.execute(zip_bytes, reindex=False)
    return data_port, file_port


def test_backup_import_rejects_entry_above_uncompressed_limit_before_restoring() -> None:
    # 1 MiB of zeros compresses to ~1 KiB: the classic zip-bomb shape.
    zip_bytes = _backup_zip({"files/notes/bomb.md": b"\0" * (1024 * 1024)})
    assert len(zip_bytes) < 10_000

    data_port, file_port = _run_import(
        zip_bytes,
        ArchiveLimits(max_entries=100, max_entry_bytes=64 * 1024, max_total_bytes=10 * 1024**2),
    )

    assert data_port.restore_calls == 0
    assert file_port.replace_calls == 0


def test_backup_import_rejects_archive_above_total_uncompressed_limit() -> None:
    files = {f"files/notes/note-{index}.md": b"x" * 40_000 for index in range(5)}

    data_port, _ = _run_import(
        _backup_zip(files),
        ArchiveLimits(max_entries=100, max_entry_bytes=50_000, max_total_bytes=100_000),
    )

    assert data_port.restore_calls == 0


def test_backup_import_rejects_archive_with_too_many_entries() -> None:
    files = {f"files/notes/note-{index}.md": b"# note" for index in range(10)}

    data_port, _ = _run_import(
        _backup_zip(files),
        ArchiveLimits(max_entries=5, max_entry_bytes=1024, max_total_bytes=1024**2),
    )

    assert data_port.restore_calls == 0


def test_backup_import_within_limits_still_restores() -> None:
    data_port = RecordingDataPort()
    file_port = RecordingFilePort()
    ImportBackupUseCase(
        data_port,
        file_port,
        UnusedReindexRunner(),
        UnusedGraphRebuilder(),
        safety_backup_port=InMemorySafetyStorage(),
        limits=ArchiveLimits(max_entries=10, max_entry_bytes=1024, max_total_bytes=10_000),
    ).execute(_backup_zip({"files/notes/a.md": b"# ok"}), reindex=False)

    assert data_port.restore_calls == 1
    assert file_port.replace_calls == 1


def test_read_upload_limited_returns_bytes_at_or_below_limit() -> None:
    upload = UploadFile(file=io.BytesIO(b"a" * 100), filename="note.md")

    assert asyncio.run(read_upload_limited(upload, max_bytes=100)) == b"a" * 100


def test_read_upload_limited_rejects_bytes_above_limit() -> None:
    upload = UploadFile(file=io.BytesIO(b"a" * 101), filename="note.md")

    with pytest.raises(PayloadTooLargeError):
        asyncio.run(read_upload_limited(upload, max_bytes=100))


def _docx_bytes(paragraph: str) -> bytes:
    buffer = io.BytesIO()
    document = docx.Document()
    document.add_paragraph(paragraph)
    document.save(buffer)
    return buffer.getvalue()


def test_docx_parser_rejects_documents_above_uncompressed_limit() -> None:
    raw = _docx_bytes("z" * 500_000)

    with pytest.raises(PayloadTooLargeError):
        DocxParser(max_uncompressed_bytes=100_000).extract(raw, "huge.docx")


def test_docx_parser_still_extracts_documents_within_limit() -> None:
    raw = _docx_bytes("Hello limits")

    assert DocxParser(max_uncompressed_bytes=10 * 1024**2).extract(raw, "ok.docx") == "Hello limits"


def test_payload_too_large_error_maps_to_http_413(tmp_path: Path) -> None:
    app = create_app(settings=Settings(data_dir=str(tmp_path)))
    handler = app.exception_handlers[PayloadTooLargeError]
    coro = handler(None, PayloadTooLargeError("too big"))  # type: ignore[arg-type]
    try:
        coro.send(None)
    except StopIteration as stop:
        response = stop.value
    else:
        pytest.fail("Expected exception handler coroutine to complete immediately.")

    assert response.status_code == 413
    assert b"too big" in response.body


def test_settings_expose_upload_limits_with_safe_defaults() -> None:
    settings = Settings()

    assert settings.max_document_upload_mb == 50
    assert settings.max_backup_upload_mb == 500
    assert settings.max_backup_uncompressed_mb == 1024
    assert settings.max_backup_entries == 20_000
