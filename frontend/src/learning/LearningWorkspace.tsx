import { AnkiReviewSession } from "./components/AnkiReviewSession";
import { DeckListPanel } from "./components/DeckListPanel";
import { FlashcardDraftReviewer } from "./components/FlashcardDraftReviewer";
import { QuizPracticeView } from "./components/QuizPracticeView";
import { StudyScopeSelector } from "./components/StudyScopeSelector";
import { useLearning } from "./hooks/useLearning";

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

  const defaultDeckTitle =
    state.scopeMode === "group" && state.selectedGroup
      ? `${state.selectedGroup} Deck`
      : state.scopeMode === "documents" && state.selectedDocumentIds.length === 1
        ? (state.availableNotes.find((n) => n.id === state.selectedDocumentIds[0])?.title ??
          "Study Deck")
        : "Study Deck";

  return (
    <div className="learning-workspace">
      {state.error && (
        <div className="alert alert-error alert-dismissible" role="alert">
          <span>{state.error}</span>
          <button
            type="button"
            className="alert-close"
            onClick={state.dismissError}
            aria-label="Dismiss error"
          >
            x
          </button>
        </div>
      )}

      {state.notice && (
        <div className="alert alert-success alert-dismissible" role="status">
          <span>{state.notice}</span>
          <button
            type="button"
            className="alert-close"
            onClick={state.dismissNotice}
            aria-label="Dismiss notice"
          >
            x
          </button>
        </div>
      )}

      {state.viewMode === "quiz" && state.activeQuiz && (
        <QuizPracticeView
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
        <DeckListPanel
          decks={state.decks}
          isLoading={state.isLoadingDeckDetail}
          activeDeckDetail={state.activeDeckDetail}
          isDeckDetailView={true}
          onStudyDue={(deck) => void state.startAnkiReview(deck)}
          onOpenDeckDetail={(id) => void state.openDeckDetail(id)}
          onDeleteDeck={(id) => void state.deleteDeck(id)}
          onAddManualCard={state.addManualFlashcard}
          onUpdateCard={state.updateFlashcard}
          onDeleteCard={state.deleteFlashcard}
          onOpenDocument={onOpenDocument}
          onBackToDecks={state.returnToHub}
        />
      )}

      {state.viewMode === "hub" && (
        <>
          <header className="panel-header learning-header">
            <div>
              <h1>Active Learning Mode</h1>
              <p className="muted">
                Practice distraction-free quizzes grounded in your notes and build durable memory
                with Anki-style SM-2 spaced repetition.
              </p>
            </div>
          </header>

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

          <DeckListPanel
            decks={state.decks}
            isLoading={state.isLoadingData}
            activeDeckDetail={null}
            isDeckDetailView={false}
            onStudyDue={(deck) => void state.startAnkiReview(deck)}
            onOpenDeckDetail={(id) => void state.openDeckDetail(id)}
            onDeleteDeck={(id) => void state.deleteDeck(id)}
            onAddManualCard={state.addManualFlashcard}
            onUpdateCard={state.updateFlashcard}
            onDeleteCard={state.deleteFlashcard}
            onOpenDocument={onOpenDocument}
            onBackToDecks={state.returnToHub}
          />
        </>
      )}
    </div>
  );
}
