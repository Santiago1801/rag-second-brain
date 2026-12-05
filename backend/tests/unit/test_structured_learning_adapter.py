"""Unit tests for StructuredLearningGeneratorAdapter with Pydantic validation and retries."""

from __future__ import annotations

import json
from collections.abc import Sequence

import pytest

from rag_brain.domain.entities.learning import QuestionType
from rag_brain.domain.entities.note import Note
from rag_brain.domain.exceptions import StructuredGenerationError
from rag_brain.domain.ports.ai_ports import ChatMessage
from rag_brain.infrastructure.ai.structured_learning_adapter import (
    StructuredLearningGeneratorAdapter,
)


class FakeChatModel:
    """Scripted ChatModelPort returning predefined replies per invocation."""

    def __init__(self, replies: Sequence[str]) -> None:
        self._replies = list(replies)
        self.calls: list[list[ChatMessage]] = []

    def generate_reply(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.2,
    ) -> str:
        self.calls.append(list(messages))
        if not self._replies:
            return ""
        return self._replies.pop(0)

    def check_connection(self) -> tuple[str, ...]:
        return ("fake-local-model",)


def _sample_note() -> Note:
    return Note.create(
        note_id="doc-100",
        title="Spaced Repetition Notes",
        content=(
            "The SM-2 algorithm calculates review intervals using repetitions, "
            "interval_days, and an ease factor that starts at 2.5 and never drops below 1.3."
        ),
        group_name="Learning",
    )


def test_generate_quiz_succeeds_on_first_valid_json_reply() -> None:
    valid_payload = json.dumps(
        {
            "questions": [
                {
                    "question_type": "multiple_choice",
                    "prompt": "What is the minimum ease factor in SM-2?",
                    "options": ["1.0", "1.3", "2.0", "2.5"],
                    "correct_answer": "1.3",
                    "explanation": "Ease factor never drops below 1.3.",
                    "document_id": "doc-100",
                    "source_excerpt": (
                        "an ease factor that starts at 2.5 and never drops below 1.3."
                    ),
                }
            ]
        }
    )
    fake_chat = FakeChatModel([f"```json\n{valid_payload}\n```"])
    adapter = StructuredLearningGeneratorAdapter(chat_model=fake_chat, max_repair_retries=2)

    questions = adapter.generate_quiz(
        [_sample_note()],
        question_count=1,
        question_types=[QuestionType.MULTIPLE_CHOICE],
    )

    assert len(fake_chat.calls) == 1
    assert len(questions) == 1
    assert questions[0].document_id == "doc-100"
    assert questions[0].document_title == "Spaced Repetition Notes"
    assert questions[0].correct_answer == "1.3"
    assert len(questions[0].options) == 4


def test_generate_quiz_repairs_malformed_json_on_retry() -> None:
    repaired_payload = json.dumps(
        {
            "questions": [
                {
                    "question_type": "true_false",
                    "prompt": "SM-2 ease factor starts at 2.5.",
                    "options": ["True", "False"],
                    "correct_answer": "True",
                    "explanation": "Initial ease factor is 2.5.",
                    "document_id": "doc-100",
                    "source_excerpt": "starts at 2.5",
                }
            ]
        }
    )
    fake_chat = FakeChatModel(["{not valid json at all", repaired_payload])
    adapter = StructuredLearningGeneratorAdapter(chat_model=fake_chat, max_repair_retries=2)

    questions = adapter.generate_quiz(
        [_sample_note()],
        question_count=1,
        question_types=[QuestionType.TRUE_FALSE],
    )

    assert len(fake_chat.calls) == 2
    assert len(questions) == 1
    assert questions[0].question_type == QuestionType.TRUE_FALSE
    assert "Validation error" in fake_chat.calls[1][-1].content


def test_generate_quiz_retries_on_schema_violation_for_multiple_choice_options() -> None:
    invalid_mc = json.dumps(
        {
            "questions": [
                {
                    "question_type": "multiple_choice",
                    "prompt": "Broken question with only 1 option",
                    "options": ["Only one"],
                    "correct_answer": "Only one",
                    "explanation": "Broken",
                }
            ]
        }
    )
    valid_mc = json.dumps(
        {
            "questions": [
                {
                    "question_type": "multiple_choice",
                    "prompt": "Fixed question",
                    "options": ["Option A", "Option B"],
                    "correct_answer": "Option A",
                    "explanation": "Fixed properly",
                    "document_id": "doc-100",
                }
            ]
        }
    )
    fake_chat = FakeChatModel([invalid_mc, valid_mc])
    adapter = StructuredLearningGeneratorAdapter(chat_model=fake_chat, max_repair_retries=2)

    questions = adapter.generate_quiz(
        [_sample_note()],
        question_count=1,
        question_types=[QuestionType.MULTIPLE_CHOICE],
    )

    assert len(fake_chat.calls) == 2
    assert questions[0].prompt == "Fixed question"


def test_generate_flashcard_drafts_raises_after_retries_exhausted() -> None:
    fake_chat = FakeChatModel(["invalid 1", "invalid 2", "invalid 3"])
    adapter = StructuredLearningGeneratorAdapter(chat_model=fake_chat, max_repair_retries=2)

    with pytest.raises(StructuredGenerationError, match="after 3 attempt"):
        adapter.generate_flashcard_drafts([_sample_note()], card_count=3)

    assert len(fake_chat.calls) == 3
