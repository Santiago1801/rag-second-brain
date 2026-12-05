"""Pydantic v2 HTTP request and response DTOs for the Active Learning API."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from rag_brain.application.use_cases.learning import (
    DeckDetail,
    DeckSummary,
    QuizSessionDetail,
    ReviewFlashcardOutcome,
)
from rag_brain.domain.entities.learning import (
    DeckStats,
    Flashcard,
    FlashcardDraft,
    QuestionType,
    QuizAttemptResult,
    QuizQuestion,
    QuizSession,
    ReviewLog,
    ReviewRating,
)


class GenerateQuizRequest(BaseModel):
    """Payload for generating a grounded quiz from selected notes or a group."""

    document_ids: list[str] = Field(default_factory=list)
    group_name: str | None = None
    question_count: int = Field(default=5, ge=1, le=20)
    question_types: list[QuestionType] = Field(
        default_factory=lambda: [
            QuestionType.MULTIPLE_CHOICE,
            QuestionType.TRUE_FALSE,
            QuestionType.SHORT_ANSWER,
        ]
    )
    title: str | None = None


class QuizQuestionResponse(BaseModel):
    """Serialized quiz question returned to the frontend."""

    id: str
    question_type: QuestionType
    prompt: str
    options: list[str]
    correct_answer: str
    explanation: str
    document_id: str | None
    document_title: str | None
    source_excerpt: str | None

    @classmethod
    def from_domain(cls, question: QuizQuestion) -> QuizQuestionResponse:
        return cls(
            id=question.id,
            question_type=question.question_type,
            prompt=question.prompt,
            options=list(question.options),
            correct_answer=question.correct_answer,
            explanation=question.explanation,
            document_id=question.document_id,
            document_title=question.document_title,
            source_excerpt=question.source_excerpt,
        )


class QuizSessionResponse(BaseModel):
    """Serialized persisted quiz session."""

    id: str
    title: str
    document_ids: list[str]
    questions: list[QuizQuestionResponse]
    created_at: datetime

    @classmethod
    def from_domain(cls, session: QuizSession) -> QuizSessionResponse:
        return cls(
            id=session.id,
            title=session.title,
            document_ids=list(session.document_ids),
            questions=[QuizQuestionResponse.from_domain(q) for q in session.questions],
            created_at=session.created_at,
        )


class SubmitQuizAnswerRequest(BaseModel):
    """Payload for answering a single question in a quiz session."""

    question_id: str = Field(min_length=1)
    user_answer: str = Field(min_length=1)


class QuizAttemptResultResponse(BaseModel):
    """Immediate evaluation feedback and source citation for a submitted quiz answer."""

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

    @classmethod
    def from_domain(cls, attempt: QuizAttemptResult) -> QuizAttemptResultResponse:
        return cls(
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
            answered_at=attempt.answered_at,
        )


class QuizSessionDetailResponse(QuizSessionResponse):
    """Quiz session including previously recorded attempts."""

    attempts: list[QuizAttemptResultResponse] = Field(default_factory=list)

    @classmethod
    def from_detail(cls, detail: QuizSessionDetail) -> QuizSessionDetailResponse:
        return cls(
            id=detail.session.id,
            title=detail.session.title,
            document_ids=list(detail.session.document_ids),
            questions=[QuizQuestionResponse.from_domain(q) for q in detail.session.questions],
            created_at=detail.session.created_at,
            attempts=[QuizAttemptResultResponse.from_domain(a) for a in detail.attempts],
        )


class GenerateFlashcardDraftsRequest(BaseModel):
    """Payload for generating editable unpersisted flashcard drafts."""

    document_ids: list[str] = Field(default_factory=list)
    group_name: str | None = None
    card_count: int = Field(default=6, ge=1, le=30)


class FlashcardDraftPayload(BaseModel):
    """Editable flashcard draft transferred between API and UI."""

    document_id: str | None = None
    section_title: str | None = None
    front: str = Field(min_length=1)
    back: str = Field(min_length=1)
    source_excerpt: str | None = None

    @classmethod
    def from_domain(cls, draft: FlashcardDraft) -> FlashcardDraftPayload:
        return cls(
            document_id=draft.document_id,
            section_title=draft.section_title,
            front=draft.front,
            back=draft.back,
            source_excerpt=draft.source_excerpt,
        )

    def to_domain(self) -> FlashcardDraft:
        return FlashcardDraft(
            document_id=self.document_id,
            section_title=self.section_title,
            front=self.front,
            back=self.back,
            source_excerpt=self.source_excerpt,
        )


class GenerateFlashcardDraftsResponse(BaseModel):
    """Response wrapper containing generated flashcard drafts."""

    drafts: list[FlashcardDraftPayload]


class CreateDeckRequest(BaseModel):
    """Payload for creating a study deck with optional initial approved flashcards."""

    title: str = Field(min_length=1, max_length=255)
    description: str = ""
    document_ids: list[str] = Field(default_factory=list)
    group_name: str | None = None
    initial_cards: list[FlashcardDraftPayload] = Field(default_factory=list)


class DeckStatsResponse(BaseModel):
    """Serialized deck mastery and review queue metrics."""

    total_cards: int
    due_cards: int
    mastered_cards: int
    struggling_cards: int
    mastery_percent: float

    @classmethod
    def from_domain(cls, stats: DeckStats) -> DeckStatsResponse:
        return cls(
            total_cards=stats.total_cards,
            due_cards=stats.due_cards,
            mastered_cards=stats.mastered_cards,
            struggling_cards=stats.struggling_cards,
            mastery_percent=stats.mastery_percent,
        )


class FlashcardResponse(BaseModel):
    """Serialized persisted flashcard with SM-2 state."""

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
    def from_domain(cls, card: Flashcard) -> FlashcardResponse:
        return cls(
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
            next_review_at=card.next_review_at,
            last_reviewed_at=card.last_reviewed_at,
            created_at=card.created_at,
            updated_at=card.updated_at,
        )


class StudyDeckSummaryResponse(BaseModel):
    """Study deck metadata paired with live SM-2 statistics."""

    id: str
    title: str
    description: str
    document_ids: list[str]
    group_name: str | None
    created_at: datetime
    updated_at: datetime
    stats: DeckStatsResponse

    @classmethod
    def from_summary(cls, summary: DeckSummary) -> StudyDeckSummaryResponse:
        return cls(
            id=summary.deck.id,
            title=summary.deck.title,
            description=summary.deck.description,
            document_ids=list(summary.deck.document_ids),
            group_name=summary.deck.group_name,
            created_at=summary.deck.created_at,
            updated_at=summary.deck.updated_at,
            stats=DeckStatsResponse.from_domain(summary.stats),
        )


class DeckDetailResponse(StudyDeckSummaryResponse):
    """Full deck view including all persisted flashcards."""

    flashcards: list[FlashcardResponse]

    @classmethod
    def from_detail(cls, detail: DeckDetail) -> DeckDetailResponse:
        return cls(
            id=detail.deck.id,
            title=detail.deck.title,
            description=detail.deck.description,
            document_ids=list(detail.deck.document_ids),
            group_name=detail.deck.group_name,
            created_at=detail.deck.created_at,
            updated_at=detail.deck.updated_at,
            stats=DeckStatsResponse.from_domain(detail.stats),
            flashcards=[FlashcardResponse.from_domain(card) for card in detail.flashcards],
        )


class AddFlashcardsRequest(BaseModel):
    """Payload for appending one or more flashcards to an existing deck."""

    cards: list[FlashcardDraftPayload] = Field(min_length=1)


class UpdateFlashcardRequest(BaseModel):
    """Payload for editing an existing flashcard's text fields."""

    front: str = Field(min_length=1)
    back: str = Field(min_length=1)
    section_title: str | None = None
    source_excerpt: str | None = None


class ReviewFlashcardRequest(BaseModel):
    """Payload for submitting an Anki-style SM-2 review rating."""

    rating: ReviewRating


class ReviewLogResponse(BaseModel):
    """Serialized SM-2 review audit log entry."""

    id: str
    flashcard_id: str
    rating: ReviewRating
    previous_interval_days: int
    new_interval_days: int
    previous_ease_factor: float
    new_ease_factor: float
    reviewed_at: datetime

    @classmethod
    def from_domain(cls, log: ReviewLog) -> ReviewLogResponse:
        return cls(
            id=log.id,
            flashcard_id=log.flashcard_id,
            rating=log.rating,
            previous_interval_days=log.previous_interval_days,
            new_interval_days=log.new_interval_days,
            previous_ease_factor=log.previous_ease_factor,
            new_ease_factor=log.new_ease_factor,
            reviewed_at=log.reviewed_at,
        )


class ReviewFlashcardResponse(BaseModel):
    """Updated flashcard state and recorded SM-2 review log."""

    flashcard: FlashcardResponse
    review_log: ReviewLogResponse

    @classmethod
    def from_outcome(cls, outcome: ReviewFlashcardOutcome) -> ReviewFlashcardResponse:
        return cls(
            flashcard=FlashcardResponse.from_domain(outcome.flashcard),
            review_log=ReviewLogResponse.from_domain(outcome.review_log),
        )
