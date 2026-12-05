"""Structured AI learning generator using ChatModelPort + Pydantic v2 + repair retry loop."""

from __future__ import annotations

import json
import uuid
from collections.abc import Sequence
from typing import TypeVar

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from rag_brain.domain.entities.learning import FlashcardDraft, QuestionType, QuizQuestion
from rag_brain.domain.entities.note import Note
from rag_brain.domain.exceptions import StructuredGenerationError
from rag_brain.domain.ports.ai_ports import ChatMessage, ChatModelPort
from rag_brain.domain.services.learning_prompts import (
    build_flashcard_generation_messages,
    build_json_repair_messages,
    build_quiz_generation_messages,
    extract_json_block,
)

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class _QuizQuestionPayload(BaseModel):
    question_type: QuestionType
    prompt: str = Field(min_length=1)
    options: list[str] = Field(default_factory=list)
    correct_answer: str = Field(min_length=1)
    explanation: str = ""
    document_id: str | None = None
    source_excerpt: str | None = None

    @field_validator("prompt", "correct_answer", mode="before")
    @classmethod
    def _strip_required(cls, value: object) -> str:
        text = str(value).strip() if value is not None else ""
        if not text:
            raise ValueError("Field cannot be empty.")
        return text

    @field_validator("options", mode="before")
    @classmethod
    def _normalize_options(cls, value: object) -> list[str]:
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("options must be a list of strings.")
        return [str(item).strip() for item in value if str(item).strip()]

    @model_validator(mode="after")
    def _validate_question_rules(self) -> _QuizQuestionPayload:
        if self.question_type == QuestionType.MULTIPLE_CHOICE and len(self.options) < 2:
            raise ValueError("multiple_choice questions must include at least 2 options.")
        if self.question_type == QuestionType.TRUE_FALSE and len(self.options) < 2:
            self.options = ["True", "False"]
        if self.question_type == QuestionType.SHORT_ANSWER:
            self.options = []
        return self


class _QuizResponsePayload(BaseModel):
    questions: list[_QuizQuestionPayload] = Field(min_length=1)


class _FlashcardDraftPayload(BaseModel):
    front: str = Field(min_length=1)
    back: str = Field(min_length=1)
    document_id: str | None = None
    section_title: str | None = None
    source_excerpt: str | None = None

    @field_validator("front", "back", mode="before")
    @classmethod
    def _strip_required(cls, value: object) -> str:
        text = str(value).strip() if value is not None else ""
        if not text:
            raise ValueError("Field cannot be empty.")
        return text


class _FlashcardsResponsePayload(BaseModel):
    flashcards: list[_FlashcardDraftPayload] = Field(min_length=1)


class StructuredLearningGeneratorAdapter:
    """Implements StructuredLearningGeneratorPort with Pydantic v2 validation and JSON repair."""

    def __init__(
        self,
        *,
        chat_model: ChatModelPort,
        max_repair_retries: int = 2,
        temperature: float = 0.2,
    ) -> None:
        self._chat_model = chat_model
        self._max_repair_retries = max(0, max_repair_retries)
        self._temperature = temperature

    def generate_quiz(
        self,
        documents: Sequence[Note],
        *,
        question_count: int,
        question_types: Sequence[QuestionType],
    ) -> list[QuizQuestion]:
        initial_messages = build_quiz_generation_messages(
            documents,
            question_count=question_count,
            question_types=question_types,
        )
        payload = self._generate_with_repair(
            initial_messages=initial_messages,
            schema_cls=_QuizResponsePayload,
            artifact_label="quiz",
        )

        docs_by_id = {doc.id: doc for doc in documents}
        fallback_doc = documents[0] if len(documents) == 1 else None

        questions: list[QuizQuestion] = []
        for item in payload.questions[:question_count]:
            matched_doc = docs_by_id.get((item.document_id or "").strip()) or fallback_doc
            explanation = item.explanation.strip() or (
                f"Expected answer: {item.correct_answer}."
            )
            source_excerpt = (
                item.source_excerpt.strip()
                if item.source_excerpt and item.source_excerpt.strip()
                else None
            )
            questions.append(
                QuizQuestion(
                    id=str(uuid.uuid4()),
                    question_type=item.question_type,
                    prompt=item.prompt,
                    options=tuple(item.options),
                    correct_answer=item.correct_answer,
                    explanation=explanation,
                    document_id=matched_doc.id if matched_doc is not None else None,
                    document_title=matched_doc.title if matched_doc is not None else None,
                    source_excerpt=source_excerpt,
                )
            )
        return questions

    def generate_flashcard_drafts(
        self,
        documents: Sequence[Note],
        *,
        card_count: int,
    ) -> list[FlashcardDraft]:
        initial_messages = build_flashcard_generation_messages(
            documents,
            card_count=card_count,
        )
        payload = self._generate_with_repair(
            initial_messages=initial_messages,
            schema_cls=_FlashcardsResponsePayload,
            artifact_label="flashcards",
        )

        docs_by_id = {doc.id: doc for doc in documents}
        fallback_doc = documents[0] if len(documents) == 1 else None

        drafts: list[FlashcardDraft] = []
        for item in payload.flashcards[:card_count]:
            matched_doc = docs_by_id.get((item.document_id or "").strip()) or fallback_doc
            section_title = (
                item.section_title.strip()
                if item.section_title and item.section_title.strip()
                else None
            )
            source_excerpt = (
                item.source_excerpt.strip()
                if item.source_excerpt and item.source_excerpt.strip()
                else None
            )
            drafts.append(
                FlashcardDraft(
                    document_id=matched_doc.id if matched_doc is not None else None,
                    section_title=section_title,
                    front=item.front,
                    back=item.back,
                    source_excerpt=source_excerpt,
                )
            )
        return drafts

    def _generate_with_repair(
        self,
        *,
        initial_messages: Sequence[dict[str, str]],
        schema_cls: type[SchemaT],
        artifact_label: str,
    ) -> SchemaT:
        current_messages = [dict(msg) for msg in initial_messages]
        last_error = "Unknown validation error."
        total_attempts = 1 + self._max_repair_retries

        for attempt_idx in range(total_attempts):
            chat_messages = [
                ChatMessage(role=msg["role"], content=msg["content"])
                for msg in current_messages
            ]
            raw_reply = self._chat_model.generate_reply(
                chat_messages,
                temperature=self._temperature,
            )
            json_candidate = extract_json_block(raw_reply)

            try:
                parsed = json.loads(json_candidate)
                return schema_cls.model_validate(parsed)
            except (json.JSONDecodeError, ValidationError, TypeError, ValueError) as exc:
                last_error = str(exc)
                if attempt_idx < self._max_repair_retries:
                    current_messages = build_json_repair_messages(
                        initial_messages,
                        invalid_response=raw_reply,
                        error_detail=last_error,
                    )

        raise StructuredGenerationError(
            f"Model failed to produce valid structured JSON for {artifact_label} "
            f"after {total_attempts} attempt(s): {last_error}"
        )
