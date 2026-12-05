"""Unit tests for JSON extraction, learning prompts, and quiz answer evaluation."""

from __future__ import annotations

import json

from rag_brain.domain.entities.learning import QuestionType, QuizQuestion
from rag_brain.domain.entities.note import Note
from rag_brain.domain.services.learning_prompts import (
    build_flashcard_generation_messages,
    build_json_repair_messages,
    build_quiz_generation_messages,
    evaluate_quiz_answer,
    extract_json_block,
)


def test_extract_json_block_strips_markdown_fences_and_chatter() -> None:
    raw = (
        "Sure! Here is the JSON you requested:\n"
        "```json\n"
        '{"questions": [{"prompt": "What is {SM-2}?", "answer": "Spaced repetition"}]}\n'
        "```\n"
        "Hope that helps!"
    )

    extracted = extract_json_block(raw)
    parsed = json.loads(extracted)
    assert parsed["questions"][0]["prompt"] == "What is {SM-2}?"


def test_extract_json_block_isolates_outermost_object_without_fences() -> None:
    raw = 'Leading note before JSON: {"flashcards": [{"front": "A", "back": "B"}]} trailing text.'

    extracted = extract_json_block(raw)
    parsed = json.loads(extracted)
    assert parsed == {"flashcards": [{"front": "A", "back": "B"}]}


def test_evaluate_quiz_answer_multiple_choice_handles_accents_and_prefix() -> None:
    question = QuizQuestion(
        id="q1",
        question_type=QuestionType.MULTIPLE_CHOICE,
        prompt="Which algorithm powers spaced repetition here?",
        options=("A) Árbol binario", "B) Algoritmo SM-2", "C) Búsqueda lineal"),
        correct_answer="B) Algoritmo SM-2",
        explanation="SM-2 adjusts intervals using ease factor.",
        document_id="doc-1",
        document_title="Spaced Repetition",
        source_excerpt="SM-2 uses ease factor and interval days.",
    )

    assert evaluate_quiz_answer(question, "B) Algoritmo SM-2") is True
    assert evaluate_quiz_answer(question, "algoritmo sm 2") is True
    assert evaluate_quiz_answer(question, "A) Árbol binario") is False


def test_evaluate_quiz_answer_true_false_supports_english_and_spanish() -> None:
    q_true = QuizQuestion(
        id="q2",
        question_type=QuestionType.TRUE_FALSE,
        prompt="PostgreSQL pgvector supports cosine distance.",
        options=("True", "False"),
        correct_answer="True",
        explanation="pgvector provides the <=> cosine distance operator.",
        document_id="doc-1",
        document_title="PostgreSQL",
        source_excerpt=None,
    )
    q_false = QuizQuestion(
        id="q3",
        question_type=QuestionType.TRUE_FALSE,
        prompt="Domain layer may import FastAPI.",
        options=("Verdadero", "Falso"),
        correct_answer="Falso",
        explanation="Domain must remain pure Python.",
        document_id="doc-2",
        document_title="Hexagonal",
        source_excerpt=None,
    )

    assert evaluate_quiz_answer(q_true, "true") is True
    assert evaluate_quiz_answer(q_true, "Verdadero") is True
    assert evaluate_quiz_answer(q_true, "falso") is False

    assert evaluate_quiz_answer(q_false, "False") is True
    assert evaluate_quiz_answer(q_false, "FALSO") is True
    assert evaluate_quiz_answer(q_false, "verdadero") is False


def test_evaluate_quiz_answer_short_answer_uses_normalized_keyword_overlap() -> None:
    question = QuizQuestion(
        id="q4",
        question_type=QuestionType.SHORT_ANSWER,
        prompt="What is the minimum ease factor floor in SM-2?",
        options=(),
        correct_answer="Minimum ease factor is 1.3",
        explanation="Ease factor is clamped to 1.3 to avoid infinite collapse.",
        document_id="doc-1",
        document_title="SM-2",
        source_excerpt=None,
    )

    assert evaluate_quiz_answer(question, "The minimum ease factor is 1.3.") is True
    assert evaluate_quiz_answer(question, "minimum ease factor 1.3") is True
    assert evaluate_quiz_answer(question, "completely unrelated answer") is False
    assert evaluate_quiz_answer(question, "   ") is False


def test_prompt_builders_include_document_ids_and_repair_context() -> None:
    note = Note.create(
        note_id="note-abc",
        title="Hexagonal Architecture",
        content="Dependencies always point inward toward pure domain entities and ports.",
        group_name="Architecture",
    )

    quiz_msgs = build_quiz_generation_messages(
        [note],
        question_count=3,
        question_types=[QuestionType.MULTIPLE_CHOICE, QuestionType.TRUE_FALSE],
    )
    assert len(quiz_msgs) == 2
    assert "note-abc" in quiz_msgs[1]["content"]
    assert "multiple_choice" in quiz_msgs[1]["content"]

    fc_msgs = build_flashcard_generation_messages([note], card_count=4)
    assert len(fc_msgs) == 2
    assert "note-abc" in fc_msgs[1]["content"]

    repaired = build_json_repair_messages(quiz_msgs, "{bad json", "Expecting property name")
    assert len(repaired) == 4
    assert repaired[2]["role"] == "assistant"
    assert "Expecting property name" in repaired[3]["content"]
