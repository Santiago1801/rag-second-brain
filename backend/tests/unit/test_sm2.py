"""Deterministic unit tests for the pure SM-2 spaced repetition algorithm and deck stats."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from rag_brain.domain.entities.learning import Flashcard, ReviewRating
from rag_brain.domain.services.sm2 import (
    MIN_EASE_FACTOR,
    calculate_next_sm2_review,
    compute_deck_stats,
)

BASE_NOW = datetime(2026, 4, 14, 12, 0, tzinfo=UTC)


def test_sm2_again_resets_progress_increments_lapses_and_schedules_now() -> None:
    result = calculate_next_sm2_review(
        repetitions=4,
        interval_days=21,
        ease_factor=2.5,
        lapses=1,
        rating=ReviewRating.AGAIN,
        now=BASE_NOW,
    )

    assert result.repetitions == 0
    assert result.interval_days == 0
    assert result.lapses == 2
    assert result.ease_factor == 2.3
    assert result.next_review_at == BASE_NOW


def test_sm2_ease_factor_never_drops_below_floor() -> None:
    again_result = calculate_next_sm2_review(
        repetitions=2,
        interval_days=6,
        ease_factor=1.35,
        lapses=3,
        rating=ReviewRating.AGAIN,
        now=BASE_NOW,
    )
    hard_result = calculate_next_sm2_review(
        repetitions=2,
        interval_days=6,
        ease_factor=1.32,
        lapses=0,
        rating=ReviewRating.HARD,
        now=BASE_NOW,
    )

    assert again_result.ease_factor == MIN_EASE_FACTOR
    assert hard_result.ease_factor == MIN_EASE_FACTOR


def test_sm2_good_follows_classic_interval_progression() -> None:
    rep1 = calculate_next_sm2_review(
        repetitions=0,
        interval_days=0,
        ease_factor=2.5,
        lapses=0,
        rating=ReviewRating.GOOD,
        now=BASE_NOW,
    )
    assert rep1.repetitions == 1
    assert rep1.interval_days == 1
    assert rep1.ease_factor == 2.5
    assert rep1.next_review_at == BASE_NOW + timedelta(days=1)

    rep2 = calculate_next_sm2_review(
        repetitions=rep1.repetitions,
        interval_days=rep1.interval_days,
        ease_factor=rep1.ease_factor,
        lapses=rep1.lapses,
        rating=ReviewRating.GOOD,
        now=rep1.next_review_at,
    )
    assert rep2.repetitions == 2
    assert rep2.interval_days == 6
    assert rep2.ease_factor == 2.5
    assert rep2.next_review_at == rep1.next_review_at + timedelta(days=6)

    rep3 = calculate_next_sm2_review(
        repetitions=rep2.repetitions,
        interval_days=rep2.interval_days,
        ease_factor=rep2.ease_factor,
        lapses=rep2.lapses,
        rating=ReviewRating.GOOD,
        now=rep2.next_review_at,
    )
    assert rep3.repetitions == 3
    assert rep3.interval_days == 15
    assert rep3.ease_factor == 2.5
    assert rep3.next_review_at == rep2.next_review_at + timedelta(days=15)


def test_sm2_hard_scales_interval_conservatively_and_reduces_ease() -> None:
    first = calculate_next_sm2_review(
        repetitions=0,
        interval_days=0,
        ease_factor=2.5,
        lapses=0,
        rating=ReviewRating.HARD,
        now=BASE_NOW,
    )
    assert first.repetitions == 1
    assert first.interval_days == 1
    assert first.ease_factor == pytest.approx(2.36)
    assert first.lapses == 0
    assert first.next_review_at == BASE_NOW + timedelta(days=1)

    later = calculate_next_sm2_review(
        repetitions=2,
        interval_days=10,
        ease_factor=2.36,
        lapses=0,
        rating=ReviewRating.HARD,
        now=BASE_NOW,
    )
    assert later.repetitions == 3
    assert later.interval_days == 12
    assert later.ease_factor == pytest.approx(2.22)
    assert later.next_review_at == BASE_NOW + timedelta(days=12)


def test_sm2_easy_accelerates_intervals_and_boosts_ease_factor() -> None:
    first = calculate_next_sm2_review(
        repetitions=0,
        interval_days=0,
        ease_factor=2.5,
        lapses=0,
        rating=ReviewRating.EASY,
        now=BASE_NOW,
    )
    assert first.repetitions == 1
    assert first.interval_days == 4
    assert first.ease_factor == 2.6
    assert first.next_review_at == BASE_NOW + timedelta(days=4)

    second = calculate_next_sm2_review(
        repetitions=1,
        interval_days=4,
        ease_factor=2.6,
        lapses=0,
        rating=ReviewRating.EASY,
        now=BASE_NOW,
    )
    assert second.repetitions == 2
    assert second.interval_days == 8
    assert second.ease_factor == 2.7

    third = calculate_next_sm2_review(
        repetitions=2,
        interval_days=8,
        ease_factor=2.7,
        lapses=0,
        rating=ReviewRating.EASY,
        now=BASE_NOW,
    )
    assert third.repetitions == 3
    assert third.interval_days == round(8 * 2.7 * 1.3)
    assert third.ease_factor == 2.8


def test_compute_deck_stats_handles_empty_and_mixed_cards() -> None:
    empty_stats = compute_deck_stats([], now=BASE_NOW)
    assert empty_stats.total_cards == 0
    assert empty_stats.due_cards == 0
    assert empty_stats.mastered_cards == 0
    assert empty_stats.struggling_cards == 0
    assert empty_stats.mastery_percent == 0.0

    mastered_card = Flashcard(
        id="c1",
        deck_id="d1",
        document_id="doc-1",
        section_title="Intro",
        front="Q1",
        back="A1",
        source_excerpt=None,
        repetitions=3,
        interval_days=15,
        ease_factor=2.5,
        lapses=0,
        next_review_at=BASE_NOW + timedelta(days=10),
        last_reviewed_at=BASE_NOW - timedelta(days=5),
        created_at=BASE_NOW - timedelta(days=20),
        updated_at=BASE_NOW - timedelta(days=5),
    )
    struggling_due_card = Flashcard(
        id="c2",
        deck_id="d1",
        document_id="doc-1",
        section_title=None,
        front="Q2",
        back="A2",
        source_excerpt=None,
        repetitions=0,
        interval_days=0,
        ease_factor=2.1,
        lapses=2,
        next_review_at=BASE_NOW - timedelta(hours=1),
        last_reviewed_at=BASE_NOW - timedelta(hours=2),
        created_at=BASE_NOW - timedelta(days=5),
        updated_at=BASE_NOW - timedelta(hours=2),
    )
    low_ease_card = Flashcard(
        id="c3",
        deck_id="d1",
        document_id="doc-1",
        section_title=None,
        front="Q3",
        back="A3",
        source_excerpt=None,
        repetitions=2,
        interval_days=6,
        ease_factor=1.8,
        lapses=0,
        next_review_at=BASE_NOW,
        last_reviewed_at=BASE_NOW - timedelta(days=6),
        created_at=BASE_NOW - timedelta(days=10),
        updated_at=BASE_NOW - timedelta(days=6),
    )
    new_due_card = Flashcard.create(
        deck_id="d1",
        front="Q4",
        back="A4",
        flashcard_id="c4",
        now=BASE_NOW - timedelta(minutes=5),
    )

    stats = compute_deck_stats(
        [mastered_card, struggling_due_card, low_ease_card, new_due_card],
        now=BASE_NOW,
    )
    assert stats.total_cards == 4
    assert stats.due_cards == 3
    assert stats.mastered_cards == 2
    assert stats.struggling_cards == 2
    assert stats.mastery_percent == 50.0
