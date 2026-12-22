import { SegmentedControl } from "../../shared/components/SegmentedControl";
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
  { value: "multiple_choice", label: "Multiple choice" },
  { value: "true_false", label: "True / False" },
  { value: "short_answer", label: "Short answer" },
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
    <section className="study-creator glass">
      <div className="study-creator-header">
        <div>
          <h2>Create from your notes</h2>
          <p className="muted">
            {availableNotes.length} {availableNotes.length === 1 ? "note" : "notes"} available
          </p>
        </div>
        <SegmentedControl<StudyScopeMode>
          label="Notes to study"
          value={scopeMode}
          disabled={isBusy}
          onChange={onChangeScopeMode}
          options={[
            { value: "all", label: "All notes" },
            { value: "group", label: "By group", disabled: availableGroups.length === 0 },
            {
              value: "documents",
              label:
                selectedDocumentIds.length > 0
                  ? `Specific notes (${selectedDocumentIds.length})`
                  : "Specific notes",
              disabled: !hasNotes,
            },
          ]}
        />
      </div>

      {scopeMode === "group" && (
        <select
          className="text-input scope-select"
          aria-label="Group to study"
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
      )}

      {scopeMode === "documents" && (
        <div className="pill-row pill-row-scroll" role="group" aria-label="Select notes">
          {availableNotes.map((note) => {
            const isSelected = selectedDocumentIds.includes(note.id);
            return (
              <button
                key={note.id}
                type="button"
                className={`filter-pill ${isSelected ? "filter-pill-active" : ""}`}
                aria-pressed={isSelected}
                onClick={() => onToggleDocument(note.id)}
                disabled={isBusy}
              >
                {note.title}
              </button>
            );
          })}
        </div>
      )}

      <div className="study-creator-grid">
        <div className="study-creator-column">
          <div className="study-creator-row">
            <h3>Quiz</h3>
            <label>
              <span className="field-label">Questions</span>
              <input
                type="number"
                min={1}
                max={20}
                value={questionCount}
                onChange={(event) =>
                  onChangeQuestionCount(Math.max(1, Math.min(20, Number(event.target.value) || 1)))
                }
                className="text-input"
                disabled={isBusy}
              />
            </label>
          </div>
          <div className="pill-row" role="group" aria-label="Question types">
            {QUESTION_TYPE_LABELS.map((item) => {
              const isActive = selectedQuestionTypes.includes(item.value);
              return (
                <button
                  key={item.value}
                  type="button"
                  className={`filter-pill ${isActive ? "filter-pill-active" : ""}`}
                  aria-pressed={isActive}
                  onClick={() => onToggleQuestionType(item.value)}
                  disabled={isBusy}
                >
                  {item.label}
                </button>
              );
            })}
          </div>
          <button
            type="button"
            className="btn-light"
            onClick={onGenerateQuiz}
            disabled={isBusy || !hasNotes}
          >
            {isGeneratingQuiz ? "Generating quiz..." : "Generate quiz"}
          </button>
        </div>

        <div className="study-creator-column">
          <div className="study-creator-row">
            <h3>Flashcards</h3>
            <label>
              <span className="field-label">Cards</span>
              <input
                type="number"
                min={1}
                max={30}
                value={cardCount}
                onChange={(event) =>
                  onChangeCardCount(Math.max(1, Math.min(30, Number(event.target.value) || 1)))
                }
                className="text-input"
                disabled={isBusy}
              />
            </label>
          </div>
          <p className="muted">Review and edit each draft before saving it to a deck.</p>
          <button
            type="button"
            className="btn-light"
            onClick={onGenerateDrafts}
            disabled={isBusy || !hasNotes}
          >
            {isGeneratingDrafts ? "Generating drafts..." : "Generate drafts"}
          </button>
        </div>
      </div>

      {recentQuizzes.length > 0 && (
        <div className="recent-quizzes">
          <span className="field-label">Recent quizzes</span>
          <div className="pill-row">
            {recentQuizzes.slice(0, 5).map((quiz) => (
              <button
                key={quiz.id}
                type="button"
                className="filter-pill"
                onClick={() => onOpenQuiz(quiz.id)}
                disabled={isBusy}
              >
                {quiz.title}
                <span className="muted">{quiz.questions.length}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
