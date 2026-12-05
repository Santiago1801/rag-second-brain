import { useState } from "react";

import type {
  QuizAttemptResult,
  QuizQuestion,
  QuizSession,
  StudyDeckSummary,
} from "../../shared/types/learning";

interface QuizPracticeViewProps {
  quiz: QuizSession;
  attempts: Record<string, QuizAttemptResult>;
  savedQuestionIds: Record<string, boolean>;
  decks: StudyDeckSummary[];
  isSubmitting: boolean;
  onSubmitAnswer: (questionId: string, userAnswer: string) => Promise<QuizAttemptResult | null>;
  onSaveAsFlashcard: (question: QuizQuestion, targetDeckId: string | null) => Promise<void>;
  onOpenDocument: (documentId: string) => void;
  onExit: () => void;
}

function formatQuestionType(qtype: QuizQuestion["question_type"]): string {
  switch (qtype) {
    case "multiple_choice":
      return "Multiple Choice";
    case "true_false":
      return "True / False";
    case "short_answer":
      return "Short Answer";
  }
}

export function QuizPracticeView({
  quiz,
  attempts,
  savedQuestionIds,
  decks,
  isSubmitting,
  onSubmitAnswer,
  onSaveAsFlashcard,
  onOpenDocument,
  onExit,
}: QuizPracticeViewProps) {
  const [currentIndex, setCurrentIndex] = useState<number>(0);
  const [selectedOption, setSelectedOption] = useState<string>("");
  const [shortAnswer, setShortAnswer] = useState<string>("");
  const [targetDeckId, setTargetDeckId] = useState<string>("");
  const [showSummary, setShowSummary] = useState<boolean>(false);
  const [savingCard, setSavingCard] = useState<boolean>(false);

  const totalQuestions = quiz.questions.length;
  const currentQuestion = quiz.questions[currentIndex];
  const currentAttempt = currentQuestion ? attempts[currentQuestion.id] : undefined;

  const answeredCount = Object.keys(attempts).length;
  const correctCount = Object.values(attempts).filter((a) => a.is_correct).length;
  const progressPercent =
    totalQuestions > 0 ? Math.round(((currentIndex + (currentAttempt ? 1 : 0)) / totalQuestions) * 100) : 0;

  const handleSubmit = async () => {
    if (!currentQuestion || currentAttempt || isSubmitting) {
      return;
    }
    const answer =
      currentQuestion.question_type === "short_answer" ? shortAnswer.trim() : selectedOption.trim();
    if (!answer) {
      return;
    }
    await onSubmitAnswer(currentQuestion.id, answer);
  };

  const handleNext = () => {
    if (currentIndex + 1 < totalQuestions) {
      setCurrentIndex((prev) => prev + 1);
      setSelectedOption("");
      setShortAnswer("");
    } else {
      setShowSummary(true);
    }
  };

  const handleSaveCard = async (question: QuizQuestion) => {
    setSavingCard(true);
    try {
      await onSaveAsFlashcard(question, targetDeckId || null);
    } finally {
      setSavingCard(false);
    }
  };

  if (showSummary || !currentQuestion) {
    const scorePercent =
      totalQuestions > 0 ? Math.round((correctCount / totalQuestions) * 100) : 0;
    const missedQuestions = quiz.questions.filter((q) => {
      const attempt = attempts[q.id];
      return attempt && !attempt.is_correct;
    });

    return (
      <section className="focus-shell">
        <div className="focus-topbar">
          <button type="button" className="btn-secondary btn-compact" onClick={onExit}>
            &larr; Back to Learning Hub
          </button>
          <span className="focus-title">{quiz.title}</span>
          <span className="badge badge-ok">{scorePercent}% Score</span>
        </div>

        <div className="card focus-card">
          <h2 className="focus-heading">Quiz Complete</h2>
          <p className="muted">
            You answered <strong>{correctCount}</strong> of <strong>{totalQuestions}</strong>{" "}
            questions correctly ({answeredCount} answered).
          </p>

          {missedQuestions.length > 0 && (
            <div className="quiz-mistakes-summary">
              <h3>Review Mistakes ({missedQuestions.length})</h3>
              <div className="quiz-mistakes-list">
                {missedQuestions.map((question) => {
                  const saved = Boolean(savedQuestionIds[question.id]);
                  return (
                    <div key={question.id} className="quiz-mistake-item">
                      <div className="quiz-mistake-body">
                        <strong>{question.prompt}</strong>
                        <span className="muted">Correct answer: {question.correct_answer}</span>
                      </div>
                      <div className="quiz-mistake-actions">
                        {question.document_id && (
                          <button
                            type="button"
                            className="btn-secondary btn-xs"
                            onClick={() => onOpenDocument(question.document_id as string)}
                          >
                            Open Note
                          </button>
                        )}
                        <button
                          type="button"
                          className="btn-primary btn-xs"
                          disabled={saved || savingCard}
                          onClick={() => void handleSaveCard(question)}
                        >
                          {saved ? "Saved ✓" : "Save as Flashcard"}
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          <div className="focus-footer-actions">
            <button
              type="button"
              className="btn-secondary"
              onClick={() => {
                setCurrentIndex(0);
                setShowSummary(false);
              }}
            >
              Review Questions
            </button>
            <button type="button" className="btn-primary" onClick={onExit}>
              Done
            </button>
          </div>
        </div>
      </section>
    );
  }

  const isSaved = Boolean(savedQuestionIds[currentQuestion.id]);
  const canSubmit =
    !currentAttempt &&
    !isSubmitting &&
    (currentQuestion.question_type === "short_answer"
      ? shortAnswer.trim().length > 0
      : selectedOption.trim().length > 0);

  return (
    <section className="focus-shell">
      <div className="focus-topbar">
        <button type="button" className="btn-secondary btn-compact" onClick={onExit}>
          &larr; Exit Quiz
        </button>
        <div className="focus-progress-wrap">
          <div className="focus-progress-meta">
            <span>
              Question {currentIndex + 1} of {totalQuestions}
            </span>
            <span className="muted">
              Score: {correctCount}/{answeredCount}
            </span>
          </div>
          <div className="progress-track" aria-hidden="true">
            <div className="progress-fill" style={{ width: `${progressPercent}%` }} />
          </div>
        </div>
        <span className="badge badge-neutral">
          {formatQuestionType(currentQuestion.question_type)}
        </span>
      </div>

      <div className="card focus-card">
        <h2 className="quiz-prompt">{currentQuestion.prompt}</h2>

        {currentQuestion.question_type === "short_answer" ? (
          <div className="quiz-short-answer-box">
            <textarea
              className="text-input quiz-short-textarea"
              rows={3}
              placeholder="Type your concise answer..."
              value={currentAttempt ? currentAttempt.user_answer : shortAnswer}
              onChange={(event) => setShortAnswer(event.target.value)}
              disabled={Boolean(currentAttempt) || isSubmitting}
            />
          </div>
        ) : (
          <div className="quiz-options-list">
            {currentQuestion.options.map((option) => {
              const isSelected = currentAttempt
                ? currentAttempt.user_answer === option
                : selectedOption === option;
              const isCorrectOption =
                Boolean(currentAttempt) && currentQuestion.correct_answer === option;
              const isWrongSelected =
                Boolean(currentAttempt) && isSelected && !currentAttempt?.is_correct;

              let stateClass = "";
              if (isCorrectOption) {
                stateClass = "quiz-option-correct";
              } else if (isWrongSelected) {
                stateClass = "quiz-option-wrong";
              } else if (isSelected) {
                stateClass = "quiz-option-selected";
              }

              return (
                <button
                  key={option}
                  type="button"
                  className={`quiz-option-btn ${stateClass}`}
                  onClick={() => setSelectedOption(option)}
                  disabled={Boolean(currentAttempt) || isSubmitting}
                >
                  {option}
                </button>
              );
            })}
          </div>
        )}

        {!currentAttempt ? (
          <div className="focus-footer-actions">
            <button
              type="button"
              className="btn-primary"
              disabled={!canSubmit}
              onClick={() => void handleSubmit()}
            >
              {isSubmitting ? "Checking..." : "Check Answer"}
            </button>
          </div>
        ) : (
          <div
            className={`quiz-feedback-panel ${
              currentAttempt.is_correct ? "quiz-feedback-ok" : "quiz-feedback-error"
            }`}
          >
            <div className="quiz-feedback-header">
              <span
                className={`badge ${currentAttempt.is_correct ? "badge-ok" : "badge-error"}`}
              >
                {currentAttempt.is_correct ? "Correct" : "Incorrect"}
              </span>
              {!currentAttempt.is_correct && (
                <span className="quiz-correct-label">
                  Correct answer: <strong>{currentAttempt.correct_answer}</strong>
                </span>
              )}
            </div>

            <p className="quiz-explanation">{currentAttempt.explanation}</p>

            {(currentAttempt.source_excerpt || currentAttempt.document_id) && (
              <div className="source-citation-box">
                <div className="source-citation-header">
                  <span className="field-label">
                    Source{currentAttempt.document_title ? `: ${currentAttempt.document_title}` : ""}
                  </span>
                  {currentAttempt.document_id && (
                    <button
                      type="button"
                      className="btn-secondary btn-xs"
                      onClick={() => onOpenDocument(currentAttempt.document_id as string)}
                    >
                      Open Source Note
                    </button>
                  )}
                </div>
                {currentAttempt.source_excerpt && (
                  <blockquote className="source-excerpt-quote">
                    {currentAttempt.source_excerpt}
                  </blockquote>
                )}
              </div>
            )}

            <div className="quiz-feedback-footer">
              <div className="quiz-save-card-group">
                {decks.length > 0 && (
                  <select
                    className="text-input quiz-deck-select"
                    aria-label="Target flashcard deck"
                    value={targetDeckId}
                    onChange={(event) => setTargetDeckId(event.target.value)}
                    disabled={isSaved || savingCard}
                  >
                    <option value="">Quiz Mistakes (Auto Deck)</option>
                    {decks.map((deck) => (
                      <option key={deck.id} value={deck.id}>
                        {deck.title}
                      </option>
                    ))}
                  </select>
                )}
                <button
                  type="button"
                  className={currentAttempt.is_correct ? "btn-secondary btn-compact" : "btn-primary btn-compact"}
                  disabled={isSaved || savingCard}
                  onClick={() => void handleSaveCard(currentQuestion)}
                >
                  {isSaved ? "Saved as Flashcard ✓" : "Save as Flashcard"}
                </button>
              </div>

              <button type="button" className="btn-primary" onClick={handleNext}>
                {currentIndex + 1 < totalQuestions ? "Next Question →" : "View Summary"}
              </button>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
