import type { QuestionType, QuizSession } from "../../shared/types/learning";
import type { Note } from "../../shared/types/note";
import type { StudyScopeMode } from "../hooks/useLearning";

interface StudyScopeSelectorProps {
  scopeMode: StudyScopeMode;
  selectedGroup: string;
  selectedDocumentIds: string[];
  availableGroups: string[];
  availableNotes: Note[];
  questionCount: number;
  selectedQuestionTypes: QuestionType[];
  cardCount: number;
  recentQuizzes: QuizSession[];
  isGeneratingQuiz: boolean;
  isGeneratingDrafts: boolean;
  onChangeScopeMode: (mode: StudyScopeMode) => void;
  onChangeGroup: (group: string) => void;
  onToggleDocument: (docId: string) => void;
  onChangeQuestionCount: (count: number) => void;
  onToggleQuestionType: (qtype: QuestionType) => void;
  onChangeCardCount: (count: number) => void;
  onGenerateQuiz: () => void;
  onGenerateDrafts: () => void;
  onOpenQuiz: (quizId: string) => void;
}

const QUESTION_TYPE_LABELS: ReadonlyArray<{ value: QuestionType; label: string }> = [
  { value: "multiple_choice", label: "Multiple Choice" },
  { value: "true_false", label: "True / False" },
  { value: "short_answer", label: "Short Answer" },
];

export function StudyScopeSelector({
  scopeMode,
  selectedGroup,
  selectedDocumentIds,
  availableGroups,
  availableNotes,
  questionCount,
  selectedQuestionTypes,
  cardCount,
  recentQuizzes,
  isGeneratingQuiz,
  isGeneratingDrafts,
  onChangeScopeMode,
  onChangeGroup,
  onToggleDocument,
  onChangeQuestionCount,
  onToggleQuestionType,
  onChangeCardCount,
  onGenerateQuiz,
  onGenerateDrafts,
  onOpenQuiz,
}: StudyScopeSelectorProps) {
  const isBusy = isGeneratingQuiz || isGeneratingDrafts;
  const hasNotes = availableNotes.length > 0;

  return (
    <section className="card learning-scope-card">
      <div className="card-header">
        <div>
          <h2>Study Scope &amp; AI Generator</h2>
          <p className="muted learning-subtitle">
            Choose which notes or group to study, then generate a distraction-free quiz or editable
            flashcard drafts.
          </p>
        </div>
        <span className="badge badge-neutral">
          {availableNotes.length} {availableNotes.length === 1 ? "note" : "notes"} available
        </span>
      </div>

      <div className="learning-scope-controls">
        <div className="scope-mode-group" role="group" aria-label="Study material scope">
          <button
            type="button"
            className={`filter-pill ${scopeMode === "all" ? "filter-pill-active" : ""}`}
            onClick={() => onChangeScopeMode("all")}
            disabled={isBusy}
          >
            All Notes
          </button>
          <button
            type="button"
            className={`filter-pill ${scopeMode === "group" ? "filter-pill-active" : ""}`}
            onClick={() => onChangeScopeMode("group")}
            disabled={isBusy || availableGroups.length === 0}
          >
            By Group
          </button>
          <button
            type="button"
            className={`filter-pill ${scopeMode === "documents" ? "filter-pill-active" : ""}`}
            onClick={() => onChangeScopeMode("documents")}
            disabled={isBusy || !hasNotes}
          >
            Specific Notes ({selectedDocumentIds.length})
          </button>
        </div>

        {scopeMode === "group" && (
          <div className="scope-detail-row">
            <label className="scope-select-label">
              <span className="muted">Group:</span>
              <select
                className="text-input scope-select"
                value={selectedGroup}
                onChange={(event) => onChangeGroup(event.target.value)}
                disabled={isBusy}
              >
                {availableGroups.map((group) => (
                  <option key={group} value={group}>
                    {group}
                  </option>
                ))}
              </select>
            </label>
          </div>
        )}

        {scopeMode === "documents" && (
          <div className="scope-doc-pills learning-doc-pills">
            {availableNotes.map((note) => {
              const selected = selectedDocumentIds.includes(note.id);
              return (
                <button
                  key={note.id}
                  type="button"
                  className={`filter-pill ${selected ? "filter-pill-active" : ""}`}
                  onClick={() => onToggleDocument(note.id)}
                  disabled={isBusy}
                >
                  {selected ? "✓ " : ""}
                  {note.title}
                </button>
              );
            })}
          </div>
        )}
      </div>

      <div className="learning-generator-grid">
        <div className="learning-generator-box">
          <div className="learning-generator-header">
            <h3>Interactive Quiz</h3>
            <label className="learning-count-label">
              <span className="muted">Questions:</span>
              <input
                type="number"
                min={1}
                max={20}
                value={questionCount}
                onChange={(event) =>
                  onChangeQuestionCount(Math.max(1, Math.min(20, Number(event.target.value) || 1)))
                }
                className="text-input learning-number-input"
                disabled={isBusy}
              />
            </label>
          </div>

          <div className="learning-type-pills" role="group" aria-label="Question types">
            {QUESTION_TYPE_LABELS.map((item) => {
              const active = selectedQuestionTypes.includes(item.value);
              return (
                <button
                  key={item.value}
                  type="button"
                  className={`filter-pill ${active ? "filter-pill-active" : ""}`}
                  onClick={() => onToggleQuestionType(item.value)}
                  disabled={isBusy}
                >
                  {active ? "✓ " : ""}
                  {item.label}
                </button>
              );
            })}
          </div>

          <button
            type="button"
            className="btn-primary"
            onClick={onGenerateQuiz}
            disabled={isBusy || !hasNotes}
          >
            {isGeneratingQuiz ? "Generating Quiz..." : "Generate Quiz"}
          </button>
        </div>

        <div className="learning-generator-box">
          <div className="learning-generator-header">
            <h3>AI Flashcard Drafts</h3>
            <label className="learning-count-label">
              <span className="muted">Cards:</span>
              <input
                type="number"
                min={1}
                max={30}
                value={cardCount}
                onChange={(event) =>
                  onChangeCardCount(Math.max(1, Math.min(30, Number(event.target.value) || 1)))
                }
                className="text-input learning-number-input"
                disabled={isBusy}
              />
            </label>
          </div>

          <p className="muted learning-box-hint">
            Review, edit, approve, or discard generated cards before saving them to an SM-2 study
            deck.
          </p>

          <button
            type="button"
            className="btn-secondary"
            onClick={onGenerateDrafts}
            disabled={isBusy || !hasNotes}
          >
            {isGeneratingDrafts ? "Drafting Flashcards..." : "Generate Flashcard Drafts"}
          </button>
        </div>
      </div>

      {recentQuizzes.length > 0 && (
        <div className="learning-recent-quizzes">
          <span className="field-label">Recent Quizzes</span>
          <div className="learning-recent-quiz-list">
            {recentQuizzes.slice(0, 5).map((quiz) => (
              <button
                key={quiz.id}
                type="button"
                className="learning-recent-quiz-btn"
                onClick={() => onOpenQuiz(quiz.id)}
                disabled={isBusy}
              >
                <span className="learning-recent-quiz-title">{quiz.title}</span>
                <span className="muted">{quiz.questions.length} Qs</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
