import { useEffect, useState } from "react";

import type {
  Flashcard,
  ReviewFlashcardResponse,
  ReviewRating,
  StudyDeckSummary,
} from "../../shared/types/learning";
import { FocusHeader } from "./FocusHeader";
import { SourceExcerpt } from "./SourceExcerpt";

interface AnkiReviewSessionProps {
  deck: StudyDeckSummary;
  queue: Flashcard[];
  reviewedCount: number;
  againCount: number;
  lastReviewFeedback: ReviewFlashcardResponse | null;
  isSubmitting: boolean;
  onRate: (rating: ReviewRating) => Promise<void>;
  onOpenDocument: (documentId: string) => void;
  onExit: () => void;
}

function describeLastReview({ review_log: log }: ReviewFlashcardResponse): string {
  const nextInterval =
    log.new_interval_days === 0
      ? "comes back in this session"
      : `returns in ${log.new_interval_days} ${log.new_interval_days === 1 ? "day" : "days"}`;
  return `Last card: ${log.rating}, ${nextInterval} (ease ${log.new_ease_factor.toFixed(2)})`;
}

const RATING_BUTTONS: ReadonlyArray<{
  rating: ReviewRating;
  label: string;
  hint: string;
  className: string;
}> = [
  { rating: "again", label: "Again", hint: "Repeat now", className: "rating-again" },
  { rating: "hard", label: "Hard", hint: "Shorter step", className: "rating-hard" },
  { rating: "good", label: "Good", hint: "Standard SM-2", className: "rating-good" },
  { rating: "easy", label: "Easy", hint: "Longer step", className: "rating-easy" },
];

export function AnkiReviewSession({
  deck,
  queue,
  reviewedCount,
  againCount,
  lastReviewFeedback,
  isSubmitting,
  onRate,
  onOpenDocument,
  onExit,
}: AnkiReviewSessionProps) {
  const [isRevealed, setIsRevealed] = useState<boolean>(false);
  const currentCard = queue[0];

  useEffect(() => {
    setIsRevealed(false);
  }, [currentCard?.id, reviewedCount]);

  if (!currentCard) {
    return (
      <>
        <FocusHeader
          backLabel="Learning"
          title={deck.title}
          detail={`${reviewedCount} reviewed`}
          onBack={onExit}
        />
        <section className="focus-card focus-card-centered glass">
          <h1 className="focus-score">All done</h1>
          <p className="muted">
            {reviewedCount} {reviewedCount === 1 ? "review" : "reviews"} in this session
            {againCount > 0 ? `, ${againCount} repeated after "Again"` : ""}.
          </p>
          <button type="button" className="btn-primary btn-large" onClick={onExit}>
            Back to Learning
          </button>
        </section>
      </>
    );
  }

  const completedCount = reviewedCount - againCount;
  const progressPercent = Math.round((completedCount / (completedCount + queue.length)) * 100);

  return (
    <>
      <FocusHeader
        backLabel="Exit review"
        title={deck.title}
        detail={`${queue.length} remaining`}
        onBack={onExit}
      />

      <section className="focus-card glass" aria-label="Flashcard">
        <div className="progress-track" aria-hidden="true">
          <div className="progress-fill" style={{ width: `${progressPercent}%` }} />
        </div>
        <p className="muted focus-meta">
          <span>{currentCard.section_title}</span>
          <span>
            {currentCard.lapses > 0 && (
              <span className="text-warn">
                {currentCard.lapses} {currentCard.lapses === 1 ? "lapse" : "lapses"} ·{" "}
              </span>
            )}
            {currentCard.repetitions} {currentCard.repetitions === 1 ? "review" : "reviews"} · Ease{" "}
            {currentCard.ease_factor.toFixed(2)}
          </span>
        </p>
        <h1 className="focus-prompt">{currentCard.front}</h1>

        {!isRevealed ? (
          <div className="focus-actions focus-actions-centered">
            <button
              type="button"
              className="btn-primary btn-large"
              onClick={() => setIsRevealed(true)}
            >
              Reveal answer
            </button>
          </div>
        ) : (
          <>
            <p className="review-answer">{currentCard.back}</p>
            <SourceExcerpt
              excerpt={currentCard.source_excerpt}
              documentId={currentCard.document_id}
              linkLabel="Open source note"
              onOpenDocument={onOpenDocument}
            />
            <div className="rating-grid" role="group" aria-label="How well did you remember?">
              {RATING_BUTTONS.map((button) => (
                <button
                  key={button.rating}
                  type="button"
                  className={`rating-btn ${button.className}`}
                  disabled={isSubmitting}
                  onClick={() => void onRate(button.rating)}
                >
                  <strong>{button.label}</strong>
                  <span>{button.hint}</span>
                </button>
              ))}
            </div>
          </>
        )}
      </section>

      {lastReviewFeedback && (
        <p className="muted review-feedback" role="status">
          {describeLastReview(lastReviewFeedback)}
        </p>
      )}
    </>
  );
}
