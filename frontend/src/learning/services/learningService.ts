import {
  deleteRequest,
  getJson,
  postJson,
  putJson,
} from "../../shared/api/client";
import type {
  CreateDeckInput,
  DeckDetail,
  Flashcard,
  FlashcardDraft,
  GenerateFlashcardDraftsInput,
  GenerateFlashcardDraftsResponse,
  GenerateQuizInput,
  QuizAttemptResult,
  QuizSession,
  QuizSessionDetail,
  ReviewFlashcardResponse,
  ReviewRating,
  StudyDeckSummary,
  SubmitQuizAnswerInput,
  UpdateFlashcardInput,
} from "../../shared/types/learning";

const LEARNING_BASE = "/api/v1/learning";

export function generateQuiz(payload: GenerateQuizInput): Promise<QuizSession> {
  return postJson<QuizSession, GenerateQuizInput>(`${LEARNING_BASE}/quizzes/generate`, payload);
}

export function listQuizzes(signal?: AbortSignal): Promise<QuizSession[]> {
  return getJson<QuizSession[]>(`${LEARNING_BASE}/quizzes`, signal);
}

export function getQuizDetail(quizId: string, signal?: AbortSignal): Promise<QuizSessionDetail> {
  return getJson<QuizSessionDetail>(
    `${LEARNING_BASE}/quizzes/${encodeURIComponent(quizId)}`,
    signal,
  );
}

export function submitQuizAnswer(
  quizId: string,
  payload: SubmitQuizAnswerInput,
): Promise<QuizAttemptResult> {
  return postJson<QuizAttemptResult, SubmitQuizAnswerInput>(
    `${LEARNING_BASE}/quizzes/${encodeURIComponent(quizId)}/answer`,
    payload,
  );
}

export function generateFlashcardDrafts(
  payload: GenerateFlashcardDraftsInput,
): Promise<GenerateFlashcardDraftsResponse> {
  return postJson<GenerateFlashcardDraftsResponse, GenerateFlashcardDraftsInput>(
    `${LEARNING_BASE}/flashcards/generate-drafts`,
    payload,
  );
}

export function createDeck(payload: CreateDeckInput): Promise<DeckDetail> {
  return postJson<DeckDetail, CreateDeckInput>(`${LEARNING_BASE}/decks`, payload);
}

export function listDecks(signal?: AbortSignal): Promise<StudyDeckSummary[]> {
  return getJson<StudyDeckSummary[]>(`${LEARNING_BASE}/decks`, signal);
}

export function getDeckDetail(deckId: string, signal?: AbortSignal): Promise<DeckDetail> {
  return getJson<DeckDetail>(`${LEARNING_BASE}/decks/${encodeURIComponent(deckId)}`, signal);
}

export function deleteDeck(deckId: string): Promise<void> {
  return deleteRequest(`${LEARNING_BASE}/decks/${encodeURIComponent(deckId)}`);
}

export function addFlashcardsToDeck(
  deckId: string,
  cards: FlashcardDraft[],
): Promise<Flashcard[]> {
  return postJson<Flashcard[], { cards: FlashcardDraft[] }>(
    `${LEARNING_BASE}/decks/${encodeURIComponent(deckId)}/flashcards`,
    { cards },
  );
}

export function updateFlashcard(
  flashcardId: string,
  payload: UpdateFlashcardInput,
): Promise<Flashcard> {
  return putJson<Flashcard, UpdateFlashcardInput>(
    `${LEARNING_BASE}/flashcards/${encodeURIComponent(flashcardId)}`,
    payload,
  );
}

export function deleteFlashcard(flashcardId: string): Promise<void> {
  return deleteRequest(`${LEARNING_BASE}/flashcards/${encodeURIComponent(flashcardId)}`);
}

export function getDueFlashcards(
  deckId: string,
  limit?: number,
  signal?: AbortSignal,
): Promise<Flashcard[]> {
  const query = limit !== undefined ? `?limit=${encodeURIComponent(String(limit))}` : "";
  return getJson<Flashcard[]>(
    `${LEARNING_BASE}/decks/${encodeURIComponent(deckId)}/due${query}`,
    signal,
  );
}

export function reviewFlashcard(
  flashcardId: string,
  rating: ReviewRating,
): Promise<ReviewFlashcardResponse> {
  return postJson<ReviewFlashcardResponse, { rating: ReviewRating }>(
    `${LEARNING_BASE}/flashcards/${encodeURIComponent(flashcardId)}/review`,
    { rating },
  );
}
