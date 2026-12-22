import { useEffect, useMemo, useState } from "react";

import { Icon } from "../../shared/components/Icon";
import { SegmentedControl } from "../../shared/components/SegmentedControl";
import type {
  DeckDetail,
  Flashcard,
  FlashcardDraft,
  StudyDeckSummary,
  UpdateFlashcardInput,
} from "../../shared/types/learning";

interface DeckDetailPanelProps {
  deck: DeckDetail;
  onStudyDue: (deck: StudyDeckSummary) => void;
  onAddManualCard: (deckId: string, draft: FlashcardDraft) => Promise<void>;
  onUpdateCard: (flashcardId: string, payload: UpdateFlashcardInput) => Promise<void>;
  onDeleteCard: (flashcardId: string) => Promise<void>;
  onOpenDocument: (documentId: string) => void;
  onBackToDecks: () => void;
}

type CardFilter = "all" | "due";

interface CardFields {
  front: string;
  back: string;
  section: string;
}

const EMPTY_FIELDS: CardFields = { front: "", back: "", section: "" };

function toFields(card: Flashcard): CardFields {
  return { front: card.front, back: card.back, section: card.section_title ?? "" };
}

function isDue(card: Flashcard): boolean {
  return new Date(card.next_review_at).getTime() <= Date.now();
}

function formatDays(days: number): string {
  return `${days} ${days === 1 ? "day" : "days"}`;
}

function matchesSearch(card: Flashcard, search: string): boolean {
  const query = search.trim().toLowerCase();
  return [card.front, card.back, card.section_title ?? ""].some((value) =>
    value.toLowerCase().includes(query),
  );
}

interface CardEditorProps {
  /** Card being edited, or null to add a new one. */
  card: Flashcard | null;
  onSave: (fields: CardFields) => Promise<void>;
  onDelete: (flashcardId: string) => Promise<void>;
  onOpenDocument: (documentId: string) => void;
}

function CardEditor({ card, onSave, onDelete, onOpenDocument }: CardEditorProps) {
  const [fields, setFields] = useState<CardFields>(card ? toFields(card) : EMPTY_FIELDS);
  const [isBusy, setIsBusy] = useState<boolean>(false);
  const canSave = !isBusy && fields.front.trim().length > 0 && fields.back.trim().length > 0;
  const documentId = card?.document_id;

  const run = async (action: () => Promise<void>) => {
    setIsBusy(true);
    try {
      await action();
    } finally {
      setIsBusy(false);
    }
  };

  return (
    <form
      className="card-editor glass"
      onSubmit={(event) => {
        event.preventDefault();
        if (canSave) {
          void run(() => onSave(fields));
        }
      }}
    >
      <h2 className="panel-title">{card ? "Edit card" : "New card"}</h2>
      <label className="field-group">
        <span className="field-label">Front</span>
        <textarea
          className="text-input card-editor-front"
          rows={3}
          placeholder="Question or recall prompt"
          value={fields.front}
          onChange={(event) => setFields({ ...fields, front: event.target.value })}
        />
      </label>
      <label className="field-group">
        <span className="field-label">Back</span>
        <textarea
          className="text-input"
          rows={4}
          placeholder="Answer"
          value={fields.back}
          onChange={(event) => setFields({ ...fields, back: event.target.value })}
        />
      </label>
      <label className="field-group">
        <span className="field-label">Section</span>
        <input
          type="text"
          className="text-input"
          placeholder="Optional"
          value={fields.section}
          onChange={(event) => setFields({ ...fields, section: event.target.value })}
        />
      </label>

      {card && (
        <dl className="card-stats">
          <div>
            <dt>Interval</dt>
            <dd>{formatDays(card.interval_days)}</dd>
          </div>
          <div>
            <dt>Reviews</dt>
            <dd>{card.repetitions}</dd>
          </div>
          <div>
            <dt>Ease</dt>
            <dd>{card.ease_factor.toFixed(2)}</dd>
          </div>
          <div>
            <dt>Lapses</dt>
            <dd>{card.lapses}</dd>
          </div>
        </dl>
      )}

      <button type="submit" className="btn-light" disabled={!canSave}>
        {card ? "Save changes" : "Add card"}
      </button>
      {card && (
        <div className="card-editor-links">
          {documentId && (
            <button type="button" className="link-btn" onClick={() => onOpenDocument(documentId)}>
              Open source note
            </button>
          )}
          <button
            type="button"
            className="link-btn link-btn-danger"
            disabled={isBusy}
            onClick={() => void run(() => onDelete(card.id))}
          >
            Delete card
          </button>
        </div>
      )}
    </form>
  );
}

export function DeckDetailPanel({
  deck,
  onStudyDue,
  onAddManualCard,
  onUpdateCard,
  onDeleteCard,
  onOpenDocument,
  onBackToDecks,
}: DeckDetailPanelProps) {
  const { flashcards, stats } = deck;
  const [filter, setFilter] = useState<CardFilter>("all");
  const [search, setSearch] = useState<string>("");
  const [selectedCardId, setSelectedCardId] = useState<string | null>(flashcards[0]?.id ?? null);
  const [addedCount, setAddedCount] = useState<number>(0);

  const selectedCard = flashcards.find((card) => card.id === selectedCardId) ?? null;
  const visibleCards = useMemo(
    () =>
      flashcards.filter((card) => (filter === "all" || isDue(card)) && matchesSearch(card, search)),
    [filter, flashcards, search],
  );

  // After deleting the selected card, move to the next one instead of an empty form.
  useEffect(() => {
    if (selectedCardId && !flashcards.some((card) => card.id === selectedCardId)) {
      setSelectedCardId(flashcards[0]?.id ?? null);
    }
  }, [flashcards, selectedCardId]);

  const handleSave = async ({ front, back, section }: CardFields) => {
    if (selectedCard) {
      await onUpdateCard(selectedCard.id, {
        front: front.trim(),
        back: back.trim(),
        section_title: section.trim(),
      });
      return;
    }
    await onAddManualCard(deck.id, {
      document_id: deck.document_ids[0] ?? null,
      section_title: section.trim() || null,
      front: front.trim(),
      back: back.trim(),
      source_excerpt: null,
    });
    setAddedCount((prev) => prev + 1);
  };

  return (
    <>
      <header className="deck-detail-header">
        <div>
          <button type="button" className="link-btn" onClick={onBackToDecks}>
            <Icon name="back" />
            Study decks
          </button>
          <h1>{deck.title}</h1>
          <p className="muted">
            {stats.total_cards} {stats.total_cards === 1 ? "card" : "cards"},{" "}
            {stats.mastery_percent}% mastered
          </p>
        </div>
        <div className="pill-row">
          <button
            type="button"
            className="btn-secondary btn-glass"
            aria-pressed={selectedCard === null}
            onClick={() => setSelectedCardId(null)}
          >
            Add card
          </button>
          <button
            type="button"
            className="btn-primary btn-large"
            disabled={stats.due_cards === 0}
            onClick={() => onStudyDue(deck)}
          >
            {stats.due_cards > 0 ? `Study ${stats.due_cards} due` : "All caught up"}
          </button>
        </div>
      </header>

      <div className="deck-detail">
        <section className="deck-cards glass" aria-label="Cards in this deck">
          <div className="deck-cards-toolbar">
            <SegmentedControl<CardFilter>
              label="Filter cards"
              value={filter}
              onChange={setFilter}
              options={[
                { value: "all", label: `All ${flashcards.length}` },
                { value: "due", label: `Due ${flashcards.filter(isDue).length}` },
              ]}
            />
            <input
              type="search"
              className="text-input text-input-search"
              placeholder="Search"
              aria-label="Search cards"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>

          {visibleCards.length === 0 ? (
            <p className="empty-state">
              {flashcards.length === 0
                ? "This deck has no cards yet. Add the first one."
                : "No cards match this filter."}
            </p>
          ) : (
            visibleCards.map((card) => (
              <button
                key={card.id}
                type="button"
                className={`list-row ${card.id === selectedCardId ? "list-row-active" : ""}`}
                aria-current={card.id === selectedCardId ? "true" : undefined}
                onClick={() => setSelectedCardId(card.id)}
              >
                <span className="list-row-text">
                  <span className="list-row-title">{card.front}</span>
                  <span className="deck-card-answer muted">{card.back}</span>
                </span>
                <span className={isDue(card) ? "deck-card-due" : "deck-card-interval muted"}>
                  {isDue(card) ? "Due now" : `Every ${formatDays(card.interval_days)}`}
                </span>
              </button>
            ))
          )}
        </section>

        <CardEditor
          key={selectedCard?.id ?? `new-${addedCount}`}
          card={selectedCard}
          onSave={handleSave}
          onDelete={onDeleteCard}
          onOpenDocument={onOpenDocument}
        />
      </div>
    </>
  );
}
