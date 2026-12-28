import { useEffect, useRef, useState } from "react";

import { SegmentedControl } from "../../shared/components/SegmentedControl";
import type { EditableFlashcardDraft, StudyDeckSummary } from "../../shared/types/learning";
import { FocusHeader } from "./FocusHeader";

type SaveMode = "new" | "existing";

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
    mode: SaveMode;
    deckTitle: string;
    deckDescription: string;
    existingDeckId: string;
  }) => Promise<void>;
  onCancel: () => void;
}

function isReadyToSave(draft: EditableFlashcardDraft): boolean {
  return draft.approved && draft.front.trim().length > 0 && draft.back.trim().length > 0;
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
  const [saveMode, setSaveMode] = useState<SaveMode>("new");
  const [deckTitle, setDeckTitle] = useState<string>(defaultDeckTitle);
  const [deckDescription, setDeckDescription] = useState<string>("");
  const [existingDeckId, setExistingDeckId] = useState<string>(existingDecks[0]?.id ?? "");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const previousCountRef = useRef<number>(drafts.length);

  // A card that was just added becomes the one being edited.
  useEffect(() => {
    const lastDraft = drafts[drafts.length - 1];
    if (lastDraft && drafts.length > previousCountRef.current) {
      setSelectedId(lastDraft.clientId);
    }
    previousCountRef.current = drafts.length;
  }, [drafts]);

  const approvedCount = drafts.filter(isReadyToSave).length;
  const selectedIndex = Math.max(
    drafts.findIndex((draft) => draft.clientId === selectedId),
    0,
  );
  const selectedDraft = drafts[selectedIndex];

  const handleDiscard = (clientId: string) => {
    const neighbor = drafts[selectedIndex + 1] ?? drafts[selectedIndex - 1];
    setSelectedId(neighbor?.clientId ?? null);
    onRemoveDraft(clientId);
  };

  return (
    <>
      <FocusHeader
        backLabel="Cancel"
        title="Flashcard drafts"
        detail={`${approvedCount} of ${drafts.length} approved`}
        onBack={onCancel}
      />

      <div className="draft-layout">
        <section className="draft-list glass" aria-label="Draft cards">
          <div className="draft-list-header">
            <h2 className="panel-title">Drafts</h2>
            <button
              type="button"
              className="link-btn"
              onClick={onAddBlankDraft}
              disabled={isSaving}
            >
              Add blank
            </button>
          </div>
          {drafts.map((draft, index) => (
            <div
              key={draft.clientId}
              className={`list-row draft-row ${
                draft.clientId === selectedDraft?.clientId ? "list-row-active" : ""
              }`}
            >
              <input
                type="checkbox"
                aria-label={`Approve card ${index + 1}`}
                checked={draft.approved}
                disabled={isSaving}
                onChange={(event) =>
                  onUpdateDraft(draft.clientId, { approved: event.target.checked })
                }
              />
              <button
                type="button"
                className={`draft-row-select ${draft.approved ? "" : "muted"}`}
                aria-current={draft.clientId === selectedDraft?.clientId ? "true" : undefined}
                onClick={() => setSelectedId(draft.clientId)}
              >
                {draft.front.trim() || `Card ${index + 1} (empty)`}
              </button>
            </div>
          ))}
        </section>

        {selectedDraft ? (
          <section className="draft-editor glass" aria-label={`Card ${selectedIndex + 1}`}>
            <div className="draft-editor-header">
              <h2>Card {selectedIndex + 1}</h2>
              <button
                type="button"
                className="link-btn link-btn-danger"
                disabled={isSaving}
                onClick={() => handleDiscard(selectedDraft.clientId)}
              >
                Discard
              </button>
              <button
                type="button"
                className={`btn-secondary ${selectedDraft.approved ? "draft-approved" : ""}`}
                aria-pressed={selectedDraft.approved}
                disabled={isSaving}
                onClick={() =>
                  onUpdateDraft(selectedDraft.clientId, { approved: !selectedDraft.approved })
                }
              >
                {selectedDraft.approved ? "Approved" : "Approve"}
              </button>
            </div>
            <label className="field-group">
              <span className="field-label">Front</span>
              <textarea
                className="text-input draft-front"
                rows={3}
                placeholder="Question or recall prompt"
                value={selectedDraft.front}
                disabled={isSaving}
                onChange={(event) =>
                  onUpdateDraft(selectedDraft.clientId, { front: event.target.value })
                }
              />
            </label>
            <label className="field-group">
              <span className="field-label">Back</span>
              <textarea
                className="text-input"
                rows={5}
                placeholder="Answer"
                value={selectedDraft.back}
                disabled={isSaving}
                onChange={(event) =>
                  onUpdateDraft(selectedDraft.clientId, { back: event.target.value })
                }
              />
            </label>
            <label className="field-group">
              <span className="field-label">Section</span>
              <input
                type="text"
                className="text-input"
                placeholder="Optional"
                value={selectedDraft.section_title ?? ""}
                disabled={isSaving}
                onChange={(event) =>
                  onUpdateDraft(selectedDraft.clientId, {
                    section_title: event.target.value || null,
                  })
                }
              />
            </label>
            {selectedDraft.source_excerpt && (
              <div className="draft-source">
                <span className="field-label">From your note</span>
                <p>{selectedDraft.source_excerpt}</p>
              </div>
            )}
          </section>
        ) : (
          <section className="draft-editor glass">
            <p className="empty-state">No drafts left. Add a blank card or cancel.</p>
          </section>
        )}

        <section className="draft-save glass" aria-label="Save approved cards">
          <h2 className="panel-title">Save to</h2>
          <SegmentedControl<SaveMode>
            label="Destination deck"
            value={saveMode}
            disabled={isSaving}
            onChange={setSaveMode}
            options={[
              { value: "new", label: "New deck" },
              { value: "existing", label: "Existing", disabled: existingDecks.length === 0 },
            ]}
          />
          {saveMode === "new" ? (
            <>
              <label className="field-group">
                <span className="field-label">Title</span>
                <input
                  type="text"
                  className="text-input"
                  value={deckTitle}
                  disabled={isSaving}
                  onChange={(event) => setDeckTitle(event.target.value)}
                />
              </label>
              <label className="field-group">
                <span className="field-label">Description</span>
                <input
                  type="text"
                  className="text-input"
                  placeholder="Optional"
                  value={deckDescription}
                  disabled={isSaving}
                  onChange={(event) => setDeckDescription(event.target.value)}
                />
              </label>
            </>
          ) : (
            <label className="field-group">
              <span className="field-label">Deck</span>
              <select
                className="text-input"
                value={existingDeckId}
                disabled={isSaving}
                onChange={(event) => setExistingDeckId(event.target.value)}
              >
                {existingDecks.map((deck) => (
                  <option key={deck.id} value={deck.id}>
                    {deck.title} ({deck.stats.total_cards} cards)
                  </option>
                ))}
              </select>
            </label>
          )}
          <button
            type="button"
            className="btn-primary btn-large"
            disabled={isSaving || approvedCount === 0}
            onClick={() =>
              void onSaveApproved({ mode: saveMode, deckTitle, deckDescription, existingDeckId })
            }
          >
            {isSaving
              ? "Saving..."
              : `Save ${approvedCount} ${approvedCount === 1 ? "card" : "cards"}`}
          </button>
          <p className="muted draft-save-hint">Only approved cards are saved.</p>
        </section>
      </div>
    </>
  );
}
