import { useCallback, useEffect, useState } from "react";

import { listNotes } from "../../notes/services/notesService";
import type {
  DeckDetail,
  EditableFlashcardDraft,
  Flashcard,
  FlashcardDraft,
  QuestionType,
  QuizAttemptResult,
  QuizQuestion,
  QuizSession,
  ReviewFlashcardResponse,
  ReviewRating,
  StudyDeckSummary,
  UpdateFlashcardInput,
} from "../../shared/types/learning";
import type { Note } from "../../shared/types/note";
import {
  addFlashcardsToDeck,
  createDeck,
  deleteDeck,
  deleteFlashcard,
  generateFlashcardDrafts,
  generateQuiz,
  getDeckDetail,
  getDueFlashcards,
  getQuizDetail,
  listDecks,
  listQuizzes,
  reviewFlashcard,
  submitQuizAnswer,
  updateFlashcard,
} from "../services/learningService";

export type StudyScopeMode = "all" | "group" | "documents";
export type LearningViewMode = "hub" | "quiz" | "drafts" | "review" | "deck-detail";

const ALL_QUESTION_TYPES: QuestionType[] = ["multiple_choice", "true_false", "short_answer"];

function buildClientId(): string {
  return `draft-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
}

function getErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message.trim().length > 0) {
    return error.message;
  }
  return fallback;
}

export interface UseLearningOptions {
  preselectedDocumentIds?: ReadonlyArray<string>;
  preselectionNonce?: number;
  onPreselectionConsumed?: () => void;
}

export function useLearning(options?: UseLearningOptions) {
  const preselectedDocumentIds = options?.preselectedDocumentIds;
  const preselectionNonce = options?.preselectionNonce ?? 0;
  const onPreselectionConsumed = options?.onPreselectionConsumed;

  const [viewMode, setViewMode] = useState<LearningViewMode>("hub");

  // Knowledge base scope sources
  const [availableNotes, setAvailableNotes] = useState<Note[]>([]);
  const [availableGroups, setAvailableGroups] = useState<string[]>([]);
  const [scopeMode, setScopeMode] = useState<StudyScopeMode>("all");
  const [selectedGroup, setSelectedGroup] = useState<string>("");
  const [selectedDocumentIds, setSelectedDocumentIds] = useState<string[]>([]);

  // Generator controls
  const [questionCount, setQuestionCount] = useState<number>(5);
  const [selectedQuestionTypes, setSelectedQuestionTypes] =
    useState<QuestionType[]>(ALL_QUESTION_TYPES);
  const [cardCount, setCardCount] = useState<number>(6);

  // Persisted lists
  const [decks, setDecks] = useState<StudyDeckSummary[]>([]);
  const [quizzes, setQuizzes] = useState<QuizSession[]>([]);
  const [isLoadingData, setIsLoadingData] = useState<boolean>(true);

  // Active Quiz state
  const [activeQuiz, setActiveQuiz] = useState<QuizSession | null>(null);
  const [quizAttempts, setQuizAttempts] = useState<Record<string, QuizAttemptResult>>({});
  const [savedQuizQuestionIds, setSavedQuizQuestionIds] = useState<Record<string, boolean>>({});
  const [isGeneratingQuiz, setIsGeneratingQuiz] = useState<boolean>(false);
  const [isSubmittingAnswer, setIsSubmittingAnswer] = useState<boolean>(false);

  // Flashcard draft review state
  const [drafts, setDrafts] = useState<EditableFlashcardDraft[]>([]);
  const [isGeneratingDrafts, setIsGeneratingDrafts] = useState<boolean>(false);
  const [isSavingDeck, setIsSavingDeck] = useState<boolean>(false);

  // Active Deck browse/edit state
  const [activeDeckDetail, setActiveDeckDetail] = useState<DeckDetail | null>(null);
  const [isLoadingDeckDetail, setIsLoadingDeckDetail] = useState<boolean>(false);

  // Anki SM-2 Review Session state
  const [reviewDeck, setReviewDeck] = useState<StudyDeckSummary | null>(null);
  const [dueQueue, setDueQueue] = useState<Flashcard[]>([]);
  const [reviewedCount, setReviewedCount] = useState<number>(0);
  const [againCount, setAgainCount] = useState<number>(0);
  const [lastReviewFeedback, setLastReviewFeedback] = useState<ReviewFlashcardResponse | null>(
    null,
  );
  const [isSubmittingReview, setIsSubmittingReview] = useState<boolean>(false);

  // Global banners
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadWorkspaceData = useCallback(async (signal?: AbortSignal) => {
    setIsLoadingData(true);
    try {
      const [notesResp, decksResp, quizzesResp] = await Promise.all([
        listNotes(undefined, signal),
        listDecks(signal),
        listQuizzes(signal),
      ]);
      setAvailableNotes(notesResp.items);
      setAvailableGroups(notesResp.groups);
      setSelectedGroup((prev) =>
        prev && notesResp.groups.includes(prev) ? prev : (notesResp.groups[0] ?? ""),
      );
      setDecks(decksResp);
      setQuizzes(quizzesResp);
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      setError(getErrorMessage(err, "Failed to load learning workspace data."));
    } finally {
      setIsLoadingData(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadWorkspaceData(controller.signal);
    return () => controller.abort();
  }, [loadWorkspaceData]);

  useEffect(() => {
    if (!preselectedDocumentIds || preselectedDocumentIds.length === 0) {
      return;
    }
    const uniqueIds = Array.from(new Set(preselectedDocumentIds));
    setScopeMode("documents");
    setSelectedDocumentIds(uniqueIds);
    setViewMode("hub");
    setError(null);
    setNotice(
      `Selected ${uniqueIds.length} document${uniqueIds.length === 1 ? "" : "s"} from the Knowledge Graph. Ready to generate a quiz or flashcard deck.`,
    );
    onPreselectionConsumed?.();
  }, [preselectedDocumentIds, preselectionNonce, onPreselectionConsumed]);

  const refreshDecks = useCallback(async () => {
    try {
      const updated = await listDecks();
      setDecks(updated);
    } catch (err) {
      setError(getErrorMessage(err, "Failed to refresh study decks."));
    }
  }, []);

  const toggleDocumentId = useCallback((docId: string) => {
    setSelectedDocumentIds((prev) =>
      prev.includes(docId) ? prev.filter((id) => id !== docId) : [...prev, docId],
    );
  }, []);

  const toggleQuestionType = useCallback((qtype: QuestionType) => {
    setSelectedQuestionTypes((prev) => {
      if (prev.includes(qtype)) {
        if (prev.length === 1) {
          return prev;
        }
        return prev.filter((item) => item !== qtype);
      }
      return [...prev, qtype];
    });
  }, []);

  const resolveScopePayload = useCallback((): {
    document_ids: string[];
    group_name: string | null;
  } => {
    if (scopeMode === "documents") {
      return { document_ids: selectedDocumentIds, group_name: null };
    }
    if (scopeMode === "group") {
      return { document_ids: [], group_name: selectedGroup || null };
    }
    return { document_ids: [], group_name: null };
  }, [scopeMode, selectedDocumentIds, selectedGroup]);

  const handleGenerateQuiz = useCallback(async () => {
    setError(null);
    setNotice(null);
    const scope = resolveScopePayload();
    if (scopeMode === "documents" && scope.document_ids.length === 0) {
      setError("Select at least one document before generating a quiz.");
      return;
    }
    if (scopeMode === "group" && !scope.group_name) {
      setError("Select a group before generating a quiz.");
      return;
    }

    setIsGeneratingQuiz(true);
    try {
      const session = await generateQuiz({
        document_ids: scope.document_ids,
        group_name: scope.group_name,
        question_count: questionCount,
        question_types: selectedQuestionTypes,
      });
      setActiveQuiz(session);
      setQuizAttempts({});
      setSavedQuizQuestionIds({});
      setQuizzes((prev) => [session, ...prev]);
      setViewMode("quiz");
    } catch (err) {
      setError(getErrorMessage(err, "Failed to generate quiz. Check your AI provider status."));
    } finally {
      setIsGeneratingQuiz(false);
    }
  }, [resolveScopePayload, scopeMode, questionCount, selectedQuestionTypes]);

  const handleOpenQuiz = useCallback(async (quizId: string) => {
    setError(null);
    setNotice(null);
    try {
      const detail = await getQuizDetail(quizId);
      setActiveQuiz(detail);
      const attemptMap: Record<string, QuizAttemptResult> = {};
      for (const attempt of detail.attempts) {
        attemptMap[attempt.question_id] = attempt;
      }
      setQuizAttempts(attemptMap);
      setSavedQuizQuestionIds({});
      setViewMode("quiz");
    } catch (err) {
      setError(getErrorMessage(err, "Failed to open quiz session."));
    }
  }, []);

  const handleSubmitQuizAnswer = useCallback(
    async (questionId: string, userAnswer: string): Promise<QuizAttemptResult | null> => {
      if (!activeQuiz) {
        return null;
      }
      setError(null);
      setIsSubmittingAnswer(true);
      try {
        const result = await submitQuizAnswer(activeQuiz.id, {
          question_id: questionId,
          user_answer: userAnswer,
        });
        setQuizAttempts((prev) => ({ ...prev, [questionId]: result }));
        return result;
      } catch (err) {
        setError(getErrorMessage(err, "Failed to submit answer."));
        return null;
      } finally {
        setIsSubmittingAnswer(false);
      }
    },
    [activeQuiz],
  );

  const handleSaveQuizQuestionAsFlashcard = useCallback(
    async (question: QuizQuestion, targetDeckId: string | null) => {
      setError(null);
      setNotice(null);
      const draft: FlashcardDraft = {
        document_id: question.document_id,
        section_title: question.document_title,
        front: question.prompt,
        back: `${question.correct_answer}\n\n${question.explanation}`.trim(),
        source_excerpt: question.source_excerpt,
      };
      try {
        if (targetDeckId) {
          await addFlashcardsToDeck(targetDeckId, [draft]);
        } else {
          const existingMistakes = decks.find((d) => d.title === "Quiz Mistakes");
          if (existingMistakes) {
            await addFlashcardsToDeck(existingMistakes.id, [draft]);
          } else {
            await createDeck({
              title: "Quiz Mistakes",
              description: "Flashcards captured from missed quiz questions for SM-2 reinforcement.",
              document_ids: question.document_id ? [question.document_id] : [],
              initial_cards: [draft],
            });
          }
        }
        setSavedQuizQuestionIds((prev) => ({ ...prev, [question.id]: true }));
        setNotice("Saved question as flashcard for spaced-repetition reinforcement.");
        await refreshDecks();
      } catch (err) {
        setError(getErrorMessage(err, "Failed to save flashcard from quiz question."));
      }
    },
    [decks, refreshDecks],
  );

  const handleGenerateFlashcardDrafts = useCallback(async () => {
    setError(null);
    setNotice(null);
    const scope = resolveScopePayload();
    if (scopeMode === "documents" && scope.document_ids.length === 0) {
      setError("Select at least one document before generating flashcards.");
      return;
    }
    if (scopeMode === "group" && !scope.group_name) {
      setError("Select a group before generating flashcards.");
      return;
    }

    setIsGeneratingDrafts(true);
    try {
      const response = await generateFlashcardDrafts({
        document_ids: scope.document_ids,
        group_name: scope.group_name,
        card_count: cardCount,
      });
      setDrafts(
        response.drafts.map((item) => ({
          ...item,
          clientId: buildClientId(),
          approved: true,
        })),
      );
      setViewMode("drafts");
    } catch (err) {
      setError(
        getErrorMessage(err, "Failed to generate flashcard drafts. Check your AI provider status."),
      );
    } finally {
      setIsGeneratingDrafts(false);
    }
  }, [resolveScopePayload, scopeMode, cardCount]);

  const updateDraft = useCallback(
    (clientId: string, patch: Partial<Omit<EditableFlashcardDraft, "clientId">>) => {
      setDrafts((prev) =>
        prev.map((item) => (item.clientId === clientId ? { ...item, ...patch } : item)),
      );
    },
    [],
  );

  const removeDraft = useCallback((clientId: string) => {
    setDrafts((prev) => prev.filter((item) => item.clientId !== clientId));
  }, []);

  const addBlankDraft = useCallback(() => {
    setDrafts((prev) => [
      ...prev,
      {
        clientId: buildClientId(),
        approved: true,
        document_id: selectedDocumentIds[0] ?? null,
        section_title: null,
        front: "",
        back: "",
        source_excerpt: null,
      },
    ]);
  }, [selectedDocumentIds]);

  const handleSaveApprovedDrafts = useCallback(
    async (options: {
      mode: "new" | "existing";
      deckTitle: string;
      deckDescription: string;
      existingDeckId: string;
    }) => {
      setError(null);
      setNotice(null);
      const approved = drafts
        .filter((item) => item.approved && item.front.trim().length > 0 && item.back.trim().length > 0)
        .map<FlashcardDraft>((item) => ({
          document_id: item.document_id,
          section_title: item.section_title,
          front: item.front.trim(),
          back: item.back.trim(),
          source_excerpt: item.source_excerpt,
        }));

      if (approved.length === 0) {
        setError("Approve at least one flashcard with non-empty front and back.");
        return;
      }

      setIsSavingDeck(true);
      try {
        const scope = resolveScopePayload();
        if (options.mode === "new") {
          const title = options.deckTitle.trim();
          if (!title) {
            setError("Provide a title for the new study deck.");
            return;
          }
          await createDeck({
            title,
            description: options.deckDescription.trim(),
            document_ids: scope.document_ids,
            group_name: scope.group_name,
            initial_cards: approved,
          });
          setNotice(`Created deck "${title}" with ${approved.length} flashcard(s).`);
        } else {
          if (!options.existingDeckId) {
            setError("Select an existing deck to append cards to.");
            return;
          }
          await addFlashcardsToDeck(options.existingDeckId, approved);
          setNotice(`Added ${approved.length} flashcard(s) to the selected deck.`);
        }
        setDrafts([]);
        await refreshDecks();
        setViewMode("hub");
      } catch (err) {
        setError(getErrorMessage(err, "Failed to save flashcards to deck."));
      } finally {
        setIsSavingDeck(false);
      }
    },
    [drafts, resolveScopePayload, refreshDecks],
  );

  const handleOpenDeckDetail = useCallback(async (deckId: string) => {
    setError(null);
    setNotice(null);
    setIsLoadingDeckDetail(true);
    try {
      const detail = await getDeckDetail(deckId);
      setActiveDeckDetail(detail);
      setViewMode("deck-detail");
    } catch (err) {
      setError(getErrorMessage(err, "Failed to load deck details."));
    } finally {
      setIsLoadingDeckDetail(false);
    }
  }, []);

  const handleDeleteDeck = useCallback(
    async (deckId: string) => {
      setError(null);
      setNotice(null);
      try {
        await deleteDeck(deckId);
        setDecks((prev) => prev.filter((item) => item.id !== deckId));
        if (activeDeckDetail?.id === deckId) {
          setActiveDeckDetail(null);
          setViewMode("hub");
        }
        setNotice("Study deck deleted.");
      } catch (err) {
        setError(getErrorMessage(err, "Failed to delete deck."));
      }
    },
    [activeDeckDetail],
  );

  const handleAddManualFlashcard = useCallback(
    async (deckId: string, card: FlashcardDraft) => {
      setError(null);
      try {
        await addFlashcardsToDeck(deckId, [card]);
        const updatedDetail = await getDeckDetail(deckId);
        setActiveDeckDetail(updatedDetail);
        await refreshDecks();
        setNotice("Flashcard added to deck.");
      } catch (err) {
        setError(getErrorMessage(err, "Failed to add flashcard."));
      }
    },
    [refreshDecks],
  );

  const handleUpdateFlashcard = useCallback(
    async (flashcardId: string, payload: UpdateFlashcardInput) => {
      setError(null);
      try {
        await updateFlashcard(flashcardId, payload);
        if (activeDeckDetail) {
          const updatedDetail = await getDeckDetail(activeDeckDetail.id);
          setActiveDeckDetail(updatedDetail);
        }
        await refreshDecks();
        setNotice("Flashcard updated.");
      } catch (err) {
        setError(getErrorMessage(err, "Failed to update flashcard."));
      }
    },
    [activeDeckDetail, refreshDecks],
  );

  const handleDeleteFlashcard = useCallback(
    async (flashcardId: string) => {
      setError(null);
      try {
        await deleteFlashcard(flashcardId);
        if (activeDeckDetail) {
          const updatedDetail = await getDeckDetail(activeDeckDetail.id);
          setActiveDeckDetail(updatedDetail);
        }
        await refreshDecks();
        setNotice("Flashcard removed.");
      } catch (err) {
        setError(getErrorMessage(err, "Failed to delete flashcard."));
      }
    },
    [activeDeckDetail, refreshDecks],
  );

  const handleStartAnkiReview = useCallback(async (deck: StudyDeckSummary) => {
    setError(null);
    setNotice(null);
    try {
      const due = await getDueFlashcards(deck.id);
      setReviewDeck(deck);
      setDueQueue(due);
      setReviewedCount(0);
      setAgainCount(0);
      setLastReviewFeedback(null);
      setViewMode("review");
    } catch (err) {
      setError(getErrorMessage(err, "Failed to load due flashcards for review."));
    }
  }, []);

  const handleRateFlashcard = useCallback(
    async (rating: ReviewRating) => {
      const currentCard = dueQueue[0];
      if (!currentCard) {
        return;
      }
      setError(null);
      setIsSubmittingReview(true);
      try {
        const response = await reviewFlashcard(currentCard.id, rating);
        setLastReviewFeedback(response);
        setReviewedCount((prev) => prev + 1);
        if (rating === "again") {
          setAgainCount((prev) => prev + 1);
          // Reinforce mistakes immediately within the active session queue
          setDueQueue((prev) => [...prev.slice(1), response.flashcard]);
        } else {
          setDueQueue((prev) => prev.slice(1));
        }
        await refreshDecks();
      } catch (err) {
        setError(getErrorMessage(err, "Failed to record SM-2 review."));
      } finally {
        setIsSubmittingReview(false);
      }
    },
    [dueQueue, refreshDecks],
  );

  const returnToHub = useCallback(() => {
    setViewMode("hub");
    setLastReviewFeedback(null);
    void refreshDecks();
  }, [refreshDecks]);

  return {
    viewMode,
    availableNotes,
    availableGroups,
    scopeMode,
    setScopeMode,
    selectedGroup,
    setSelectedGroup,
    selectedDocumentIds,
    toggleDocumentId,
    questionCount,
    setQuestionCount,
    selectedQuestionTypes,
    toggleQuestionType,
    cardCount,
    setCardCount,
    decks,
    quizzes,
    isLoadingData,
    activeQuiz,
    quizAttempts,
    savedQuizQuestionIds,
    isGeneratingQuiz,
    isSubmittingAnswer,
    drafts,
    isGeneratingDrafts,
    isSavingDeck,
    activeDeckDetail,
    isLoadingDeckDetail,
    reviewDeck,
    dueQueue,
    reviewedCount,
    againCount,
    lastReviewFeedback,
    isSubmittingReview,
    error,
    notice,
    dismissError: () => setError(null),
    dismissNotice: () => setNotice(null),
    generateQuiz: handleGenerateQuiz,
    openQuiz: handleOpenQuiz,
    submitQuizAnswer: handleSubmitQuizAnswer,
    saveQuizQuestionAsFlashcard: handleSaveQuizQuestionAsFlashcard,
    generateFlashcardDrafts: handleGenerateFlashcardDrafts,
    updateDraft,
    removeDraft,
    addBlankDraft,
    saveApprovedDrafts: handleSaveApprovedDrafts,
    openDeckDetail: handleOpenDeckDetail,
    deleteDeck: handleDeleteDeck,
    addManualFlashcard: handleAddManualFlashcard,
    updateFlashcard: handleUpdateFlashcard,
    deleteFlashcard: handleDeleteFlashcard,
    startAnkiReview: handleStartAnkiReview,
    rateFlashcard: handleRateFlashcard,
    returnToHub,
  };
}
