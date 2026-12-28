import { useFocusMode } from "../shared/components/AppShell";
import { Banner } from "../shared/components/Banner";
import { AnkiReviewSession } from "./components/AnkiReviewSession";
import { DeckDetailPanel } from "./components/DeckDetailPanel";
import { DeckListPanel } from "./components/DeckListPanel";
import { FlashcardDraftReviewer } from "./components/FlashcardDraftReviewer";
import { QuizPracticeView } from "./components/QuizPracticeView";
import { ReviewHero } from "./components/ReviewHero";
import { StudyScopeSelector } from "./components/StudyScopeSelector";
import { useLearning, type LearningViewMode } from "./hooks/useLearning";

const FOCUS_VIEWS: ReadonlySet<LearningViewMode> = new Set(["quiz", "drafts", "review"]);

interface LearningWorkspaceProps {
  onOpenDocument: (documentId: string) => void;
  preselectedDocumentIds?: ReadonlyArray<string>;
  preselectionNonce?: number;
  onPreselectionConsumed?: () => void;
}

export function LearningWorkspace({
  onOpenDocument,
  preselectedDocumentIds,
  preselectionNonce,
  onPreselectionConsumed,
}: LearningWorkspaceProps) {
  const state = useLearning({
    preselectedDocumentIds,
    preselectionNonce,
    onPreselectionConsumed,
  });

  const isFocusView = FOCUS_VIEWS.has(state.viewMode);
  useFocusMode(isFocusView);

  const defaultDeckTitle =
    state.scopeMode === "group" && state.selectedGroup
      ? `${state.selectedGroup} Deck`
      : state.scopeMode === "documents" && state.selectedDocumentIds.length === 1
        ? (state.availableNotes.find((n) => n.id === state.selectedDocumentIds[0])?.title ??
          "Study Deck")
        : "Study Deck";

  return (
    <div className={`learning-workspace ${isFocusView ? "" : "page"}`}>
      <Banner kind="error" message={state.error} onDismiss={state.dismissError} />
      <Banner kind="success" message={state.notice} onDismiss={state.dismissNotice} />

      {state.viewMode === "quiz" && state.activeQuiz && (
        <QuizPracticeView
          key={state.activeQuiz.id}
          quiz={state.activeQuiz}
          attempts={state.quizAttempts}
          savedQuestionIds={state.savedQuizQuestionIds}
          decks={state.decks}
          isSubmitting={state.isSubmittingAnswer}
          onSubmitAnswer={state.submitQuizAnswer}
          onSaveAsFlashcard={state.saveQuizQuestionAsFlashcard}
          onOpenDocument={onOpenDocument}
          onExit={state.returnToHub}
        />
      )}

      {state.viewMode === "drafts" && (
        <FlashcardDraftReviewer
          drafts={state.drafts}
          existingDecks={state.decks}
          defaultDeckTitle={defaultDeckTitle}
          isSaving={state.isSavingDeck}
          onUpdateDraft={state.updateDraft}
          onRemoveDraft={state.removeDraft}
          onAddBlankDraft={state.addBlankDraft}
          onSaveApproved={state.saveApprovedDrafts}
          onCancel={state.returnToHub}
        />
      )}

      {state.viewMode === "review" && state.reviewDeck && (
        <AnkiReviewSession
          deck={state.reviewDeck}
          queue={state.dueQueue}
          reviewedCount={state.reviewedCount}
          againCount={state.againCount}
          lastReviewFeedback={state.lastReviewFeedback}
          isSubmitting={state.isSubmittingReview}
          onRate={state.rateFlashcard}
          onOpenDocument={onOpenDocument}
          onExit={state.returnToHub}
        />
      )}

      {state.viewMode === "deck-detail" && state.activeDeckDetail && (
        <DeckDetailPanel
          key={state.activeDeckDetail.id}
          deck={state.activeDeckDetail}
          onStudyDue={(deck) => void state.startAnkiReview(deck)}
          onAddManualCard={state.addManualFlashcard}
          onUpdateCard={state.updateFlashcard}
          onDeleteCard={state.deleteFlashcard}
          onOpenDocument={onOpenDocument}
          onBackToDecks={state.returnToHub}
        />
      )}

      {state.viewMode === "hub" && (
        <>
          <ReviewHero
            decks={state.decks}
            isLoading={state.isLoadingData}
            onStudyDue={(deck) => void state.startAnkiReview(deck)}
          />

          <DeckListPanel
            decks={state.decks}
            onStudyDue={(deck) => void state.startAnkiReview(deck)}
            onOpenDeckDetail={(id) => void state.openDeckDetail(id)}
            onDeleteDeck={(id) => void state.deleteDeck(id)}
          />

          <StudyScopeSelector
            scopeMode={state.scopeMode}
            selectedGroup={state.selectedGroup}
            selectedDocumentIds={state.selectedDocumentIds}
            availableGroups={state.availableGroups}
            availableNotes={state.availableNotes}
            questionCount={state.questionCount}
            selectedQuestionTypes={state.selectedQuestionTypes}
            cardCount={state.cardCount}
            recentQuizzes={state.quizzes}
            isGeneratingQuiz={state.isGeneratingQuiz}
            isGeneratingDrafts={state.isGeneratingDrafts}
            onChangeScopeMode={state.setScopeMode}
            onChangeGroup={state.setSelectedGroup}
            onToggleDocument={state.toggleDocumentId}
            onChangeQuestionCount={state.setQuestionCount}
            onToggleQuestionType={state.toggleQuestionType}
            onChangeCardCount={state.setCardCount}
            onGenerateQuiz={() => void state.generateQuiz()}
            onGenerateDrafts={() => void state.generateFlashcardDrafts()}
            onOpenQuiz={(id) => void state.openQuiz(id)}
          />
        </>
      )}
    </div>
  );
}
