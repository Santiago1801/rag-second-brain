"""Segregated domain ports for Active Learning persistence and structured AI generation."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from rag_brain.domain.entities.learning import (
    Flashcard,
    FlashcardDraft,
    QuestionType,
    QuizAttemptResult,
    QuizQuestion,
    QuizSession,
    ReviewLog,
    StudyDeck,
)
from rag_brain.domain.entities.note import Note


class StudyDeckRepositoryPort(Protocol):
    """Persistence contract for study decks."""

    def create(self, deck: StudyDeck) -> StudyDeck:
        """Persist a new study deck."""
        ...

    def get_by_id(self, deck_id: str) -> StudyDeck | None:
        """Retrieve a deck by identifier, or None if missing."""
        ...

    def list_all(self) -> list[StudyDeck]:
        """List all study decks ordered by most recently updated."""
        ...

    def delete(self, deck_id: str) -> bool:
        """Delete a study deck by identifier, returning True if deleted."""
        ...


class FlashcardRepositoryPort(Protocol):
    """Persistence contract for flashcards and their SM-2 review logs."""

    def add_many(self, cards: Sequence[Flashcard]) -> list[Flashcard]:
        """Persist one or more new flashcards."""
        ...

    def get_by_id(self, flashcard_id: str) -> Flashcard | None:
        """Retrieve a single flashcard by identifier."""
        ...

    def list_by_deck(self, deck_id: str) -> list[Flashcard]:
        """List all flashcards belonging to a deck."""
        ...

    def list_due_by_deck(
        self,
        deck_id: str,
        *,
        now: datetime,
        limit: int | None = None,
    ) -> list[Flashcard]:
        """List due flashcards prioritized for error reinforcement."""
        ...

    def update(self, card: Flashcard) -> Flashcard:
        """Update an existing flashcard."""
        ...

    def delete(self, flashcard_id: str) -> bool:
        """Delete a flashcard by identifier, returning True if deleted."""
        ...

    def add_review_log(self, log: ReviewLog) -> ReviewLog:
        """Persist an immutable SM-2 review log entry."""
        ...

    def list_review_logs(self, flashcard_id: str) -> list[ReviewLog]:
        """Return historical review logs for a flashcard."""
        ...


class QuizRepositoryPort(Protocol):
    """Persistence contract for quiz sessions and user attempt logs."""

    def save_session(self, session: QuizSession) -> QuizSession:
        """Persist a generated quiz session."""
        ...

    def get_session(self, quiz_id: str) -> QuizSession | None:
        """Retrieve a quiz session by identifier."""
        ...

    def list_sessions(self) -> list[QuizSession]:
        """List stored quiz sessions ordered by newest first."""
        ...

    def save_attempt(self, attempt: QuizAttemptResult) -> QuizAttemptResult:
        """Persist a single quiz answer attempt."""
        ...

    def list_attempts(self, quiz_session_id: str) -> list[QuizAttemptResult]:
        """List attempts recorded for a given quiz session."""
        ...


class StructuredLearningGeneratorPort(Protocol):
    """Port for validated structured generation of quizzes and flashcard drafts."""

    def generate_quiz(
        self,
        documents: Sequence[Note],
        *,
        question_count: int,
        question_types: Sequence[QuestionType],
    ) -> list[QuizQuestion]:
        """Generate validated QuizQuestion items grounded in the given documents."""
        ...

    def generate_flashcard_drafts(
        self,
        documents: Sequence[Note],
        *,
        card_count: int,
    ) -> list[FlashcardDraft]:
        """Generate validated unpersisted FlashcardDraft items grounded in the given documents."""
        ...
