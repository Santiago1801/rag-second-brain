"""Unit tests for Active Learning application use cases using in-memory fakes."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import pytest

from rag_brain.application.use_cases.learning import (
    AddFlashcardsToDeckUseCase,
    CreateDeckUseCase,
    DeleteDeckUseCase,
    DeleteFlashcardUseCase,
    GenerateFlashcardDraftsUseCase,
    GenerateQuizUseCase,
    GetDeckDetailUseCase,
    GetDueFlashcardsUseCase,
    GetQuizSessionUseCase,
    ListDecksUseCase,
    ListQuizSessionsUseCase,
    ReviewFlashcardUseCase,
    SubmitQuizAnswerUseCase,
    UpdateFlashcardUseCase,
)
from rag_brain.domain.entities.learning import (
    Flashcard,
    FlashcardDraft,
    QuestionType,
    QuizAttemptResult,
    QuizQuestion,
    QuizSession,
    ReviewLog,
    ReviewRating,
    StudyDeck,
)
from rag_brain.domain.entities.note import Note
from rag_brain.domain.exceptions import (
    DeckNotFoundError,
    FlashcardNotFoundError,
    InsufficientStudyMaterialError,
    QuizNotFoundError,
)

BASE_NOW = datetime(2026, 4, 14, 10, 0, tzinfo=UTC)


class InMemoryNoteRepo:
    def __init__(self, notes: Sequence[Note] = ()) -> None:
        self._notes: dict[str, Note] = {note.id: note for note in notes}

    def save(self, note: Note) -> Note:
        self._notes[note.id] = note
        return note

    def get_by_id(self, note_id: str) -> Note | None:
        return self._notes.get(note_id)

    def list_all(
        self,
        *,
        group_name: str | None = None,
        tag: str | None = None,
    ) -> list[Note]:
        results = list(self._notes.values())
        if group_name is not None:
            results = [n for n in results if n.group_name == group_name]
        if tag is not None:
            results = [n for n in results if tag in n.tags]
        return results

    def delete(self, note_id: str) -> bool:
        return self._notes.pop(note_id, None) is not None


class InMemoryDeckRepo:
    def __init__(self) -> None:
        self._decks: dict[str, StudyDeck] = {}

    def create(self, deck: StudyDeck) -> StudyDeck:
        self._decks[deck.id] = deck
        return deck

    def get_by_id(self, deck_id: str) -> StudyDeck | None:
        return self._decks.get(deck_id)

    def list_all(self) -> list[StudyDeck]:
        return sorted(self._decks.values(), key=lambda d: d.updated_at, reverse=True)

    def delete(self, deck_id: str) -> bool:
        return self._decks.pop(deck_id, None) is not None


class InMemoryFlashcardRepo:
    def __init__(self) -> None:
        self._cards: dict[str, Flashcard] = {}
        self._logs: dict[str, list[ReviewLog]] = {}

    def add_many(self, cards: Sequence[Flashcard]) -> list[Flashcard]:
        for card in cards:
            self._cards[card.id] = card
        return list(cards)

    def get_by_id(self, flashcard_id: str) -> Flashcard | None:
        return self._cards.get(flashcard_id)

    def list_by_deck(self, deck_id: str) -> list[Flashcard]:
        return [c for c in self._cards.values() if c.deck_id == deck_id]

    def list_due_by_deck(
        self,
        deck_id: str,
        *,
        now: datetime,
        limit: int | None = None,
    ) -> list[Flashcard]:
        due = [c for c in self._cards.values() if c.deck_id == deck_id and c.next_review_at <= now]
        return due[:limit] if limit is not None else due

    def update(self, card: Flashcard) -> Flashcard:
        self._cards[card.id] = card
        return card

    def delete(self, flashcard_id: str) -> bool:
        return self._cards.pop(flashcard_id, None) is not None

    def add_review_log(self, log: ReviewLog) -> ReviewLog:
        self._logs.setdefault(log.flashcard_id, []).append(log)
        return log

    def list_review_logs(self, flashcard_id: str) -> list[ReviewLog]:
        return list(self._logs.get(flashcard_id, []))


class InMemoryQuizRepo:
    def __init__(self) -> None:
        self._sessions: dict[str, QuizSession] = {}
        self._attempts: dict[str, list[QuizAttemptResult]] = {}

    def save_session(self, session: QuizSession) -> QuizSession:
        self._sessions[session.id] = session
        return session

    def get_session(self, quiz_id: str) -> QuizSession | None:
        return self._sessions.get(quiz_id)

    def list_sessions(self) -> list[QuizSession]:
        return sorted(self._sessions.values(), key=lambda s: s.created_at, reverse=True)

    def save_attempt(self, attempt: QuizAttemptResult) -> QuizAttemptResult:
        self._attempts.setdefault(attempt.quiz_session_id, []).append(attempt)
        return attempt

    def list_attempts(self, quiz_session_id: str) -> list[QuizAttemptResult]:
        return list(self._attempts.get(quiz_session_id, []))


class FakeLearningGenerator:
    def generate_quiz(
        self,
        documents: Sequence[Note],
        *,
        question_count: int,
        question_types: Sequence[QuestionType],
    ) -> list[QuizQuestion]:
        doc = documents[0]
        return [
            QuizQuestion(
                id="q-1",
                question_type=QuestionType.MULTIPLE_CHOICE,
                prompt="Which layer defines Ports in Hexagonal Architecture?",
                options=("Domain", "Infrastructure", "Presentation"),
                correct_answer="Domain",
                explanation="Domain owns the ports so outer layers depend inward.",
                document_id=doc.id,
                document_title=doc.title,
                source_excerpt="Domain owns all Protocol ports.",
            )
        ]

    def generate_flashcard_drafts(
        self,
        documents: Sequence[Note],
        *,
        card_count: int,
    ) -> list[FlashcardDraft]:
        doc = documents[0]
        return [
            FlashcardDraft(
                document_id=doc.id,
                section_title="Ports & Adapters",
                front="What does DIP stand for?",
                back="Dependency Inversion Principle",
                source_excerpt="Use cases depend only on domain Protocols.",
            )
        ]


def _make_note(note_id: str = "n-1", group: str = "Architecture") -> Note:
    return Note.create(
        note_id=note_id,
        title="Hexagonal Architecture",
        content=(
            "In Hexagonal Architecture, the domain owns all Protocol ports and "
            "outer layers implement them without polluting business rules."
        ),
        group_name=group,
    )


def test_generate_quiz_and_submit_answers_flow() -> None:
    note = _make_note()
    note_repo = InMemoryNoteRepo([note])
    quiz_repo = InMemoryQuizRepo()
    generator = FakeLearningGenerator()

    gen_uc = GenerateQuizUseCase(
        note_repository=note_repo,
        quiz_repository=quiz_repo,
        generator=generator,
    )
    session = gen_uc.execute(document_ids=[note.id], question_count=1, now=BASE_NOW)

    assert session.document_ids == (note.id,)
    assert len(session.questions) == 1
    assert len(ListQuizSessionsUseCase(quiz_repository=quiz_repo).execute()) == 1

    submit_uc = SubmitQuizAnswerUseCase(quiz_repository=quiz_repo)
    correct_attempt = submit_uc.execute(
        quiz_id=session.id,
        question_id="q-1",
        user_answer="Domain",
        now=BASE_NOW,
    )
    wrong_attempt = submit_uc.execute(
        quiz_id=session.id,
        question_id="q-1",
        user_answer="Infrastructure",
        now=BASE_NOW + timedelta(seconds=10),
    )

    assert correct_attempt.is_correct is True
    assert wrong_attempt.is_correct is False
    assert wrong_attempt.source_excerpt == "Domain owns all Protocol ports."

    detail = GetQuizSessionUseCase(quiz_repository=quiz_repo).execute(session.id)
    assert len(detail.attempts) == 2

    with pytest.raises(QuizNotFoundError):
        GetQuizSessionUseCase(quiz_repository=quiz_repo).execute("missing-quiz")


def test_generate_quiz_and_drafts_reject_insufficient_material() -> None:
    empty_note = Note.create(note_id="empty-1", title="Tiny", content="short")
    note_repo = InMemoryNoteRepo([empty_note])
    quiz_repo = InMemoryQuizRepo()
    generator = FakeLearningGenerator()

    with pytest.raises(InsufficientStudyMaterialError):
        GenerateQuizUseCase(
            note_repository=note_repo,
            quiz_repository=quiz_repo,
            generator=generator,
        ).execute(document_ids=["empty-1"])

    with pytest.raises(InsufficientStudyMaterialError):
        GenerateFlashcardDraftsUseCase(
            note_repository=note_repo,
            generator=generator,
        ).execute(group_name="NonExistent")


def test_flashcard_drafts_deck_crud_due_queue_priority_and_sm2_review() -> None:
    note = _make_note()
    note_repo = InMemoryNoteRepo([note])
    deck_repo = InMemoryDeckRepo()
    card_repo = InMemoryFlashcardRepo()
    generator = FakeLearningGenerator()

    # 1. Generate drafts without persisting
    drafts = GenerateFlashcardDraftsUseCase(
        note_repository=note_repo,
        generator=generator,
    ).execute(group_name="Architecture", card_count=2)
    assert len(drafts) == 1
    assert deck_repo.list_all() == []

    # 2. Create deck with approved drafts
    created = CreateDeckUseCase(
        deck_repository=deck_repo,
        flashcard_repository=card_repo,
    ).execute(
        title="Architecture Deck",
        description="Core SOLID and Hexagonal cards",
        document_ids=[note.id],
        group_name="Architecture",
        initial_cards=drafts,
        now=BASE_NOW,
    )
    assert created.stats.total_cards == 1
    assert created.stats.due_cards == 1

    # 3. Add two more cards and edit one
    added = AddFlashcardsToDeckUseCase(
        deck_repository=deck_repo,
        flashcard_repository=card_repo,
    ).execute(
        deck_id=created.deck.id,
        drafts=[
            FlashcardDraft(note.id, "SM-2", "Card B front", "Card B back", None),
            FlashcardDraft(note.id, "SM-2", "Card C front", "Card C back", None),
        ],
        now=BASE_NOW + timedelta(seconds=5),
    )
    assert len(added) == 2

    edited = UpdateFlashcardUseCase(flashcard_repository=card_repo).execute(
        flashcard_id=added[0].id,
        front="Updated B front",
        back="Updated B back",
        now=BASE_NOW + timedelta(seconds=10),
    )
    assert edited.front == "Updated B front"
    assert edited.repetitions == 0

    # 4. Review Card B as AGAIN (lapses=1, due immediately) and Card C as EASY (future due)
    review_uc = ReviewFlashcardUseCase(flashcard_repository=card_repo)
    again_outcome = review_uc.execute(
        flashcard_id=edited.id,
        rating=ReviewRating.AGAIN,
        now=BASE_NOW + timedelta(minutes=1),
    )
    assert again_outcome.flashcard.lapses == 1
    assert again_outcome.flashcard.interval_days == 0
    assert again_outcome.review_log.rating == ReviewRating.AGAIN
    assert len(card_repo.list_review_logs(edited.id)) == 1

    easy_outcome = review_uc.execute(
        flashcard_id=added[1].id,
        rating=ReviewRating.EASY,
        now=BASE_NOW + timedelta(minutes=1),
    )
    assert easy_outcome.flashcard.interval_days == 4

    # 5. Due queue must prioritize Card B (lapses=1) BEFORE initial card (lapses=0),
    # and exclude Card C (scheduled 4 days out)
    due = GetDueFlashcardsUseCase(
        deck_repository=deck_repo,
        flashcard_repository=card_repo,
    ).execute(created.deck.id, now=BASE_NOW + timedelta(minutes=2))
    assert [c.id for c in due] == [edited.id, created.flashcards[0].id]

    # 6. List decks & get detail reflect stats accurately
    summaries = ListDecksUseCase(
        deck_repository=deck_repo,
        flashcard_repository=card_repo,
    ).execute(now=BASE_NOW + timedelta(minutes=2))
    assert len(summaries) == 1
    assert summaries[0].stats.due_cards == 2
    assert summaries[0].stats.struggling_cards == 1

    detail = GetDeckDetailUseCase(
        deck_repository=deck_repo,
        flashcard_repository=card_repo,
    ).execute(created.deck.id, now=BASE_NOW + timedelta(minutes=2))
    assert len(detail.flashcards) == 3

    # 7. Delete flashcard & delete deck
    DeleteFlashcardUseCase(flashcard_repository=card_repo).execute(added[1].id)
    with pytest.raises(FlashcardNotFoundError):
        DeleteFlashcardUseCase(flashcard_repository=card_repo).execute(added[1].id)

    DeleteDeckUseCase(deck_repository=deck_repo).execute(created.deck.id)
    with pytest.raises(DeckNotFoundError):
        DeleteDeckUseCase(deck_repository=deck_repo).execute(created.deck.id)


def test_learning_openapi_routes_registered() -> None:
    from rag_brain.presentation.main import create_app

    app = create_app()
    paths = set(app.openapi()["paths"].keys())
    expected_paths = {
        "/api/v1/learning/quizzes/generate",
        "/api/v1/learning/quizzes",
        "/api/v1/learning/quizzes/{quiz_id}",
        "/api/v1/learning/quizzes/{quiz_id}/answer",
        "/api/v1/learning/flashcards/generate-drafts",
        "/api/v1/learning/decks",
        "/api/v1/learning/decks/{deck_id}",
        "/api/v1/learning/decks/{deck_id}/flashcards",
        "/api/v1/learning/flashcards/{flashcard_id}",
        "/api/v1/learning/decks/{deck_id}/due",
        "/api/v1/learning/flashcards/{flashcard_id}/review",
    }
    assert expected_paths.issubset(paths)
