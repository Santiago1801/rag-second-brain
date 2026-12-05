"""PostgreSQL implementations of Active Learning repository ports using SQLAlchemy 2.0."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from rag_brain.domain.entities.learning import (
    Flashcard,
    QuestionType,
    QuizAttemptResult,
    QuizQuestion,
    QuizSession,
    ReviewLog,
    ReviewRating,
    StudyDeck,
)
from rag_brain.infrastructure.db.models import (
    FlashcardModel,
    FlashcardReviewLogModel,
    QuizAttemptModel,
    QuizSessionModel,
    StudyDeckModel,
)


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _deck_to_domain(model: StudyDeckModel) -> StudyDeck:
    return StudyDeck(
        id=model.id,
        title=model.title,
        description=model.description,
        document_ids=tuple(model.document_ids or ()),
        group_name=model.group_name,
        created_at=_ensure_utc(model.created_at),
        updated_at=_ensure_utc(model.updated_at),
    )


def _flashcard_to_domain(model: FlashcardModel) -> Flashcard:
    return Flashcard(
        id=model.id,
        deck_id=model.deck_id,
        document_id=model.document_id,
        section_title=model.section_title,
        front=model.front,
        back=model.back,
        source_excerpt=model.source_excerpt,
        repetitions=model.repetitions,
        interval_days=model.interval_days,
        ease_factor=float(model.ease_factor),
        lapses=model.lapses,
        next_review_at=_ensure_utc(model.next_review_at),
        last_reviewed_at=(
            _ensure_utc(model.last_reviewed_at) if model.last_reviewed_at is not None else None
        ),
        created_at=_ensure_utc(model.created_at),
        updated_at=_ensure_utc(model.updated_at),
    )


def _review_log_to_domain(model: FlashcardReviewLogModel) -> ReviewLog:
    return ReviewLog(
        id=model.id,
        flashcard_id=model.flashcard_id,
        rating=ReviewRating(model.rating),
        previous_interval_days=model.previous_interval_days,
        new_interval_days=model.new_interval_days,
        previous_ease_factor=float(model.previous_ease_factor),
        new_ease_factor=float(model.new_ease_factor),
        reviewed_at=_ensure_utc(model.reviewed_at),
    )


def _question_to_dict(question: QuizQuestion) -> dict[str, Any]:
    return {
        "id": question.id,
        "question_type": question.question_type.value,
        "prompt": question.prompt,
        "options": list(question.options),
        "correct_answer": question.correct_answer,
        "explanation": question.explanation,
        "document_id": question.document_id,
        "document_title": question.document_title,
        "source_excerpt": question.source_excerpt,
    }


def _dict_to_question(raw: dict[str, Any]) -> QuizQuestion:
    return QuizQuestion(
        id=str(raw.get("id", "")),
        question_type=QuestionType(str(raw.get("question_type", QuestionType.SHORT_ANSWER.value))),
        prompt=str(raw.get("prompt", "")),
        options=tuple(str(opt) for opt in (raw.get("options") or ())),
        correct_answer=str(raw.get("correct_answer", "")),
        explanation=str(raw.get("explanation", "")),
        document_id=str(raw["document_id"]) if raw.get("document_id") else None,
        document_title=str(raw["document_title"]) if raw.get("document_title") else None,
        source_excerpt=str(raw["source_excerpt"]) if raw.get("source_excerpt") else None,
    )


def _quiz_session_to_domain(model: QuizSessionModel) -> QuizSession:
    return QuizSession(
        id=model.id,
        title=model.title,
        document_ids=tuple(model.document_ids or ()),
        questions=tuple(_dict_to_question(item) for item in (model.questions or ())),
        created_at=_ensure_utc(model.created_at),
    )


def _attempt_to_domain(model: QuizAttemptModel) -> QuizAttemptResult:
    return QuizAttemptResult(
        id=model.id,
        quiz_session_id=model.quiz_session_id,
        question_id=model.question_id,
        document_id=model.document_id,
        user_answer=model.user_answer,
        is_correct=model.is_correct,
        correct_answer=model.correct_answer,
        explanation=model.explanation,
        document_title=model.document_title,
        source_excerpt=model.source_excerpt,
        answered_at=_ensure_utc(model.answered_at),
    )


class PostgresStudyDeckRepository:
    """Implements StudyDeckRepositoryPort over `study_decks`."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def create(self, deck: StudyDeck) -> StudyDeck:
        with self._session_factory() as session:
            try:
                model = StudyDeckModel(
                    id=deck.id,
                    title=deck.title,
                    description=deck.description,
                    document_ids=list(deck.document_ids),
                    group_name=deck.group_name,
                    created_at=_ensure_utc(deck.created_at),
                    updated_at=_ensure_utc(deck.updated_at),
                )
                session.add(model)
                session.commit()
                return _deck_to_domain(model)
            except Exception:
                session.rollback()
                raise

    def get_by_id(self, deck_id: str) -> StudyDeck | None:
        with self._session_factory() as session:
            stmt = select(StudyDeckModel).where(StudyDeckModel.id == deck_id)
            row = session.execute(stmt).scalar_one_or_none()
            return _deck_to_domain(row) if row is not None else None

    def list_all(self) -> list[StudyDeck]:
        with self._session_factory() as session:
            stmt = select(StudyDeckModel).order_by(
                StudyDeckModel.updated_at.desc(),
                StudyDeckModel.created_at.desc(),
            )
            rows = session.execute(stmt).scalars().all()
            return [_deck_to_domain(row) for row in rows]

    def delete(self, deck_id: str) -> bool:
        with self._session_factory() as session:
            try:
                stmt = select(StudyDeckModel).where(StudyDeckModel.id == deck_id)
                row = session.execute(stmt).scalar_one_or_none()
                if row is None:
                    return False
                session.delete(row)
                session.commit()
                return True
            except Exception:
                session.rollback()
                raise


class PostgresFlashcardRepository:
    """Implements FlashcardRepositoryPort over `flashcards` and `flashcard_review_logs`."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def add_many(self, cards: Sequence[Flashcard]) -> list[Flashcard]:
        if not cards:
            return []
        with self._session_factory() as session:
            try:
                models = [
                    FlashcardModel(
                        id=card.id,
                        deck_id=card.deck_id,
                        document_id=card.document_id,
                        section_title=card.section_title,
                        front=card.front,
                        back=card.back,
                        source_excerpt=card.source_excerpt,
                        repetitions=card.repetitions,
                        interval_days=card.interval_days,
                        ease_factor=card.ease_factor,
                        lapses=card.lapses,
                        next_review_at=_ensure_utc(card.next_review_at),
                        last_reviewed_at=(
                            _ensure_utc(card.last_reviewed_at)
                            if card.last_reviewed_at is not None
                            else None
                        ),
                        created_at=_ensure_utc(card.created_at),
                        updated_at=_ensure_utc(card.updated_at),
                    )
                    for card in cards
                ]
                session.add_all(models)
                session.commit()
                return [_flashcard_to_domain(model) for model in models]
            except Exception:
                session.rollback()
                raise

    def get_by_id(self, flashcard_id: str) -> Flashcard | None:
        with self._session_factory() as session:
            stmt = select(FlashcardModel).where(FlashcardModel.id == flashcard_id)
            row = session.execute(stmt).scalar_one_or_none()
            return _flashcard_to_domain(row) if row is not None else None

    def list_by_deck(self, deck_id: str) -> list[Flashcard]:
        with self._session_factory() as session:
            stmt = (
                select(FlashcardModel)
                .where(FlashcardModel.deck_id == deck_id)
                .order_by(FlashcardModel.created_at.asc())
            )
            rows = session.execute(stmt).scalars().all()
            return [_flashcard_to_domain(row) for row in rows]

    def list_due_by_deck(
        self,
        deck_id: str,
        *,
        now: datetime,
        limit: int | None = None,
    ) -> list[Flashcard]:
        with self._session_factory() as session:
            stmt = (
                select(FlashcardModel)
                .where(
                    FlashcardModel.deck_id == deck_id,
                    FlashcardModel.next_review_at <= _ensure_utc(now),
                )
                .order_by(
                    FlashcardModel.lapses.desc(),
                    FlashcardModel.next_review_at.asc(),
                    FlashcardModel.ease_factor.asc(),
                    FlashcardModel.created_at.asc(),
                )
            )
            if limit is not None:
                stmt = stmt.limit(limit)
            rows = session.execute(stmt).scalars().all()
            return [_flashcard_to_domain(row) for row in rows]

    def update(self, card: Flashcard) -> Flashcard:
        with self._session_factory() as session:
            try:
                model = FlashcardModel(
                    id=card.id,
                    deck_id=card.deck_id,
                    document_id=card.document_id,
                    section_title=card.section_title,
                    front=card.front,
                    back=card.back,
                    source_excerpt=card.source_excerpt,
                    repetitions=card.repetitions,
                    interval_days=card.interval_days,
                    ease_factor=card.ease_factor,
                    lapses=card.lapses,
                    next_review_at=_ensure_utc(card.next_review_at),
                    last_reviewed_at=(
                        _ensure_utc(card.last_reviewed_at)
                        if card.last_reviewed_at is not None
                        else None
                    ),
                    created_at=_ensure_utc(card.created_at),
                    updated_at=_ensure_utc(card.updated_at),
                )
                merged = session.merge(model)
                session.commit()
                return _flashcard_to_domain(merged)
            except Exception:
                session.rollback()
                raise

    def delete(self, flashcard_id: str) -> bool:
        with self._session_factory() as session:
            try:
                stmt = select(FlashcardModel).where(FlashcardModel.id == flashcard_id)
                row = session.execute(stmt).scalar_one_or_none()
                if row is None:
                    return False
                session.delete(row)
                session.commit()
                return True
            except Exception:
                session.rollback()
                raise

    def add_review_log(self, log: ReviewLog) -> ReviewLog:
        with self._session_factory() as session:
            try:
                model = FlashcardReviewLogModel(
                    id=log.id,
                    flashcard_id=log.flashcard_id,
                    rating=log.rating.value,
                    previous_interval_days=log.previous_interval_days,
                    new_interval_days=log.new_interval_days,
                    previous_ease_factor=log.previous_ease_factor,
                    new_ease_factor=log.new_ease_factor,
                    reviewed_at=_ensure_utc(log.reviewed_at),
                )
                session.add(model)
                session.commit()
                return _review_log_to_domain(model)
            except Exception:
                session.rollback()
                raise

    def list_review_logs(self, flashcard_id: str) -> list[ReviewLog]:
        with self._session_factory() as session:
            stmt = (
                select(FlashcardReviewLogModel)
                .where(FlashcardReviewLogModel.flashcard_id == flashcard_id)
                .order_by(FlashcardReviewLogModel.reviewed_at.desc())
            )
            rows = session.execute(stmt).scalars().all()
            return [_review_log_to_domain(row) for row in rows]


class PostgresQuizRepository:
    """Implements QuizRepositoryPort over `quiz_sessions` and `quiz_attempts`."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def save_session(self, quiz_session: QuizSession) -> QuizSession:
        with self._session_factory() as session:
            try:
                model = QuizSessionModel(
                    id=quiz_session.id,
                    title=quiz_session.title,
                    document_ids=list(quiz_session.document_ids),
                    questions=[_question_to_dict(q) for q in quiz_session.questions],
                    created_at=_ensure_utc(quiz_session.created_at),
                )
                session.add(model)
                session.commit()
                return _quiz_session_to_domain(model)
            except Exception:
                session.rollback()
                raise

    def get_session(self, quiz_id: str) -> QuizSession | None:
        with self._session_factory() as session:
            stmt = select(QuizSessionModel).where(QuizSessionModel.id == quiz_id)
            row = session.execute(stmt).scalar_one_or_none()
            return _quiz_session_to_domain(row) if row is not None else None

    def list_sessions(self) -> list[QuizSession]:
        with self._session_factory() as session:
            stmt = select(QuizSessionModel).order_by(QuizSessionModel.created_at.desc())
            rows = session.execute(stmt).scalars().all()
            return [_quiz_session_to_domain(row) for row in rows]

    def save_attempt(self, attempt: QuizAttemptResult) -> QuizAttemptResult:
        with self._session_factory() as session:
            try:
                model = QuizAttemptModel(
                    id=attempt.id,
                    quiz_session_id=attempt.quiz_session_id,
                    question_id=attempt.question_id,
                    document_id=attempt.document_id,
                    user_answer=attempt.user_answer,
                    is_correct=attempt.is_correct,
                    correct_answer=attempt.correct_answer,
                    explanation=attempt.explanation,
                    document_title=attempt.document_title,
                    source_excerpt=attempt.source_excerpt,
                    answered_at=_ensure_utc(attempt.answered_at),
                )
                session.add(model)
                session.commit()
                return _attempt_to_domain(model)
            except Exception:
                session.rollback()
                raise

    def list_attempts(self, quiz_session_id: str) -> list[QuizAttemptResult]:
        with self._session_factory() as session:
            stmt = (
                select(QuizAttemptModel)
                .where(QuizAttemptModel.quiz_session_id == quiz_session_id)
                .order_by(QuizAttemptModel.answered_at.asc())
            )
            rows = session.execute(stmt).scalars().all()
            return [_attempt_to_domain(row) for row in rows]
