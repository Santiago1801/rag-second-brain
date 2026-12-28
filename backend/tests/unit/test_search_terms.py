"""Unit tests for the words of a question used by full-text search."""

from __future__ import annotations

from rag_brain.domain.services.search_terms import extract_search_terms


def test_removes_common_words_in_both_languages_with_or_without_accents() -> None:
    assert extract_search_terms("¿Cuáles son los planes y precios actuales?") == [
        "planes",
        "precios",
        "actuales",
    ]
    assert extract_search_terms("What are the current plans?") == ["current", "plans"]


def test_keeps_short_and_technical_terms_once() -> None:
    terms = extract_search_terms("IA e IVA: ¿IA usa ts_rank_cd?")
    assert terms == ["ia", "iva", "usa", "ts_rank_cd"]


def test_returns_nothing_when_the_question_has_no_useful_words() -> None:
    assert extract_search_terms("¿Qué es esto?") == []


def test_result_is_safe_for_a_tsquery() -> None:
    assert extract_search_terms("a' | !b & (planes:*)") == ["planes"]
