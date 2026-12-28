"""Pydantic HTTP DTOs for manual ZIP backup export and restore."""

from __future__ import annotations

from pydantic import BaseModel

from rag_brain.domain.entities.backup import BackupImportResult


class BackupImportResponse(BaseModel):
    """Structured summary returned after restoring a backup ZIP archive."""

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

    @classmethod
    def from_domain(cls, result: BackupImportResult) -> BackupImportResponse:
        return cls(
            documents_restored=result.documents_restored,
            conversations_restored=result.conversations_restored,
            messages_restored=result.messages_restored,
            decks_restored=result.decks_restored,
            flashcards_restored=result.flashcards_restored,
            review_logs_restored=result.review_logs_restored,
            quizzes_restored=result.quizzes_restored,
            quiz_attempts_restored=result.quiz_attempts_restored,
            files_restored=result.files_restored,
            reindexed_documents=result.reindexed_documents,
            reindex_warning=result.reindex_warning,
            safety_backup_path=result.safety_backup_path,
        )
