import { useState } from "react";

import { Icon } from "../../shared/components/Icon";
import type {
  QuizAttemptResult,
  QuizQuestion,
  QuizSession,
  StudyDeckSummary,
} from "../../shared/types/learning";
import { FocusHeader } from "./FocusHeader";
import { SourceExcerpt } from "./SourceExcerpt";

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
      return "Multiple choice";
    case "true_false":
      return "True or false";
    case "short_answer":
      return "Short answer";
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
      <>
        <FocusHeader
          backLabel="Learning"
          title={quiz.title}
          detail={`${answeredCount} of ${totalQuestions} answered`}
          onBack={onExit}
        />
        <section className="focus-card glass">
          <h1 className="focus-score">
            {correctCount} of {totalQuestions}
          </h1>
          <p className="muted">
            {missedQuestions.length === 0
              ? `You scored ${scorePercent}%.`
              : `You scored ${scorePercent}%. Save the ones you missed to review them later.`}
          </p>

          {missedQuestions.length > 0 && (
            <ul className="quiz-mistakes" aria-label="Questions you missed">
              {missedQuestions.map((question) => {
                const saved = Boolean(savedQuestionIds[question.id]);
                const documentId = question.document_id;
                return (
                  <li key={question.id} className="card">
                    <strong>{question.prompt}</strong>
                    <span className="text-ok">{question.correct_answer}</span>
                    <div className="quiz-mistake-actions">
                      <button
                        type="button"
                        className="link-btn"
                        disabled={saved || savingCard}
                        onClick={() => void handleSaveCard(question)}
                      >
                        {saved ? "Saved as flashcard" : "Save as flashcard"}
                      </button>
                      {documentId && (
                        <button
                          type="button"
                          className="link-btn link-btn-neutral"
                          onClick={() => onOpenDocument(documentId)}
                        >
                          Open note
                        </button>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}

          <div className="focus-actions">
            <button
              type="button"
              className="btn-secondary btn-large"
              onClick={() => {
                setCurrentIndex(0);
                setShowSummary(false);
              }}
            >
              Review questions
            </button>
            <button type="button" className="btn-primary btn-large" onClick={onExit}>
              Done
            </button>
          </div>
        </section>
      </>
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
    <>
      <FocusHeader
        backLabel="Exit quiz"
        title={quiz.title}
        detail={`${currentIndex + 1} of ${totalQuestions}`}
        onBack={onExit}
      />

      <section className="focus-card glass">
        <div className="progress-track" aria-hidden="true">
          <div className="progress-fill" style={{ width: `${progressPercent}%` }} />
        </div>
        <p className="muted focus-meta">
          <span>{formatQuestionType(currentQuestion.question_type)}</span>
          {answeredCount > 0 && (
            <span>
              {correctCount} of {answeredCount} correct
            </span>
          )}
        </p>
        <h1 className="focus-prompt">{currentQuestion.prompt}</h1>

        {currentQuestion.question_type === "short_answer" ? (
          <textarea
            className="text-input quiz-short-answer"
            rows={3}
            placeholder="Type your answer"
            aria-label="Your answer"
            value={currentAttempt ? currentAttempt.user_answer : shortAnswer}
            onChange={(event) => setShortAnswer(event.target.value)}
            disabled={Boolean(currentAttempt) || isSubmitting}
          />
        ) : (
          <div className="quiz-options" role="group" aria-label="Answer options">
            {currentQuestion.options.map((option) => {
              const isSelected = currentAttempt
                ? currentAttempt.user_answer === option
                : selectedOption === option;
              const isCorrect =
                Boolean(currentAttempt) && currentQuestion.correct_answer === option;
              const isWrong = isSelected && currentAttempt?.is_correct === false && !isCorrect;

              let stateClass = "";
              if (isCorrect) {
                stateClass = "quiz-option-correct";
              } else if (isWrong) {
                stateClass = "quiz-option-wrong";
              } else if (isSelected) {
                stateClass = "quiz-option-selected";
              }

              return (
                <button
                  key={option}
                  type="button"
                  className={`quiz-option ${stateClass}`}
                  aria-pressed={isSelected}
                  onClick={() => setSelectedOption(option)}
                  disabled={Boolean(currentAttempt) || isSubmitting}
                >
                  <span>{option}</span>
                  {isCorrect && <Icon name="check" size={20} />}
                  {isWrong && <Icon name="close" size={20} />}
                </button>
              );
            })}
          </div>
        )}

        {!currentAttempt ? (
          <div className="focus-actions">
            <button
              type="button"
              className="btn-primary btn-large"
              disabled={!canSubmit}
              onClick={() => void handleSubmit()}
            >
              {isSubmitting ? "Checking..." : "Check answer"}
            </button>
          </div>
        ) : (
          <>
            <div className="quiz-feedback" role="status">
              <strong className={currentAttempt.is_correct ? "text-ok" : "text-error"}>
                {currentAttempt.is_correct ? "Correct" : "Not quite"}
              </strong>
              {!currentAttempt.is_correct && (
                <p>
                  Correct answer: <strong>{currentAttempt.correct_answer}</strong>
                </p>
              )}
              <p>{currentAttempt.explanation}</p>
              <SourceExcerpt
                excerpt={currentAttempt.source_excerpt}
                documentId={currentAttempt.document_id}
                linkLabel={currentAttempt.document_title ?? "Open source note"}
                onOpenDocument={onOpenDocument}
              />
            </div>

            <div className="focus-actions">
              <div className="quiz-save-card">
                <button
                  type="button"
                  className="btn-secondary btn-large"
                  disabled={isSaved || savingCard}
                  onClick={() => void handleSaveCard(currentQuestion)}
                >
                  {isSaved ? "Saved as flashcard" : "Save as flashcard"}
                </button>
                {decks.length > 0 && !isSaved && (
                  <select
                    className="text-input"
                    aria-label="Deck for the new flashcard"
                    value={targetDeckId}
                    onChange={(event) => setTargetDeckId(event.target.value)}
                    disabled={savingCard}
                  >
                    <option value="">Quiz Mistakes</option>
                    {decks
                      .filter((deck) => deck.title !== "Quiz Mistakes")
                      .map((deck) => (
                        <option key={deck.id} value={deck.id}>
                          {deck.title}
                        </option>
                      ))}
                  </select>
                )}
              </div>
              <button type="button" className="btn-primary btn-large" onClick={handleNext}>
                {currentIndex + 1 < totalQuestions ? "Next question" : "See results"}
              </button>
            </div>
          </>
        )}
      </section>
    </>
  );
}
