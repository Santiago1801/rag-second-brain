import { useState } from "react";

import type { EditableFlashcardDraft, StudyDeckSummary } from "../../shared/types/learning";

interface FlashcardDraftReviewerProps {
  drafts: EditableFlashcardDraft[];
  existingDecks: StudyDeckSummary[];
  defaultDeckTitle: string;
  isSaving: boolean;
  onUpdateDraft: (
    clientId: string,
    patch: Partial<Omit<EditableFlashcardDraft, "clientId">>,
  ) => void;
  onRemoveDraft: (clientId: string) => void;
  onAddBlankDraft: () => void;
  onSaveApproved: (options: {
    mode: "new" | "existing";
    deckTitle: string;
    deckDescription: string;
    existingDeckId: string;
  }) => Promise<void>;
  onCancel: () => void;
}

export function FlashcardDraftReviewer({
  drafts,
  existingDecks,
  defaultDeckTitle,
  isSaving,
  onUpdateDraft,
  onRemoveDraft,
  onAddBlankDraft,
  onSaveApproved,
  onCancel,
}: FlashcardDraftReviewerProps) {
  const [saveMode, setSaveMode] = useState<"new" | "existing">("new");
  const [deckTitle, setDeckTitle] = useState<string>(defaultDeckTitle);
  const [deckDescription, setDeckDescription] = useState<string>("");
  const [existingDeckId, setExistingDeckId] = useState<string>(existingDecks[0]?.id ?? "");

  const approvedCount = drafts.filter(
    (item) => item.approved && item.front.trim().length > 0 && item.back.trim().length > 0,
  ).length;

  const handleSave = () => {
    void onSaveApproved({
      mode: saveMode,
      deckTitle,
      deckDescription,
      existingDeckId,
    });
  };

  return (
    <section className="draft-reviewer-shell">
      <div className="focus-topbar">
        <button type="button" className="btn-secondary btn-compact" onClick={onCancel}>
          &larr; Cancel
        </button>
        <span className="focus-title">Review &amp; Edit Flashcard Drafts</span>
        <span className="badge badge-ok">
          {approvedCount} / {drafts.length} approved
        </span>
      </div>

      <div className="card draft-save-bar">
        <div className="draft-save-mode-row">
          <div className="scope-mode-group">
            <button
              type="button"
              className={`filter-pill ${saveMode === "new" ? "filter-pill-active" : ""}`}
              onClick={() => setSaveMode("new")}
              disabled={isSaving}
            >
              Save as New Deck
            </button>
            <button
              type="button"
              className={`filter-pill ${saveMode === "existing" ? "filter-pill-active" : ""}`}
              onClick={() => setSaveMode("existing")}
              disabled={isSaving || existingDecks.length === 0}
            >
              Add to Existing Deck
            </button>
          </div>

          <div className="draft-save-actions">
            <button
              type="button"
              className="btn-secondary btn-compact"
              onClick={onAddBlankDraft}
              disabled={isSaving}
            >
              + Blank Card
            </button>
            <button
              type="button"
              className="btn-primary"
              onClick={handleSave}
              disabled={isSaving || approvedCount === 0}
            >
              {isSaving ? "Saving..." : `Save ${approvedCount} Approved Card(s)`}
            </button>
          </div>
        </div>

        {saveMode === "new" ? (
          <div className="draft-deck-fields">
            <div className="field-group">
              <label className="field-label" htmlFor="new-deck-title">
                Deck Title
              </label>
              <input
                id="new-deck-title"
                type="text"
                className="text-input"
                value={deckTitle}
                onChange={(event) => setDeckTitle(event.target.value)}
                placeholder="e.g. Hexagonal Architecture & SM-2"
                disabled={isSaving}
              />
            </div>
            <div className="field-group">
              <label className="field-label" htmlFor="new-deck-description">
                Description (Optional)
              </label>
              <input
                id="new-deck-description"
                type="text"
                className="text-input"
                value={deckDescription}
                onChange={(event) => setDeckDescription(event.target.value)}
                placeholder="Core concepts to reinforce with spaced repetition"
                disabled={isSaving}
              />
            </div>
          </div>
        ) : (
          <div className="field-group">
            <label className="field-label" htmlFor="existing-deck-select">
              Target Study Deck
            </label>
            <select
              id="existing-deck-select"
              className="text-input"
              value={existingDeckId}
              onChange={(event) => setExistingDeckId(event.target.value)}
              disabled={isSaving}
            >
              {existingDecks.map((deck) => (
                <option key={deck.id} value={deck.id}>
                  {deck.title} ({deck.stats.total_cards} cards)
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      <div className="draft-cards-list">
        {drafts.map((draft, index) => (
          <article
            key={draft.clientId}
            className={`card draft-card ${draft.approved ? "" : "draft-card-muted"}`}
          >
            <div className="draft-card-header">
              <label className="draft-approve-toggle">
                <input
                  type="checkbox"
                  checked={draft.approved}
                  onChange={(event) =>
                    onUpdateDraft(draft.clientId, { approved: event.target.checked })
                  }
                  disabled={isSaving}
                />
                <span>Card #{index + 1}</span>
              </label>

              <div className="draft-card-controls">
                <input
                  type="text"
                  className="text-input draft-section-input"
                  value={draft.section_title ?? ""}
                  onChange={(event) =>
                    onUpdateDraft(draft.clientId, {
                      section_title: event.target.value || null,
                    })
                  }
                  placeholder="Section tag (optional)"
                  disabled={isSaving}
                />
                <button
                  type="button"
                  className="btn-danger-outline btn-xs"
                  onClick={() => onRemoveDraft(draft.clientId)}
                  disabled={isSaving}
                >
                  Discard
                </button>
              </div>
            </div>

            <div className="draft-card-fields">
              <div className="field-group">
                <span className="field-label">Front (Question / Prompt)</span>
                <textarea
                  className="text-input draft-textarea"
                  rows={2}
                  value={draft.front}
                  onChange={(event) => onUpdateDraft(draft.clientId, { front: event.target.value })}
                  disabled={isSaving}
                />
              </div>

              <div className="field-group">
                <span className="field-label">Back (Answer)</span>
                <textarea
                  className="text-input draft-textarea"
                  rows={3}
                  value={draft.back}
                  onChange={(event) => onUpdateDraft(draft.clientId, { back: event.target.value })}
                  disabled={isSaving}
                />
              </div>
            </div>

            {draft.source_excerpt && (
              <p className="muted draft-excerpt">Source excerpt: &ldquo;{draft.source_excerpt}&rdquo;</p>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}
