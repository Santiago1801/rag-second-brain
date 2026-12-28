import { useState } from "react";

import type { StudyDeckSummary } from "../../shared/types/learning";

interface DeckListPanelProps {
  decks: StudyDeckSummary[];
  onStudyDue: (deck: StudyDeckSummary) => void;
  onOpenDeckDetail: (deckId: string) => void;
  onDeleteDeck: (deckId: string) => void;
}

function describeDeck({ stats, group_name }: StudyDeckSummary): string {
  const parts = [`${stats.total_cards} ${stats.total_cards === 1 ? "card" : "cards"}`];
  if (stats.mastered_cards > 0) {
    parts.push(`${stats.mastered_cards} mastered`);
  }
  if (stats.struggling_cards > 0) {
    parts.push(`${stats.struggling_cards} struggling`);
  }
  if (group_name) {
    parts.push(group_name);
  }
  return parts.join(" · ");
}

export function DeckListPanel({
  decks,
  onStudyDue,
  onOpenDeckDetail,
  onDeleteDeck,
}: DeckListPanelProps) {
  const [confirmDeleteDeckId, setConfirmDeleteDeckId] = useState<string | null>(null);

  if (decks.length === 0) {
    return null;
  }

  return (
    <section className="deck-grid" aria-label="Study decks">
      {decks.map((deck) => {
        const { due_cards: dueCards, mastery_percent: masteryPercent } = deck.stats;
        return (
          <article key={deck.id} className="deck-card glass">
            <div className="deck-card-header">
              <div>
                <h2 className="panel-title">{deck.title}</h2>
                <p className="muted">{describeDeck(deck)}</p>
              </div>
              <span className="deck-due muted">
                <strong className={dueCards > 0 ? "deck-due-active" : ""}>{dueCards}</strong> due
              </span>
            </div>
            {deck.description && <p className="muted">{deck.description}</p>}

            <div className="deck-mastery">
              <div className="deck-mastery-labels">
                <span className="muted">Mastery</span>
                <strong>{masteryPercent}%</strong>
              </div>
              <div className="progress-track" aria-hidden="true">
                <div
                  className="progress-fill progress-fill-ok"
                  style={{ width: `${Math.min(100, masteryPercent)}%` }}
                />
              </div>
            </div>

            {confirmDeleteDeckId === deck.id ? (
              <div className="deck-card-actions">
                <button
                  type="button"
                  className="btn-danger btn-compact"
                  onClick={() => {
                    setConfirmDeleteDeckId(null);
                    onDeleteDeck(deck.id);
                  }}
                >
                  Delete deck
                </button>
                <button
                  type="button"
                  className="btn-secondary btn-compact"
                  onClick={() => setConfirmDeleteDeckId(null)}
                >
                  Cancel
                </button>
              </div>
            ) : (
              <div className="deck-card-actions">
                {dueCards > 0 ? (
                  <button
                    type="button"
                    className="btn-light btn-compact"
                    onClick={() => onStudyDue(deck)}
                  >
                    Study
                  </button>
                ) : (
                  <span className="text-ok">All caught up</span>
                )}
                <button
                  type="button"
                  className="btn-secondary btn-compact"
                  onClick={() => onOpenDeckDetail(deck.id)}
                >
                  Browse
                </button>
                <button
                  type="button"
                  className="link-btn link-btn-danger"
                  aria-label={`Delete deck ${deck.title}`}
                  onClick={() => setConfirmDeleteDeckId(deck.id)}
                >
                  Delete
                </button>
              </div>
            )}
          </article>
        );
      })}
    </section>
  );
}
