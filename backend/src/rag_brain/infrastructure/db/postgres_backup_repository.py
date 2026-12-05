"""PostgreSQL adapter implementing BackupDataPort for transactional logical snapshots."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from rag_brain.domain.exceptions import InvalidBackupArchiveError
from rag_brain.infrastructure.db.models import (
    ChatConversationModel,
    ChatMessageModel,
    DocumentChunkModel,
    DocumentModel,
    FlashcardModel,
    FlashcardReviewLogModel,
    GraphSemanticEdgeModel,
    QuizAttemptModel,
    QuizSessionModel,
    StudyDeckModel,
)


def _format_dt(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC).isoformat()
    return value.isoformat()


def _parse_dt(value: Any, field_name: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise InvalidBackupArchiveError(f"Expected ISO timestamp string for '{field_name}'.")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise InvalidBackupArchiveError(
            f"Invalid ISO timestamp '{value}' for '{field_name}'."
        ) from exc
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _parse_optional_dt(value: Any, field_name: str) -> datetime | None:
    if value is None:
        return None
    return _parse_dt(value, field_name)


def _get_rows(snapshot: dict[str, object], key: str) -> list[dict[str, Any]]:
    raw = snapshot.get(key, [])
    if not isinstance(raw, list):
        raise InvalidBackupArchiveError(f"Backup table '{key}' must be a list.")
    rows: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            raise InvalidBackupArchiveError(f"Backup table '{key}' contains a non-object row.")
        rows.append(item)
    return rows


class PostgresBackupRepository:
    """Implements BackupDataPort in a single database transaction per restore."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def export_logical_snapshot(self) -> dict[str, object]:
        """Export logical domain tables while excluding regenerable embeddings and graph cache."""
        with self._session_factory() as session:
            documents = session.scalars(
                select(DocumentModel).order_by(DocumentModel.created_at.asc(), DocumentModel.id)
            ).all()
            conversations = session.scalars(
                select(ChatConversationModel).order_by(
                    ChatConversationModel.created_at.asc(), ChatConversationModel.id
                )
            ).all()
            messages = session.scalars(
                select(ChatMessageModel).order_by(
                    ChatMessageModel.created_at.asc(), ChatMessageModel.id
                )
            ).all()
            decks = session.scalars(
                select(StudyDeckModel).order_by(StudyDeckModel.created_at.asc(), StudyDeckModel.id)
            ).all()
            flashcards = session.scalars(
                select(FlashcardModel).order_by(FlashcardModel.created_at.asc(), FlashcardModel.id)
            ).all()
            review_logs = session.scalars(
                select(FlashcardReviewLogModel).order_by(
                    FlashcardReviewLogModel.reviewed_at.asc(), FlashcardReviewLogModel.id
                )
            ).all()
            quizzes = session.scalars(
                select(QuizSessionModel).order_by(
                    QuizSessionModel.created_at.asc(), QuizSessionModel.id
                )
            ).all()
            quiz_attempts = session.scalars(
                select(QuizAttemptModel).order_by(
                    QuizAttemptModel.answered_at.asc(), QuizAttemptModel.id
                )
            ).all()

        return {
            "documents": [
                {
                    "id": row.id,
                    "title": row.title,
                    "slug": row.slug,
                    "source_type": row.source_type,
                    "file_path": row.file_path,
                    "group_name": row.group_name,
                    "tags": list(row.tags or []),
                    "content": row.content,
                    "content_hash": row.content_hash,
                    "indexing_status": row.indexing_status,
                    "created_at": _format_dt(row.created_at),
                    "updated_at": _format_dt(row.updated_at),
                }
                for row in documents
            ],
            "chat_conversations": [
                {
                    "id": row.id,
                    "title": row.title,
                    "group_filter": row.group_filter,
                    "document_ids_filter": list(row.document_ids_filter or []),
                    "created_at": _format_dt(row.created_at),
                    "updated_at": _format_dt(row.updated_at),
                }
                for row in conversations
            ],
            "chat_messages": [
                {
                    "id": row.id,
                    "conversation_id": row.conversation_id,
                    "role": row.role,
                    "content": row.content,
                    "citations": list(row.citations or []),
                    "created_at": _format_dt(row.created_at),
                }
                for row in messages
            ],
            "study_decks": [
                {
                    "id": row.id,
                    "title": row.title,
                    "description": row.description,
                    "document_ids": list(row.document_ids or []),
                    "group_name": row.group_name,
                    "created_at": _format_dt(row.created_at),
                    "updated_at": _format_dt(row.updated_at),
                }
                for row in decks
            ],
            "flashcards": [
                {
                    "id": row.id,
                    "deck_id": row.deck_id,
                    "document_id": row.document_id,
                    "section_title": row.section_title,
                    "front": row.front,
                    "back": row.back,
                    "source_excerpt": row.source_excerpt,
                    "repetitions": row.repetitions,
                    "interval_days": row.interval_days,
                    "ease_factor": row.ease_factor,
                    "lapses": row.lapses,
                    "next_review_at": _format_dt(row.next_review_at),
                    "last_reviewed_at": _format_dt(row.last_reviewed_at),
                    "created_at": _format_dt(row.created_at),
                    "updated_at": _format_dt(row.updated_at),
                }
                for row in flashcards
            ],
            "flashcard_review_logs": [
                {
                    "id": row.id,
                    "flashcard_id": row.flashcard_id,
                    "rating": row.rating,
                    "previous_interval_days": row.previous_interval_days,
                    "new_interval_days": row.new_interval_days,
                    "previous_ease_factor": row.previous_ease_factor,
                    "new_ease_factor": row.new_ease_factor,
                    "reviewed_at": _format_dt(row.reviewed_at),
                }
                for row in review_logs
            ],
            "quiz_sessions": [
                {
                    "id": row.id,
                    "title": row.title,
                    "document_ids": list(row.document_ids or []),
                    "questions": list(row.questions or []),
                    "created_at": _format_dt(row.created_at),
                }
                for row in quizzes
            ],
            "quiz_attempts": [
                {
                    "id": row.id,
                    "quiz_session_id": row.quiz_session_id,
                    "question_id": row.question_id,
                    "document_id": row.document_id,
                    "user_answer": row.user_answer,
                    "is_correct": row.is_correct,
                    "correct_answer": row.correct_answer,
                    "explanation": row.explanation,
                    "document_title": row.document_title,
                    "source_excerpt": row.source_excerpt,
                    "answered_at": _format_dt(row.answered_at),
                }
                for row in quiz_attempts
            ],
        }

    def restore_logical_snapshot(self, snapshot: dict[str, object]) -> dict[str, int]:
        """Clear stale rows/chunks/graph cache and insert restored rows in FK order."""
        documents_rows = _get_rows(snapshot, "documents")
        conversations_rows = _get_rows(snapshot, "chat_conversations")
        messages_rows = _get_rows(snapshot, "chat_messages")
        decks_rows = _get_rows(snapshot, "study_decks")
        flashcards_rows = _get_rows(snapshot, "flashcards")
        review_logs_rows = _get_rows(snapshot, "flashcard_review_logs")
        quizzes_rows = _get_rows(snapshot, "quiz_sessions")
        quiz_attempts_rows = _get_rows(snapshot, "quiz_attempts")

        with self._session_factory() as session:
            with session.begin():
                # Clear existing tables in reverse FK order (including stale chunks & graph cache)
                session.execute(delete(GraphSemanticEdgeModel))
                session.execute(delete(DocumentChunkModel))
                session.execute(delete(QuizAttemptModel))
                session.execute(delete(QuizSessionModel))
                session.execute(delete(FlashcardReviewLogModel))
                session.execute(delete(FlashcardModel))
                session.execute(delete(StudyDeckModel))
                session.execute(delete(ChatMessageModel))
                session.execute(delete(ChatConversationModel))
                session.execute(delete(DocumentModel))

                for row in documents_rows:
                    session.add(
                        DocumentModel(
                            id=str(row["id"]),
                            title=str(row["title"]),
                            slug=str(row["slug"]),
                            source_type=str(row.get("source_type", "note")),
                            file_path=str(row["file_path"]),
                            group_name=str(row.get("group_name", "General")),
                            tags=[str(tag) for tag in row.get("tags", [])],
                            content=str(row["content"]),
                            content_hash=str(row["content_hash"]),
                            indexing_status="pending",
                            created_at=_parse_dt(row["created_at"], "documents.created_at"),
                            updated_at=_parse_dt(row["updated_at"], "documents.updated_at"),
                        )
                    )

                for row in conversations_rows:
                    session.add(
                        ChatConversationModel(
                            id=str(row["id"]),
                            title=str(row["title"]),
                            group_filter=(
                                str(row["group_filter"])
                                if row.get("group_filter") is not None
                                else None
                            ),
                            document_ids_filter=[
                                str(doc_id) for doc_id in row.get("document_ids_filter", [])
                            ],
                            created_at=_parse_dt(
                                row["created_at"], "chat_conversations.created_at"
                            ),
                            updated_at=_parse_dt(
                                row["updated_at"], "chat_conversations.updated_at"
                            ),
                        )
                    )

                for row in messages_rows:
                    session.add(
                        ChatMessageModel(
                            id=str(row["id"]),
                            conversation_id=str(row["conversation_id"]),
                            role=str(row["role"]),
                            content=str(row["content"]),
                            citations=list(row.get("citations", [])),
                            created_at=_parse_dt(row["created_at"], "chat_messages.created_at"),
                        )
                    )

                for row in decks_rows:
                    session.add(
                        StudyDeckModel(
                            id=str(row["id"]),
                            title=str(row["title"]),
                            description=str(row.get("description", "")),
                            document_ids=[str(doc_id) for doc_id in row.get("document_ids", [])],
                            group_name=(
                                str(row["group_name"])
                                if row.get("group_name") is not None
                                else None
                            ),
                            created_at=_parse_dt(row["created_at"], "study_decks.created_at"),
                            updated_at=_parse_dt(row["updated_at"], "study_decks.updated_at"),
                        )
                    )

                for row in flashcards_rows:
                    session.add(
                        FlashcardModel(
                            id=str(row["id"]),
                            deck_id=str(row["deck_id"]),
                            document_id=(
                                str(row["document_id"])
                                if row.get("document_id") is not None
                                else None
                            ),
                            section_title=(
                                str(row["section_title"])
                                if row.get("section_title") is not None
                                else None
                            ),
                            front=str(row["front"]),
                            back=str(row["back"]),
                            source_excerpt=(
                                str(row["source_excerpt"])
                                if row.get("source_excerpt") is not None
                                else None
                            ),
                            repetitions=int(row.get("repetitions", 0)),
                            interval_days=int(row.get("interval_days", 0)),
                            ease_factor=float(row.get("ease_factor", 2.5)),
                            lapses=int(row.get("lapses", 0)),
                            next_review_at=_parse_dt(
                                row["next_review_at"], "flashcards.next_review_at"
                            ),
                            last_reviewed_at=_parse_optional_dt(
                                row.get("last_reviewed_at"), "flashcards.last_reviewed_at"
                            ),
                            created_at=_parse_dt(row["created_at"], "flashcards.created_at"),
                            updated_at=_parse_dt(row["updated_at"], "flashcards.updated_at"),
                        )
                    )

                for row in review_logs_rows:
                    session.add(
                        FlashcardReviewLogModel(
                            id=str(row["id"]),
                            flashcard_id=str(row["flashcard_id"]),
                            rating=str(row["rating"]),
                            previous_interval_days=int(row["previous_interval_days"]),
                            new_interval_days=int(row["new_interval_days"]),
                            previous_ease_factor=float(row["previous_ease_factor"]),
                            new_ease_factor=float(row["new_ease_factor"]),
                            reviewed_at=_parse_dt(
                                row["reviewed_at"], "flashcard_review_logs.reviewed_at"
                            ),
                        )
                    )

                for row in quizzes_rows:
                    session.add(
                        QuizSessionModel(
                            id=str(row["id"]),
                            title=str(row["title"]),
                            document_ids=[str(doc_id) for doc_id in row.get("document_ids", [])],
                            questions=list(row.get("questions", [])),
                            created_at=_parse_dt(row["created_at"], "quiz_sessions.created_at"),
                        )
                    )

                for row in quiz_attempts_rows:
                    session.add(
                        QuizAttemptModel(
                            id=str(row["id"]),
                            quiz_session_id=str(row["quiz_session_id"]),
                            question_id=str(row["question_id"]),
                            document_id=(
                                str(row["document_id"])
                                if row.get("document_id") is not None
                                else None
                            ),
                            user_answer=str(row["user_answer"]),
                            is_correct=bool(row["is_correct"]),
                            correct_answer=str(row["correct_answer"]),
                            explanation=str(row.get("explanation", "")),
                            document_title=(
                                str(row["document_title"])
                                if row.get("document_title") is not None
                                else None
                            ),
                            source_excerpt=(
                                str(row["source_excerpt"])
                                if row.get("source_excerpt") is not None
                                else None
                            ),
                            answered_at=_parse_dt(
                                row["answered_at"], "quiz_attempts.answered_at"
                            ),
                        )
                    )

        return {
            "documents": len(documents_rows),
            "chat_conversations": len(conversations_rows),
            "chat_messages": len(messages_rows),
            "study_decks": len(decks_rows),
            "flashcards": len(flashcards_rows),
            "flashcard_review_logs": len(review_logs_rows),
            "quiz_sessions": len(quizzes_rows),
            "quiz_attempts": len(quiz_attempts_rows),
        }
