"""Application use cases for Active Learning (quizzes, flashcards, decks, and SM-2 reviews)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from rag_brain.domain.entities.learning import (
    DeckStats,
    Flashcard,
    FlashcardDraft,
    QuestionType,
    QuizAttemptResult,
    QuizSession,
    ReviewLog,
    ReviewRating,
    StudyDeck,
)
from rag_brain.domain.entities.note import Note
from rag_brain.domain.exceptions import (
    DeckNotFoundError,
    DomainError,
    FlashcardNotFoundError,
    InsufficientStudyMaterialError,
    QuizNotFoundError,
)
from rag_brain.domain.ports.learning_ports import (
    FlashcardRepositoryPort,
    QuizRepositoryPort,
    StructuredLearningGeneratorPort,
    StudyDeckRepositoryPort,
)
from rag_brain.domain.ports.note_ports import NoteRepositoryPort
from rag_brain.domain.services.learning_prompts import evaluate_quiz_answer
from rag_brain.domain.services.sm2 import calculate_next_sm2_review, compute_deck_stats

_MIN_STUDY_CONTENT_CHARS = 20


@dataclass(frozen=True, slots=True)
class DeckSummary:
    """Composite read model combining a deck with its live SM-2 statistics."""

    deck: StudyDeck
    stats: DeckStats


@dataclass(frozen=True, slots=True)
class DeckDetail:
    """Composite read model combining a deck, its stats, and all its flashcards."""

    deck: StudyDeck
    stats: DeckStats
    flashcards: tuple[Flashcard, ...]


@dataclass(frozen=True, slots=True)
class QuizSessionDetail:
    """Composite read model combining a quiz session and recorded attempts."""

    session: QuizSession
    attempts: tuple[QuizAttemptResult, ...]


@dataclass(frozen=True, slots=True)
class ReviewFlashcardOutcome:
    """Result of submitting an Anki-style SM-2 review rating for a flashcard."""

    flashcard: Flashcard
    review_log: ReviewLog


def _normalize_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _resolve_study_documents(
    note_repository: NoteRepositoryPort,
    *,
    document_ids: Sequence[str] | None = None,
    group_name: str | None = None,
) -> list[Note]:
    """Resolve and validate study documents for the selected scope."""
    cleaned_ids = [doc_id.strip() for doc_id in (document_ids or ()) if doc_id.strip()]
    cleaned_group = group_name.strip() if group_name and group_name.strip() else None

    candidates: list[Note] = []
    if cleaned_ids:
        seen: set[str] = set()
        for doc_id in cleaned_ids:
            if doc_id in seen:
                continue
            seen.add(doc_id)
            note = note_repository.get_by_id(doc_id)
            if note is not None:
                candidates.append(note)
    elif cleaned_group is not None:
        candidates = note_repository.list_all(group_name=cleaned_group)
    else:
        candidates = note_repository.list_all()

    usable = [
        doc
        for doc in candidates
        if len(doc.content.strip()) >= _MIN_STUDY_CONTENT_CHARS
    ]
    if not usable:
        raise InsufficientStudyMaterialError(
            "No usable study notes with sufficient content were found for the selected scope. "
            "Select at least one note or group with study content."
        )
    return usable


def _build_default_quiz_title(
    documents: Sequence[Note],
    *,
    group_name: str | None,
) -> str:
    if group_name and group_name.strip():
        return f"Quiz: {group_name.strip()}"
    if len(documents) == 1:
        return f"Quiz: {documents[0].title}"
    return f"Study Quiz ({len(documents)} notes)"


def _prioritize_due_cards(cards: Sequence[Flashcard]) -> list[Flashcard]:
    """Sort due flashcards so struggling cards (highest lapses) appear first."""
    return sorted(
        cards,
        key=lambda card: (
            -card.lapses,
            _normalize_utc(card.next_review_at),
            card.ease_factor,
            _normalize_utc(card.created_at),
        ),
    )


class GenerateQuizUseCase:
    """Generate and persist a grounded interactive quiz for a chosen study scope."""

    def __init__(
        self,
        *,
        note_repository: NoteRepositoryPort,
        quiz_repository: QuizRepositoryPort,
        generator: StructuredLearningGeneratorPort,
    ) -> None:
        self._note_repository = note_repository
        self._quiz_repository = quiz_repository
        self._generator = generator

    def execute(
        self,
        *,
        document_ids: Sequence[str] | None = None,
        group_name: str | None = None,
        question_count: int = 5,
        question_types: Sequence[QuestionType] | None = None,
        title: str | None = None,
        now: datetime | None = None,
    ) -> QuizSession:
        documents = _resolve_study_documents(
            self._note_repository,
            document_ids=document_ids,
            group_name=group_name,
        )
        bounded_count = max(1, min(20, question_count))
        resolved_types = tuple(question_types) if question_types else (
            QuestionType.MULTIPLE_CHOICE,
            QuestionType.TRUE_FALSE,
            QuestionType.SHORT_ANSWER,
        )

        questions = self._generator.generate_quiz(
            documents,
            question_count=bounded_count,
            question_types=resolved_types,
        )
        if not questions:
            raise InsufficientStudyMaterialError(
                "Could not generate quiz questions from the selected study material."
            )

        session_title = (
            title.strip()
            if title and title.strip()
            else _build_default_quiz_title(documents, group_name=group_name)
        )
        session = QuizSession(
            id=str(uuid.uuid4()),
            title=session_title,
            document_ids=tuple(doc.id for doc in documents),
            questions=tuple(questions),
            created_at=_normalize_utc(now or datetime.now(UTC)),
        )
        return self._quiz_repository.save_session(session)


class ListQuizSessionsUseCase:
    """List persisted quiz sessions ordered newest first."""

    def __init__(self, *, quiz_repository: QuizRepositoryPort) -> None:
        self._quiz_repository = quiz_repository

    def execute(self) -> list[QuizSession]:
        return self._quiz_repository.list_sessions()


class GetQuizSessionUseCase:
    """Retrieve a single quiz session along with its recorded attempts."""

    def __init__(self, *, quiz_repository: QuizRepositoryPort) -> None:
        self._quiz_repository = quiz_repository

    def execute(self, quiz_id: str) -> QuizSessionDetail:
        session = self._quiz_repository.get_session(quiz_id)
        if session is None:
            raise QuizNotFoundError(quiz_id)
        attempts = self._quiz_repository.list_attempts(quiz_id)
        return QuizSessionDetail(session=session, attempts=tuple(attempts))


class SubmitQuizAnswerUseCase:
    """Evaluate a user's answer for a quiz question and persist the attempt."""

    def __init__(self, *, quiz_repository: QuizRepositoryPort) -> None:
        self._quiz_repository = quiz_repository

    def execute(
        self,
        *,
        quiz_id: str,
        question_id: str,
        user_answer: str,
        now: datetime | None = None,
    ) -> QuizAttemptResult:
        session = self._quiz_repository.get_session(quiz_id)
        if session is None:
            raise QuizNotFoundError(quiz_id)

        question = next((item for item in session.questions if item.id == question_id), None)
        if question is None:
            raise DomainError(f"Question '{question_id}' does not belong to quiz '{quiz_id}'.")

        is_correct = evaluate_quiz_answer(question, user_answer)
        attempt = QuizAttemptResult(
            id=str(uuid.uuid4()),
            quiz_session_id=session.id,
            question_id=question.id,
            document_id=question.document_id,
            user_answer=user_answer.strip(),
            is_correct=is_correct,
            correct_answer=question.correct_answer,
            explanation=question.explanation,
            document_title=question.document_title,
            source_excerpt=question.source_excerpt,
            answered_at=_normalize_utc(now or datetime.now(UTC)),
        )
        return self._quiz_repository.save_attempt(attempt)


class GenerateFlashcardDraftsUseCase:
    """Generate editable unpersisted flashcard drafts for user review before saving."""

    def __init__(
        self,
        *,
        note_repository: NoteRepositoryPort,
        generator: StructuredLearningGeneratorPort,
    ) -> None:
        self._note_repository = note_repository
        self._generator = generator

    def execute(
        self,
        *,
        document_ids: Sequence[str] | None = None,
        group_name: str | None = None,
        card_count: int = 6,
    ) -> list[FlashcardDraft]:
        documents = _resolve_study_documents(
            self._note_repository,
            document_ids=document_ids,
            group_name=group_name,
        )
        bounded_count = max(1, min(30, card_count))
        return self._generator.generate_flashcard_drafts(documents, card_count=bounded_count)


class CreateDeckUseCase:
    """Create a study deck and optionally persist initial approved flashcards."""

    def __init__(
        self,
        *,
        deck_repository: StudyDeckRepositoryPort,
        flashcard_repository: FlashcardRepositoryPort,
    ) -> None:
        self._deck_repository = deck_repository
        self._flashcard_repository = flashcard_repository

    def execute(
        self,
        *,
        title: str,
        description: str = "",
        document_ids: Sequence[str] = (),
        group_name: str | None = None,
        initial_cards: Sequence[FlashcardDraft] = (),
        now: datetime | None = None,
    ) -> DeckDetail:
        timestamp = _normalize_utc(now or datetime.now(UTC))
        deck = StudyDeck.create(
            title=title,
            description=description,
            document_ids=document_ids,
            group_name=group_name,
            now=timestamp,
        )
        saved_deck = self._deck_repository.create(deck)

        saved_cards: list[Flashcard] = []
        if initial_cards:
            cards_to_save = [
                Flashcard.create(
                    deck_id=saved_deck.id,
                    front=draft.front,
                    back=draft.back,
                    document_id=draft.document_id,
                    section_title=draft.section_title,
                    source_excerpt=draft.source_excerpt,
                    now=timestamp,
                )
                for draft in initial_cards
            ]
            saved_cards = self._flashcard_repository.add_many(cards_to_save)

        stats = compute_deck_stats(saved_cards, timestamp)
        return DeckDetail(deck=saved_deck, stats=stats, flashcards=tuple(saved_cards))


class ListDecksUseCase:
    """List all study decks enriched with live SM-2 mastery statistics."""

    def __init__(
        self,
        *,
        deck_repository: StudyDeckRepositoryPort,
        flashcard_repository: FlashcardRepositoryPort,
    ) -> None:
        self._deck_repository = deck_repository
        self._flashcard_repository = flashcard_repository

    def execute(self, *, now: datetime | None = None) -> list[DeckSummary]:
        timestamp = _normalize_utc(now or datetime.now(UTC))
        decks = self._deck_repository.list_all()
        summaries: list[DeckSummary] = []
        for deck in decks:
            cards = self._flashcard_repository.list_by_deck(deck.id)
            stats = compute_deck_stats(cards, timestamp)
            summaries.append(DeckSummary(deck=deck, stats=stats))
        return summaries


class GetDeckDetailUseCase:
    """Fetch a single deck along with its SM-2 stats and flashcards."""

    def __init__(
        self,
        *,
        deck_repository: StudyDeckRepositoryPort,
        flashcard_repository: FlashcardRepositoryPort,
    ) -> None:
        self._deck_repository = deck_repository
        self._flashcard_repository = flashcard_repository

    def execute(self, deck_id: str, *, now: datetime | None = None) -> DeckDetail:
        deck = self._deck_repository.get_by_id(deck_id)
        if deck is None:
            raise DeckNotFoundError(deck_id)
        timestamp = _normalize_utc(now or datetime.now(UTC))
        cards = self._flashcard_repository.list_by_deck(deck.id)
        stats = compute_deck_stats(cards, timestamp)
        return DeckDetail(deck=deck, stats=stats, flashcards=tuple(cards))


class DeleteDeckUseCase:
    """Delete a study deck and cascade-remove its flashcards."""

    def __init__(self, *, deck_repository: StudyDeckRepositoryPort) -> None:
        self._deck_repository = deck_repository

    def execute(self, deck_id: str) -> None:
        deleted = self._deck_repository.delete(deck_id)
        if not deleted:
            raise DeckNotFoundError(deck_id)


class AddFlashcardsToDeckUseCase:
    """Add one or more approved or manually created flashcards to an existing deck."""

    def __init__(
        self,
        *,
        deck_repository: StudyDeckRepositoryPort,
        flashcard_repository: FlashcardRepositoryPort,
    ) -> None:
        self._deck_repository = deck_repository
        self._flashcard_repository = flashcard_repository

    def execute(
        self,
        *,
        deck_id: str,
        drafts: Sequence[FlashcardDraft],
        now: datetime | None = None,
    ) -> list[Flashcard]:
        deck = self._deck_repository.get_by_id(deck_id)
        if deck is None:
            raise DeckNotFoundError(deck_id)
        if not drafts:
            return []
        timestamp = _normalize_utc(now or datetime.now(UTC))
        cards = [
            Flashcard.create(
                deck_id=deck.id,
                front=draft.front,
                back=draft.back,
                document_id=draft.document_id,
                section_title=draft.section_title,
                source_excerpt=draft.source_excerpt,
                now=timestamp,
            )
            for draft in drafts
        ]
        return self._flashcard_repository.add_many(cards)


class UpdateFlashcardUseCase:
    """Update editable text fields of a flashcard while preserving SM-2 progress."""

    def __init__(self, *, flashcard_repository: FlashcardRepositoryPort) -> None:
        self._flashcard_repository = flashcard_repository

    def execute(
        self,
        *,
        flashcard_id: str,
        front: str,
        back: str,
        section_title: str | None = None,
        source_excerpt: str | None = None,
        now: datetime | None = None,
    ) -> Flashcard:
        existing = self._flashcard_repository.get_by_id(flashcard_id)
        if existing is None:
            raise FlashcardNotFoundError(flashcard_id)

        cleaned_front = front.strip()
        cleaned_back = back.strip()
        if not cleaned_front:
            raise DomainError("Flashcard front cannot be empty.")
        if not cleaned_back:
            raise DomainError("Flashcard back cannot be empty.")

        updated = Flashcard(
            id=existing.id,
            deck_id=existing.deck_id,
            document_id=existing.document_id,
            section_title=(
                existing.section_title
                if section_title is None
                else (section_title.strip() or None)
            ),
            front=cleaned_front,
            back=cleaned_back,
            source_excerpt=(
                existing.source_excerpt
                if source_excerpt is None
                else (source_excerpt.strip() or None)
            ),
            repetitions=existing.repetitions,
            interval_days=existing.interval_days,
            ease_factor=existing.ease_factor,
            lapses=existing.lapses,
            next_review_at=existing.next_review_at,
            last_reviewed_at=existing.last_reviewed_at,
            created_at=existing.created_at,
            updated_at=_normalize_utc(now or datetime.now(UTC)),
        )
        return self._flashcard_repository.update(updated)


class DeleteFlashcardUseCase:
    """Delete a single flashcard by identifier."""

    def __init__(self, *, flashcard_repository: FlashcardRepositoryPort) -> None:
        self._flashcard_repository = flashcard_repository

    def execute(self, flashcard_id: str) -> None:
        deleted = self._flashcard_repository.delete(flashcard_id)
        if not deleted:
            raise FlashcardNotFoundError(flashcard_id)


class GetDueFlashcardsUseCase:
    """Fetch due flashcards for a deck prioritized to reinforce errors first."""

    def __init__(
        self,
        *,
        deck_repository: StudyDeckRepositoryPort,
        flashcard_repository: FlashcardRepositoryPort,
    ) -> None:
        self._deck_repository = deck_repository
        self._flashcard_repository = flashcard_repository

    def execute(
        self,
        deck_id: str,
        *,
        limit: int | None = None,
        now: datetime | None = None,
    ) -> list[Flashcard]:
        deck = self._deck_repository.get_by_id(deck_id)
        if deck is None:
            raise DeckNotFoundError(deck_id)
        timestamp = _normalize_utc(now or datetime.now(UTC))
        due_cards = self._flashcard_repository.list_due_by_deck(
            deck_id,
            now=timestamp,
            limit=limit,
        )
        ordered = _prioritize_due_cards(due_cards)
        return ordered[:limit] if limit is not None else ordered


class ReviewFlashcardUseCase:
    """Apply an Anki-style SM-2 rating to a flashcard and persist the review log."""

    def __init__(self, *, flashcard_repository: FlashcardRepositoryPort) -> None:
        self._flashcard_repository = flashcard_repository

    def execute(
        self,
        *,
        flashcard_id: str,
        rating: ReviewRating,
        now: datetime | None = None,
    ) -> ReviewFlashcardOutcome:
        existing = self._flashcard_repository.get_by_id(flashcard_id)
        if existing is None:
            raise FlashcardNotFoundError(flashcard_id)

        timestamp = _normalize_utc(now or datetime.now(UTC))
        sm2 = calculate_next_sm2_review(
            repetitions=existing.repetitions,
            interval_days=existing.interval_days,
            ease_factor=existing.ease_factor,
            lapses=existing.lapses,
            rating=rating,
            now=timestamp,
        )

        updated_card = Flashcard(
            id=existing.id,
            deck_id=existing.deck_id,
            document_id=existing.document_id,
            section_title=existing.section_title,
            front=existing.front,
            back=existing.back,
            source_excerpt=existing.source_excerpt,
            repetitions=sm2.repetitions,
            interval_days=sm2.interval_days,
            ease_factor=sm2.ease_factor,
            lapses=sm2.lapses,
            next_review_at=sm2.next_review_at,
            last_reviewed_at=timestamp,
            created_at=existing.created_at,
            updated_at=timestamp,
        )
        saved_card = self._flashcard_repository.update(updated_card)

        review_log = ReviewLog(
            id=str(uuid.uuid4()),
            flashcard_id=existing.id,
            rating=rating,
            previous_interval_days=existing.interval_days,
            new_interval_days=sm2.interval_days,
            previous_ease_factor=existing.ease_factor,
            new_ease_factor=sm2.ease_factor,
            reviewed_at=timestamp,
        )
        saved_log = self._flashcard_repository.add_review_log(review_log)
        return ReviewFlashcardOutcome(flashcard=saved_card, review_log=saved_log)
