"""Pure deterministic SM-2 spaced repetition scheduler and deck mastery metrics."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from rag_brain.domain.entities.learning import DeckStats, Flashcard, ReviewRating

MIN_EASE_FACTOR = 1.3


def _normalize_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


@dataclass(frozen=True, slots=True)
class SM2Result:
    """Computed next scheduling state returned by the SM-2 algorithm."""

    repetitions: int
    interval_days: int
    ease_factor: float
    lapses: int
    next_review_at: datetime


def calculate_next_sm2_review(
    *,
    repetitions: int,
    interval_days: int,
    ease_factor: float,
    lapses: int,
    rating: ReviewRating,
    now: datetime,
) -> SM2Result:
    """Compute the next SM-2 scheduling state deterministically.

    Rules by rating:
    - AGAIN: resets repetitions & interval to 0, increments lapses, decreases ease_factor by 0.2
      (floor 1.3), schedules immediately (`now`) for error reinforcement.
    - HARD: increments repetitions, interval 1 day on first rep else
      `max(1, round(interval * 1.2))`, decreases ease_factor by 0.14 (floor 1.3).
    - GOOD: increments repetitions, interval progression 1 -> 6 -> `max(1, round(interval * ef))`,
      preserves ease_factor (floor 1.3).
    - EASY: increments repetitions, interval progression 4 -> 8 ->
      `max(1, round(interval * ef * 1.3))`, increases ease_factor by 0.1.
    """
    current_reps = max(0, repetitions)
    current_interval = max(0, interval_days)
    current_lapses = max(0, lapses)
    reference_now = _normalize_utc(now)

    if rating == ReviewRating.AGAIN:
        new_ef = max(MIN_EASE_FACTOR, round(ease_factor - 0.2, 4))
        return SM2Result(
            repetitions=0,
            interval_days=0,
            ease_factor=new_ef,
            lapses=current_lapses + 1,
            next_review_at=reference_now,
        )

    if rating == ReviewRating.HARD:
        new_reps = current_reps + 1
        new_interval = 1 if current_reps == 0 else max(1, round(current_interval * 1.2))
        new_ef = max(MIN_EASE_FACTOR, round(ease_factor - 0.14, 4))
        return SM2Result(
            repetitions=new_reps,
            interval_days=new_interval,
            ease_factor=new_ef,
            lapses=current_lapses,
            next_review_at=reference_now + timedelta(days=new_interval),
        )

    if rating == ReviewRating.GOOD:
        new_reps = current_reps + 1
        if current_reps == 0:
            new_interval = 1
        elif current_reps == 1:
            new_interval = 6
        else:
            new_interval = max(1, round(current_interval * ease_factor))
        new_ef = max(MIN_EASE_FACTOR, round(ease_factor, 4))
        return SM2Result(
            repetitions=new_reps,
            interval_days=new_interval,
            ease_factor=new_ef,
            lapses=current_lapses,
            next_review_at=reference_now + timedelta(days=new_interval),
        )

    # ReviewRating.EASY
    new_reps = current_reps + 1
    if current_reps == 0:
        new_interval = 4
    elif current_reps == 1:
        new_interval = 8
    else:
        new_interval = max(1, round(current_interval * ease_factor * 1.3))
    new_ef = round(ease_factor + 0.1, 4)
    return SM2Result(
        repetitions=new_reps,
        interval_days=new_interval,
        ease_factor=new_ef,
        lapses=current_lapses,
        next_review_at=reference_now + timedelta(days=new_interval),
    )


def compute_deck_stats(cards: Sequence[Flashcard], now: datetime) -> DeckStats:
    """Compute summary counts and mastery percentage for a collection of flashcards."""
    total_cards = len(cards)
    if total_cards == 0:
        return DeckStats(
            total_cards=0,
            due_cards=0,
            mastered_cards=0,
            struggling_cards=0,
            mastery_percent=0.0,
        )

    reference_now = _normalize_utc(now)
    due_cards = sum(1 for card in cards if _normalize_utc(card.next_review_at) <= reference_now)
    mastered_cards = sum(
        1 for card in cards if card.repetitions >= 2 and card.interval_days >= 6
    )
    struggling_cards = sum(
        1 for card in cards if card.lapses > 0 or card.ease_factor < 2.0
    )
    mastery_percent = round((mastered_cards / total_cards) * 100.0, 1)

    return DeckStats(
        total_cards=total_cards,
        due_cards=due_cards,
        mastered_cards=mastered_cards,
        struggling_cards=struggling_cards,
        mastery_percent=mastery_percent,
    )
