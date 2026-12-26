"""Pure domain entities for manual ZIP backup export and restore."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

BACKUP_FORMAT_VERSION = "1.0"


@dataclass(frozen=True, slots=True)
class BackupManifest:
    """Metadata embedded in `manifest.json` inside every backup archive."""

    format_version: str
    created_at: datetime
    app_version: str
    document_count: int
    conversation_count: int
    deck_count: int
    flashcard_count: int
    quiz_count: int
    file_count: int
    includes_embeddings: bool = False


@dataclass(frozen=True, slots=True)
class BackupExportBundle:
    """Generated ZIP archive bytes paired with filename and manifest metadata."""

    filename: str
    zip_bytes: bytes
    manifest: BackupManifest


@dataclass(frozen=True, slots=True)
class BackupImportResult:
    """Structured summary of restored database records, user files, and reindex status."""

    documents_restored: int
    conversations_restored: int
    messages_restored: int
    decks_restored: int
    flashcards_restored: int
    review_logs_restored: int
    quizzes_restored: int
    quiz_attempts_restored: int
    files_restored: int
    reindexed_documents: int
    reindex_warning: str | None = None
    safety_backup_path: str | None = None
