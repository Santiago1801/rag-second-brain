export type ReviewRating = "again" | "hard" | "good" | "easy";

export type QuestionType = "multiple_choice" | "true_false" | "short_answer";

export interface QuizQuestion {
  id: string;
  question_type: QuestionType;
  prompt: string;
  options: string[];
  correct_answer: string;
  explanation: string;
  document_id: string | null;
  document_title: string | null;
  source_excerpt: string | null;
}

export interface QuizSession {
  id: string;
  title: string;
  document_ids: string[];
  questions: QuizQuestion[];
  created_at: string;
}

export interface QuizAttemptResult {
  id: string;
  quiz_session_id: string;
  question_id: string;
  document_id: string | null;
  user_answer: string;
  is_correct: boolean;
  correct_answer: string;
  explanation: string;
  document_title: string | null;
  source_excerpt: string | null;
  answered_at: string;
}

export interface QuizSessionDetail extends QuizSession {
  attempts: QuizAttemptResult[];
}

export interface GenerateQuizInput {
  document_ids?: string[];
  group_name?: string | null;
  question_count: number;
  question_types: QuestionType[];
  title?: string | null;
}

export interface SubmitQuizAnswerInput {
  question_id: string;
  user_answer: string;
}

export interface FlashcardDraft {
  document_id: string | null;
  section_title: string | null;
  front: string;
  back: string;
  source_excerpt: string | null;
}

export interface GenerateFlashcardDraftsInput {
  document_ids?: string[];
  group_name?: string | null;
  card_count: number;
}

export interface GenerateFlashcardDraftsResponse {
  drafts: FlashcardDraft[];
}

export interface DeckStats {
  total_cards: number;
  due_cards: number;
  mastered_cards: number;
  struggling_cards: number;
  mastery_percent: number;
}

export interface Flashcard {
  id: string;
  deck_id: string;
  document_id: string | null;
  section_title: string | null;
  front: string;
  back: string;
  source_excerpt: string | null;
  repetitions: number;
  interval_days: number;
  ease_factor: number;
  lapses: number;
  next_review_at: string;
  last_reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface StudyDeckSummary {
  id: string;
  title: string;
  description: string;
  document_ids: string[];
  group_name: string | null;
  created_at: string;
  updated_at: string;
  stats: DeckStats;
}

export interface DeckDetail extends StudyDeckSummary {
  flashcards: Flashcard[];
}

export interface CreateDeckInput {
  title: string;
  description?: string;
  document_ids?: string[];
  group_name?: string | null;
  initial_cards?: FlashcardDraft[];
}

export interface UpdateFlashcardInput {
  front: string;
  back: string;
  section_title?: string | null;
  source_excerpt?: string | null;
}

export interface ReviewLog {
  id: string;
  flashcard_id: string;
  rating: ReviewRating;
  previous_interval_days: number;
  new_interval_days: number;
  previous_ease_factor: number;
  new_ease_factor: number;
  reviewed_at: string;
}

export interface ReviewFlashcardResponse {
  flashcard: Flashcard;
  review_log: ReviewLog;
}

export interface EditableFlashcardDraft extends FlashcardDraft {
  clientId: string;
  approved: boolean;
}
