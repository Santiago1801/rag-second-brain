"""HTTP router for Active Learning (quizzes, editable flashcards, decks, and SM-2 reviews)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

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
from rag_brain.presentation.dependencies import (
    get_add_flashcards_to_deck_use_case,
    get_create_deck_use_case,
    get_delete_deck_use_case,
    get_delete_flashcard_use_case,
    get_generate_flashcard_drafts_use_case,
    get_generate_quiz_use_case,
    get_get_deck_detail_use_case,
    get_get_due_flashcards_use_case,
    get_get_quiz_session_use_case,
    get_list_decks_use_case,
    get_list_quiz_sessions_use_case,
    get_review_flashcard_use_case,
    get_submit_quiz_answer_use_case,
    get_update_flashcard_use_case,
)
from rag_brain.presentation.schemas.learning import (
    AddFlashcardsRequest,
    CreateDeckRequest,
    DeckDetailResponse,
    FlashcardDraftPayload,
    FlashcardResponse,
    GenerateFlashcardDraftsRequest,
    GenerateFlashcardDraftsResponse,
    GenerateQuizRequest,
    QuizAttemptResultResponse,
    QuizSessionDetailResponse,
    QuizSessionResponse,
    ReviewFlashcardRequest,
    ReviewFlashcardResponse,
    StudyDeckSummaryResponse,
    SubmitQuizAnswerRequest,
    UpdateFlashcardRequest,
)

router = APIRouter(prefix="/api/v1/learning", tags=["learning"])


@router.post(
    "/quizzes/generate",
    response_model=QuizSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_quiz(
    payload: GenerateQuizRequest,
    use_case: Annotated[GenerateQuizUseCase, Depends(get_generate_quiz_use_case)],
) -> QuizSessionResponse:
    """Generate and persist a structured quiz grounded in the selected notes or group."""
    session = use_case.execute(
        document_ids=payload.document_ids,
        group_name=payload.group_name,
        question_count=payload.question_count,
        question_types=payload.question_types,
        title=payload.title,
    )
    return QuizSessionResponse.from_domain(session)


@router.get("/quizzes", response_model=list[QuizSessionResponse])
def list_quizzes(
    use_case: Annotated[ListQuizSessionsUseCase, Depends(get_list_quiz_sessions_use_case)],
) -> list[QuizSessionResponse]:
    """List persisted quiz sessions ordered newest first."""
    sessions = use_case.execute()
    return [QuizSessionResponse.from_domain(item) for item in sessions]


@router.get("/quizzes/{quiz_id}", response_model=QuizSessionDetailResponse)
def get_quiz(
    quiz_id: str,
    use_case: Annotated[GetQuizSessionUseCase, Depends(get_get_quiz_session_use_case)],
) -> QuizSessionDetailResponse:
    """Retrieve a single quiz session along with recorded attempts."""
    detail = use_case.execute(quiz_id)
    return QuizSessionDetailResponse.from_detail(detail)


@router.post("/quizzes/{quiz_id}/answer", response_model=QuizAttemptResultResponse)
def submit_quiz_answer(
    quiz_id: str,
    payload: SubmitQuizAnswerRequest,
    use_case: Annotated[SubmitQuizAnswerUseCase, Depends(get_submit_quiz_answer_use_case)],
) -> QuizAttemptResultResponse:
    """Evaluate a user answer and return immediate feedback with source citation."""
    attempt = use_case.execute(
        quiz_id=quiz_id,
        question_id=payload.question_id,
        user_answer=payload.user_answer,
    )
    return QuizAttemptResultResponse.from_domain(attempt)


@router.post("/flashcards/generate-drafts", response_model=GenerateFlashcardDraftsResponse)
def generate_flashcard_drafts(
    payload: GenerateFlashcardDraftsRequest,
    use_case: Annotated[
        GenerateFlashcardDraftsUseCase,
        Depends(get_generate_flashcard_drafts_use_case),
    ],
) -> GenerateFlashcardDraftsResponse:
    """Generate unpersisted flashcard drafts for user review, editing, and approval."""
    drafts = use_case.execute(
        document_ids=payload.document_ids,
        group_name=payload.group_name,
        card_count=payload.card_count,
    )
    return GenerateFlashcardDraftsResponse(
        drafts=[FlashcardDraftPayload.from_domain(draft) for draft in drafts]
    )


@router.post("/decks", response_model=DeckDetailResponse, status_code=status.HTTP_201_CREATED)
def create_deck(
    payload: CreateDeckRequest,
    use_case: Annotated[CreateDeckUseCase, Depends(get_create_deck_use_case)],
) -> DeckDetailResponse:
    """Create a study deck with optional initial approved flashcards."""
    detail = use_case.execute(
        title=payload.title,
        description=payload.description,
        document_ids=payload.document_ids,
        group_name=payload.group_name,
        initial_cards=[item.to_domain() for item in payload.initial_cards],
    )
    return DeckDetailResponse.from_detail(detail)


@router.get("/decks", response_model=list[StudyDeckSummaryResponse])
def list_decks(
    use_case: Annotated[ListDecksUseCase, Depends(get_list_decks_use_case)],
) -> list[StudyDeckSummaryResponse]:
    """List persisted study decks with live SM-2 mastery and due-queue counts."""
    summaries = use_case.execute()
    return [StudyDeckSummaryResponse.from_summary(item) for item in summaries]


@router.get("/decks/{deck_id}", response_model=DeckDetailResponse)
def get_deck_detail(
    deck_id: str,
    use_case: Annotated[GetDeckDetailUseCase, Depends(get_get_deck_detail_use_case)],
) -> DeckDetailResponse:
    """Fetch a deck's metadata, SM-2 statistics, and full flashcard list."""
    detail = use_case.execute(deck_id)
    return DeckDetailResponse.from_detail(detail)


@router.delete("/decks/{deck_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_deck(
    deck_id: str,
    use_case: Annotated[DeleteDeckUseCase, Depends(get_delete_deck_use_case)],
) -> Response:
    """Delete a study deck and all of its flashcards."""
    use_case.execute(deck_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/decks/{deck_id}/flashcards",
    response_model=list[FlashcardResponse],
    status_code=status.HTTP_201_CREATED,
)
def add_flashcards_to_deck(
    deck_id: str,
    payload: AddFlashcardsRequest,
    use_case: Annotated[
        AddFlashcardsToDeckUseCase,
        Depends(get_add_flashcards_to_deck_use_case),
    ],
) -> list[FlashcardResponse]:
    """Append one or more flashcards to an existing study deck."""
    cards = use_case.execute(
        deck_id=deck_id,
        drafts=[item.to_domain() for item in payload.cards],
    )
    return [FlashcardResponse.from_domain(card) for card in cards]


@router.put("/flashcards/{flashcard_id}", response_model=FlashcardResponse)
def update_flashcard(
    flashcard_id: str,
    payload: UpdateFlashcardRequest,
    use_case: Annotated[UpdateFlashcardUseCase, Depends(get_update_flashcard_use_case)],
) -> FlashcardResponse:
    """Edit a flashcard's text content while preserving its SM-2 schedule."""
    card = use_case.execute(
        flashcard_id=flashcard_id,
        front=payload.front,
        back=payload.back,
        section_title=payload.section_title,
        source_excerpt=payload.source_excerpt,
    )
    return FlashcardResponse.from_domain(card)


@router.delete("/flashcards/{flashcard_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_flashcard(
    flashcard_id: str,
    use_case: Annotated[DeleteFlashcardUseCase, Depends(get_delete_flashcard_use_case)],
) -> Response:
    """Delete a single flashcard by identifier."""
    use_case.execute(flashcard_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/decks/{deck_id}/due", response_model=list[FlashcardResponse])
def get_due_flashcards(
    deck_id: str,
    use_case: Annotated[GetDueFlashcardsUseCase, Depends(get_get_due_flashcards_use_case)],
    limit: Annotated[int | None, Query(ge=1, le=200)] = None,
) -> list[FlashcardResponse]:
    """Return due flashcards ordered to prioritize errors and difficult cards first."""
    cards = use_case.execute(deck_id, limit=limit)
    return [FlashcardResponse.from_domain(card) for card in cards]


@router.post("/flashcards/{flashcard_id}/review", response_model=ReviewFlashcardResponse)
def review_flashcard(
    flashcard_id: str,
    payload: ReviewFlashcardRequest,
    use_case: Annotated[ReviewFlashcardUseCase, Depends(get_review_flashcard_use_case)],
) -> ReviewFlashcardResponse:
    """Apply an Anki-style SM-2 rating (again/hard/good/easy) and log the review."""
    outcome = use_case.execute(flashcard_id=flashcard_id, rating=payload.rating)
    return ReviewFlashcardResponse.from_outcome(outcome)
