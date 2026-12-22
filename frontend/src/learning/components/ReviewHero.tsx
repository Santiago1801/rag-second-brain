import type { StudyDeckSummary } from "../../shared/types/learning";

interface ReviewHeroProps {
  decks: ReadonlyArray<StudyDeckSummary>;
  isLoading: boolean;
  onStudyDue: (deck: StudyDeckSummary) => void;
}

export function ReviewHero({ decks, isLoading, onStudyDue }: ReviewHeroProps) {
  if (isLoading) {
    return (
      <header className="learning-hero" role="status">
        <h1>Learning</h1>
        <p>Loading your study decks...</p>
      </header>
    );
  }

  const dueDecks = decks.filter((deck) => deck.stats.due_cards > 0);
  const dueCount = dueDecks.reduce((total, deck) => total + deck.stats.due_cards, 0);
  const [nextDeck] = [...dueDecks].sort((a, b) => b.stats.due_cards - a.stats.due_cards);

  if (!nextDeck) {
    return (
      <header className="learning-hero">
        <h1>{decks.length === 0 ? "Learn from your notes" : "You're all caught up"}</h1>
        <p>
          {decks.length === 0
            ? "Create a quiz or your first flashcards below."
            : "No cards are due. Create more from your notes whenever you want."}
        </p>
      </header>
    );
  }

  return (
    <header className="learning-hero">
      <h1>
        {dueCount} {dueCount === 1 ? "card" : "cards"} due today
      </h1>
      <p>Cards you struggle with come up first.</p>
      <button
        type="button"
        className="btn-primary btn-large"
        title={`Starts with ${nextDeck.title}`}
        onClick={() => onStudyDue(nextDeck)}
      >
        Start review
      </button>
    </header>
  );
}
