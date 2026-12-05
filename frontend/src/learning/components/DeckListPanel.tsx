import { useState } from "react";

import type {
  DeckDetail,
  Flashcard,
  FlashcardDraft,
  StudyDeckSummary,
  UpdateFlashcardInput,
} from "../../shared/types/learning";

interface DeckListPanelProps {
  decks: StudyDeckSummary[];
  isLoading: boolean;
  activeDeckDetail: DeckDetail | null;
  isDeckDetailView: boolean;
  onStudyDue: (deck: StudyDeckSummary) => void;
  onOpenDeckDetail: (deckId: string) => void;
  onDeleteDeck: (deckId: string) => void;
  onAddManualCard: (deckId: string, draft: FlashcardDraft) => Promise<void>;
  onUpdateCard: (flashcardId: string, payload: UpdateFlashcardInput) => Promise<void>;
  onDeleteCard: (flashcardId: string) => Promise<void>;
  onOpenDocument: (documentId: string) => void;
  onBackToDecks: () => void;
}

export function DeckListPanel({
  decks,
  isLoading,
  activeDeckDetail,
  isDeckDetailView,
  onStudyDue,
  onOpenDeckDetail,
  onDeleteDeck,
  onAddManualCard,
  onUpdateCard,
  onDeleteCard,
  onOpenDocument,
  onBackToDecks,
}: DeckListPanelProps) {
  const [confirmDeleteDeckId, setConfirmDeleteDeckId] = useState<string | null>(null);
  const [editingCardId, setEditingCardId] = useState<string | null>(null);
  const [editFront, setEditFront] = useState<string>("");
  const [editBack, setEditBack] = useState<string>("");
  const [editSection, setEditSection] = useState<string>("");

  const [newFront, setNewFront] = useState<string>("");
  const [newBack, setNewBack] = useState<string>("");
  const [newSection, setNewSection] = useState<string>("");

  const beginEdit = (card: Flashcard) => {
    setEditingCardId(card.id);
    setEditFront(card.front);
    setEditBack(card.back);
    setEditSection(card.section_title ?? "");
  };

  const submitEdit = async (flashcardId: string) => {
    if (!editFront.trim() || !editBack.trim()) {
      return;
    }
    await onUpdateCard(flashcardId, {
      front: editFront.trim(),
      back: editBack.trim(),
      section_title: editSection.trim(),
    });
    setEditingCardId(null);
  };

  const submitManualCard = async () => {
    if (!activeDeckDetail || !newFront.trim() || !newBack.trim()) {
      return;
    }
    await onAddManualCard(activeDeckDetail.id, {
      document_id: activeDeckDetail.document_ids[0] ?? null,
      section_title: newSection.trim() || null,
      front: newFront.trim(),
      back: newBack.trim(),
      source_excerpt: null,
    });
    setNewFront("");
    setNewBack("");
    setNewSection("");
  };

  if (isDeckDetailView && activeDeckDetail) {
    return (
      <section className="deck-detail-shell">
        <div className="focus-topbar">
          <button type="button" className="btn-secondary btn-compact" onClick={onBackToDecks}>
            &larr; Back to Decks
          </button>
          <span className="focus-title">{activeDeckDetail.title}</span>
          <button
            type="button"
            className="btn-primary btn-compact"
            disabled={activeDeckDetail.stats.due_cards === 0}
            onClick={() => onStudyDue(activeDeckDetail)}
          >
            Study Due ({activeDeckDetail.stats.due_cards})
          </button>
        </div>

        <div className="card deck-add-card-box">
          <h3>Add Flashcard Manually</h3>
          <div className="draft-card-fields">
            <div className="field-group">
              <span className="field-label">Front</span>
              <textarea
                className="text-input draft-textarea"
                rows={2}
                placeholder="Question or recall prompt..."
                value={newFront}
                onChange={(event) => setNewFront(event.target.value)}
              />
            </div>
            <div className="field-group">
              <span className="field-label">Back</span>
              <textarea
                className="text-input draft-textarea"
                rows={2}
                placeholder="Answer..."
                value={newBack}
                onChange={(event) => setNewBack(event.target.value)}
              />
            </div>
          </div>
          <div className="deck-add-footer">
            <input
              type="text"
              className="text-input draft-section-input"
              placeholder="Section tag (optional)"
              value={newSection}
              onChange={(event) => setNewSection(event.target.value)}
            />
            <button
              type="button"
              className="btn-primary btn-compact"
              disabled={!newFront.trim() || !newBack.trim()}
              onClick={() => void submitManualCard()}
            >
              Add Card
            </button>
          </div>
        </div>

        <div className="deck-cards-list">
          {activeDeckDetail.flashcards.length === 0 ? (
            <div className="card muted">This deck has no flashcards yet.</div>
          ) : (
            activeDeckDetail.flashcards.map((card) => {
              const isEditing = editingCardId === card.id;
              return (
                <article key={card.id} className="card deck-card-item">
                  {isEditing ? (
                    <div className="deck-card-edit-form">
                      <div className="draft-card-fields">
                        <div className="field-group">
                          <span className="field-label">Front</span>
                          <textarea
                            className="text-input draft-textarea"
                            rows={2}
                            value={editFront}
                            onChange={(event) => setEditFront(event.target.value)}
                          />
                        </div>
                        <div className="field-group">
                          <span className="field-label">Back</span>
                          <textarea
                            className="text-input draft-textarea"
                            rows={2}
                            value={editBack}
                            onChange={(event) => setEditBack(event.target.value)}
                          />
                        </div>
                      </div>
                      <div className="deck-add-footer">
                        <input
                          type="text"
                          className="text-input draft-section-input"
                          placeholder="Section tag (optional)"
                          value={editSection}
                          onChange={(event) => setEditSection(event.target.value)}
                        />
                        <div className="deck-card-btn-row">
                          <button
                            type="button"
                            className="btn-secondary btn-xs"
                            onClick={() => setEditingCardId(null)}
                          >
                            Cancel
                          </button>
                          <button
                            type="button"
                            className="btn-primary btn-xs"
                            onClick={() => void submitEdit(card.id)}
                          >
                            Save Changes
                          </button>
                        </div>
                      </div>
                    </div>
                  ) : (
                    <>
                      <div className="deck-card-top">
                        <div className="deck-card-meta-chips">
                          {card.section_title && (
                            <span className="group-chip">{card.section_title}</span>
                          )}
                          <span className="badge badge-neutral">
                            Reps: {card.repetitions} · Int: {card.interval_days}d · EF:{" "}
                            {card.ease_factor.toFixed(2)}
                          </span>
                          {card.lapses > 0 && (
                            <span className="badge badge-warn">Lapses: {card.lapses}</span>
                          )}
                        </div>
                        <div className="deck-card-btn-row">
                          {card.document_id && (
                            <button
                              type="button"
                              className="btn-secondary btn-xs"
                              onClick={() => onOpenDocument(card.document_id as string)}
                            >
                              Source Note
                            </button>
                          )}
                          <button
                            type="button"
                            className="btn-secondary btn-xs"
                            onClick={() => beginEdit(card)}
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            className="btn-danger-outline btn-xs"
                            onClick={() => void onDeleteCard(card.id)}
                          >
                            Delete
                          </button>
                        </div>
                      </div>
                      <div className="deck-card-qa">
                        <div>
                          <span className="field-label">Front</span>
                          <p className="deck-card-text">{card.front}</p>
                        </div>
                        <div>
                          <span className="field-label">Back</span>
                          <p className="deck-card-text">{card.back}</p>
                        </div>
                      </div>
                    </>
                  )}
                </article>
              );
            })
          )}
        </div>
      </section>
    );
  }

  return (
    <section className="decks-section">
      <div className="decks-section-header">
        <div>
          <h2>Spaced-Repetition Study Decks (SM-2)</h2>
          <p className="muted learning-subtitle">
            Cards with lapses or low ease factor are automatically prioritized first in your review
            queue.
          </p>
        </div>
        <span className="badge badge-neutral">{decks.length} deck(s)</span>
      </div>

      {isLoading ? (
        <div className="card muted">Loading study decks...</div>
      ) : decks.length === 0 ? (
        <div className="card learning-empty-card">
          <h3>No study decks yet</h3>
          <p className="muted">
            Generate flashcard drafts from your notes above, review and edit them, and save your
            first SM-2 deck.
          </p>
        </div>
      ) : (
        <div className="deck-grid">
          {decks.map((deck) => {
            const isConfirming = confirmDeleteDeckId === deck.id;
            return (
              <article key={deck.id} className="card deck-card">
                <div className="deck-card-header">
                  <div>
                    <h3 className="deck-title">{deck.title}</h3>
                    {deck.description && <p className="muted deck-desc">{deck.description}</p>}
                  </div>
                  {deck.group_name && <span className="group-chip">{deck.group_name}</span>}
                </div>

                <div className="deck-mastery-row">
                  <div className="deck-mastery-labels">
                    <span className="muted">Mastery</span>
                    <strong>{deck.stats.mastery_percent}%</strong>
                  </div>
                  <div className="progress-track" aria-hidden="true">
                    <div
                      className="progress-fill progress-fill-ok"
                      style={{ width: `${Math.min(100, deck.stats.mastery_percent)}%` }}
                    />
                  </div>
                </div>

                <div className="deck-stats-pills">
                  <span
                    className={`badge ${deck.stats.due_cards > 0 ? "badge-ok" : "badge-neutral"}`}
                  >
                    Due: {deck.stats.due_cards}
                  </span>
                  <span className="badge badge-neutral">Total: {deck.stats.total_cards}</span>
                  <span className="badge badge-neutral">
                    Mastered: {deck.stats.mastered_cards}
                  </span>
                  {deck.stats.struggling_cards > 0 && (
                    <span className="badge badge-warn">
                      Struggling: {deck.stats.struggling_cards}
                    </span>
                  )}
                </div>

                <div className="deck-card-actions">
                  <button
                    type="button"
                    className="btn-primary btn-compact"
                    disabled={deck.stats.due_cards === 0}
                    onClick={() => onStudyDue(deck)}
                  >
                    {deck.stats.due_cards > 0
                      ? `Study Due Cards (${deck.stats.due_cards})`
                      : "All Caught Up"}
                  </button>

                  <button
                    type="button"
                    className="btn-secondary btn-compact"
                    onClick={() => onOpenDeckDetail(deck.id)}
                  >
                    Browse / Edit
                  </button>

                  {isConfirming ? (
                    <div className="delete-confirm-group">
                      <button
                        type="button"
                        className="btn-danger btn-xs"
                        onClick={() => {
                          setConfirmDeleteDeckId(null);
                          onDeleteDeck(deck.id);
                        }}
                      >
                        Confirm
                      </button>
                      <button
                        type="button"
                        className="btn-secondary btn-xs"
                        onClick={() => setConfirmDeleteDeckId(null)}
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      className="btn-danger-outline btn-compact"
                      onClick={() => setConfirmDeleteDeckId(deck.id)}
                    >
                      Delete
                    </button>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
