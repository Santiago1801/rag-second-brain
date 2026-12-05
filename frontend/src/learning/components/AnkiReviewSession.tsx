import { useEffect, useState } from "react";

import type {
  Flashcard,
  ReviewFlashcardResponse,
  ReviewRating,
  StudyDeckSummary,
} from "../../shared/types/learning";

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

const RATING_BUTTONS: ReadonlyArray<{
  rating: ReviewRating;
  label: string;
  hint: string;
  className: string;
}> = [
  { rating: "again", label: "Again", hint: "Repeat now", className: "anki-btn-again" },
  { rating: "hard", label: "Hard", hint: "Shorter step", className: "anki-btn-hard" },
  { rating: "good", label: "Good", hint: "Standard SM-2", className: "anki-btn-good" },
  { rating: "easy", label: "Easy", hint: "Longer step", className: "anki-btn-easy" },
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
      <section className="focus-shell">
        <div className="focus-topbar">
          <button type="button" className="btn-secondary btn-compact" onClick={onExit}>
            &larr; Back to Decks
          </button>
          <span className="focus-title">{deck.title}</span>
          <span className="badge badge-ok">Session Complete</span>
        </div>

        <div className="card focus-card anki-complete-card">
          <h2 className="focus-heading">All Due Cards Reviewed</h2>
          <p className="muted">
            Completed <strong>{reviewedCount}</strong> review(s) in this session
            {againCount > 0 ? ` (${againCount} reinforced after "Again")` : ""}.
          </p>
          <button type="button" className="btn-primary" onClick={onExit}>
            Return to Learning Hub
          </button>
        </div>
      </section>
    );
  }

  return (
    <section className="focus-shell">
      <div className="focus-topbar">
        <button type="button" className="btn-secondary btn-compact" onClick={onExit}>
          &larr; Exit Review
        </button>
        <span className="focus-title">{deck.title}</span>
        <div className="anki-queue-badges">
          <span className="badge badge-ok">Remaining: {queue.length}</span>
          <span className="badge badge-neutral">Reviewed: {reviewedCount}</span>
        </div>
      </div>

      {lastReviewFeedback && (
        <div className="anki-schedule-pill">
          Last rating: <strong>{lastReviewFeedback.review_log.rating.toUpperCase()}</strong> &middot;
          Next interval:{" "}
          <strong>
            {lastReviewFeedback.review_log.new_interval_days === 0
              ? "Today (re-queued)"
              : `${lastReviewFeedback.review_log.new_interval_days} day(s)`}
          </strong>{" "}
          &middot; EF:{" "}
          <strong>{lastReviewFeedback.review_log.new_ease_factor.toFixed(2)}</strong>
        </div>
      )}

      <article className="card focus-card anki-card">
        <div className="anki-card-meta">
          <div className="deck-card-meta-chips">
            {currentCard.section_title && (
              <span className="group-chip">{currentCard.section_title}</span>
            )}
            {currentCard.lapses > 0 && (
              <span className="badge badge-warn">Reinforce · {currentCard.lapses} lapse(s)</span>
            )}
          </div>
          <span className="muted anki-ef-meta">
            Reps: {currentCard.repetitions} · EF: {currentCard.ease_factor.toFixed(2)}
          </span>
        </div>

        <div className="anki-face anki-front">
          <span className="field-label">Front</span>
          <p className="anki-front-text">{currentCard.front}</p>
        </div>

        {!isRevealed ? (
          <div className="anki-reveal-row">
            <button
              type="button"
              className="btn-primary anki-reveal-btn"
              onClick={() => setIsRevealed(true)}
            >
              Reveal Answer
            </button>
          </div>
        ) : (
          <>
            <div className="anki-face anki-back">
              <span className="field-label">Back</span>
              <p className="anki-back-text">{currentCard.back}</p>
            </div>

            {(currentCard.source_excerpt || currentCard.document_id) && (
              <div className="source-citation-box">
                <div className="source-citation-header">
                  <span className="field-label">Source Reference</span>
                  {currentCard.document_id && (
                    <button
                      type="button"
                      className="btn-secondary btn-xs"
                      onClick={() => onOpenDocument(currentCard.document_id as string)}
                    >
                      Open Source Note
                    </button>
                  )}
                </div>
                {currentCard.source_excerpt && (
                  <blockquote className="source-excerpt-quote">
                    {currentCard.source_excerpt}
                  </blockquote>
                )}
              </div>
            )}

            <div className="anki-rating-grid" role="group" aria-label="SM-2 Recall Rating">
              {RATING_BUTTONS.map((btn) => (
                <button
                  key={btn.rating}
                  type="button"
                  className={`anki-rating-btn ${btn.className}`}
                  disabled={isSubmitting}
                  onClick={() => void onRate(btn.rating)}
                >
                  <span className="anki-rating-label">{btn.label}</span>
                  <span className="anki-rating-hint">{btn.hint}</span>
                </button>
              ))}
            </div>
          </>
        )}
      </article>
    </section>
  );
}
