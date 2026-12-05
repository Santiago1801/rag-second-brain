"""Pure domain entities for Active Learning (quizzes, flashcards, decks, SM-2 reviews)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

from rag_brain.domain.exceptions import DomainError

DEFAULT_EASE_FACTOR = 2.5


class ReviewRating(StrEnum):
    """Anki-style self-assessment rating used by the SM-2 scheduler."""

    AGAIN = "again"
    HARD = "hard"
    GOOD = "good"
    EASY = "easy"


class QuestionType(StrEnum):
    """Supported interactive quiz question formats."""

    MULTIPLE_CHOICE = "multiple_choice"
    TRUE_FALSE = "true_false"
    SHORT_ANSWER = "short_answer"


@dataclass(frozen=True, slots=True)
class StudyDeck:
    """Persisted collection of flashcards grouped around a study scope."""

    id: str
    title: str
    description: str
    document_ids: tuple[str, ...]
    group_name: str | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def create(
        cls,
        *,
        title: str,
        description: str = "",
        document_ids: Sequence[str] = (),
        group_name: str | None = None,
        deck_id: str | None = None,
        now: datetime | None = None,
    ) -> StudyDeck:
        cleaned_title = title.strip()
        if not cleaned_title:
            raise DomainError("Study deck title cannot be empty.")
        timestamp = now or datetime.now(UTC)
        cleaned_doc_ids = tuple(
            dict.fromkeys(doc_id.strip() for doc_id in document_ids if doc_id.strip())
        )
        cleaned_group = group_name.strip() if group_name and group_name.strip() else None
        return cls(
            id=(deck_id or str(uuid.uuid4())).strip(),
            title=cleaned_title,
            description=description.strip(),
            document_ids=cleaned_doc_ids,
            group_name=cleaned_group,
            created_at=timestamp,
            updated_at=timestamp,
        )


@dataclass(frozen=True, slots=True)
class FlashcardDraft:
    """Unpersisted AI-generated flashcard candidate awaiting user review/approval."""

    document_id: str | None
    section_title: str | None
    front: str
    back: str
    source_excerpt: str | None


@dataclass(frozen=True, slots=True)
class Flashcard:
    """Persisted study flashcard with SM-2 spaced-repetition scheduling state."""

    id: str
    deck_id: str
    document_id: str | None
    section_title: str | None
    front: str
    back: str
    source_excerpt: str | None
    repetitions: int
    interval_days: int
    ease_factor: float
    lapses: int
    next_review_at: datetime
    last_reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def create(
        cls,
        *,
        deck_id: str,
        front: str,
        back: str,
        document_id: str | None = None,
        section_title: str | None = None,
        source_excerpt: str | None = None,
        flashcard_id: str | None = None,
        now: datetime | None = None,
    ) -> Flashcard:
        cleaned_front = front.strip()
        cleaned_back = back.strip()
        if not cleaned_front:
            raise DomainError("Flashcard front cannot be empty.")
        if not cleaned_back:
            raise DomainError("Flashcard back cannot be empty.")
        timestamp = now or datetime.now(UTC)
        return cls(
            id=(flashcard_id or str(uuid.uuid4())).strip(),
            deck_id=deck_id.strip(),
            document_id=document_id.strip() if document_id and document_id.strip() else None,
            section_title=(
                section_title.strip() if section_title and section_title.strip() else None
            ),
            front=cleaned_front,
            back=cleaned_back,
            source_excerpt=(
                source_excerpt.strip() if source_excerpt and source_excerpt.strip() else None
            ),
            repetitions=0,
            interval_days=0,
            ease_factor=DEFAULT_EASE_FACTOR,
            lapses=0,
            next_review_at=timestamp,
            last_reviewed_at=None,
            created_at=timestamp,
            updated_at=timestamp,
        )


@dataclass(frozen=True, slots=True)
class ReviewLog:
    """Immutable audit record of a single SM-2 flashcard review."""

    id: str
    flashcard_id: str
    rating: ReviewRating
    previous_interval_days: int
    new_interval_days: int
    previous_ease_factor: float
    new_ease_factor: float
    reviewed_at: datetime


@dataclass(frozen=True, slots=True)
class DeckStats:
    """Aggregated mastery and review-queue statistics for a study deck."""

    total_cards: int
    due_cards: int
    mastered_cards: int
    struggling_cards: int
    mastery_percent: float


@dataclass(frozen=True, slots=True)
class QuizQuestion:
    """Single grounded question belonging to an active-learning quiz session."""

    id: str
    question_type: QuestionType
    prompt: str
    options: tuple[str, ...]
    correct_answer: str
    explanation: str
    document_id: str | None
    document_title: str | None
    source_excerpt: str | None


@dataclass(frozen=True, slots=True)
class QuizSession:
    """Persisted set of quiz questions generated for a chosen study scope."""

    id: str
    title: str
    document_ids: tuple[str, ...]
    questions: tuple[QuizQuestion, ...]
    created_at: datetime


@dataclass(frozen=True, slots=True)
class QuizAttemptResult:
    """Recorded user answer and immediate feedback for a quiz question."""

    id: str
    quiz_session_id: str
    question_id: str
    document_id: str | None
    user_answer: str
    is_correct: bool
    correct_answer: str
    explanation: str
    document_title: str | None
    source_excerpt: str | None
    answered_at: datetime
