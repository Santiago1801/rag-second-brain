"""Pure prompt builders, JSON extraction helpers, and quiz answer evaluation."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

from rag_brain.domain.entities.learning import QuestionType, QuizQuestion
from rag_brain.domain.entities.note import Note

_MAX_CONTEXT_CHARS = 12_000
_FENCED_JSON_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)
_OPTION_PREFIX_RE = re.compile(r"^(?:[a-z]|[0-9]+)[\)\.\:\-]\s+", re.IGNORECASE)
_NON_WORD_RE = re.compile(r"[^a-z0-9]+")

_TRUTHY_TOKENS = frozenset({"true", "t", "verdadero", "v", "si", "yes", "1", "cierto", "correcto"})
_FALSY_TOKENS = frozenset({"false", "f", "falso", "no", "0", "incorrecto"})

_STOPWORDS = frozenset(
    {
        # English
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "in",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "that",
        "the",
        "to",
        "was",
        "were",
        "with",
        # Spanish
        "al",
        "con",
        "de",
        "del",
        "el",
        "en",
        "es",
        "la",
        "las",
        "lo",
        "los",
        "o",
        "para",
        "por",
        "que",
        "se",
        "son",
        "su",
        "un",
        "una",
        "y",
    }
)


def _find_balanced_json_slice(text: str) -> str | None:
    """Locate the first balanced `{...}` or `[...]` block respecting JSON strings."""
    start_index = -1
    open_char = ""
    close_char = ""

    for idx, ch in enumerate(text):
        if ch == "{":
            start_index = idx
            open_char = "{"
            close_char = "}"
            break
        if ch == "[":
            start_index = idx
            open_char = "["
            close_char = "]"
            break

    if start_index == -1:
        return None

    depth = 0
    in_string = False
    escaped = False

    for idx in range(start_index, len(text)):
        ch = text[idx]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue

        if ch == '"':
            in_string = True
        elif ch == open_char:
            depth += 1
        elif ch == close_char:
            depth -= 1
            if depth == 0:
                return text[start_index : idx + 1]

    return None


def extract_json_block(raw_text: str) -> str:
    """Strip Markdown fences and isolate the outermost JSON object or array safely."""
    cleaned = raw_text.strip()
    if not cleaned:
        return ""

    for match in _FENCED_JSON_RE.finditer(cleaned):
        candidate = match.group(1).strip()
        balanced = _find_balanced_json_slice(candidate)
        if balanced is not None:
            return balanced
        if candidate:
            return candidate

    balanced = _find_balanced_json_slice(cleaned)
    if balanced is not None:
        return balanced

    return cleaned


def _format_study_sources(documents: Sequence[Note]) -> str:
    if not documents:
        return ""
    per_doc_limit = max(600, _MAX_CONTEXT_CHARS // len(documents))
    blocks: list[str] = []
    for doc in documents:
        body = doc.content.strip()
        if len(body) > per_doc_limit:
            body = body[:per_doc_limit].rstrip() + "\n[...]"
        blocks.append(
            f"---\n"
            f"document_id: {doc.id}\n"
            f"title: {doc.title}\n"
            f"group: {doc.group_name}\n"
            f"content:\n{body}\n"
            f"---"
        )
    return "\n\n".join(blocks)


def build_quiz_generation_messages(
    documents: Sequence[Note],
    *,
    question_count: int,
    question_types: Sequence[QuestionType],
) -> list[dict[str, str]]:
    """Build strict JSON quiz-generation prompts grounded in the selected notes."""
    allowed_types = [qtype.value for qtype in question_types] or [
        QuestionType.MULTIPLE_CHOICE.value,
        QuestionType.TRUE_FALSE.value,
        QuestionType.SHORT_ANSWER.value,
    ]
    sources_block = _format_study_sources(documents)

    system_prompt = (
        "You are an active-learning tutor that generates high-precision quizzes grounded "
        "strictly in the user's study notes.\n"
        "Rules:\n"
        "1. Return ONLY valid JSON matching the exact schema below. Do not wrap in Markdown "
        "code fences and do not add commentary before or after the JSON.\n"
        "2. Match the language of the provided study notes (e.g. Spanish if notes are in Spanish, "
        "English if notes are in English).\n"
        "3. Every question MUST be answerable directly from the provided sources and include "
        "an exact `document_id` from the sources and a concise `source_excerpt` (1-2 sentences).\n"
        "4. For `multiple_choice`, provide 4 distinct options and set `correct_answer` to the "
        "exact text of the correct option.\n"
        '5. For `true_false`, provide options `["True", "False"]` '
        '(or `["Verdadero", "Falso"]` for Spanish notes) and set `correct_answer` '
        "to match one of those options.\n"
        "6. For `short_answer`, set `options` to `[]` and provide a concise, specific "
        "`correct_answer`.\n"
        "7. Required JSON schema:\n"
        "{\n"
        '  "questions": [\n'
        "    {\n"
        '      "question_type": "multiple_choice" | "true_false" | "short_answer",\n'
        '      "prompt": "string",\n'
        '      "options": ["string"],\n'
        '      "correct_answer": "string",\n'
        '      "explanation": "string",\n'
        '      "document_id": "exact document_id from sources",\n'
        '      "source_excerpt": "short verbatim or near-verbatim passage from the note"\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    user_prompt = (
        f"Generate exactly {question_count} quiz questions using only these question types: "
        f"{', '.join(allowed_types)}.\n\n"
        f"Study material:\n{sources_block}"
    )

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def build_flashcard_generation_messages(
    documents: Sequence[Note],
    *,
    card_count: int,
) -> list[dict[str, str]]:
    """Build strict JSON flashcard-draft generation prompts grounded in selected notes."""
    sources_block = _format_study_sources(documents)

    system_prompt = (
        "You are an active-learning tutor that extracts concise, atomic spaced-repetition "
        "flashcards (Anki style) strictly from the user's study notes.\n"
        "Rules:\n"
        "1. Return ONLY valid JSON matching the exact schema below. No Markdown code fences "
        "and no prose outside JSON.\n"
        "2. Match the language of the provided study notes.\n"
        "3. Each flashcard must test ONE clear concept: concise question/cue on `front`, "
        "direct and accurate answer on `back`.\n"
        "4. Include the exact `document_id` from the sources, an optional `section_title`, "
        "and a short `source_excerpt`.\n"
        "5. Required JSON schema:\n"
        "{\n"
        '  "flashcards": [\n'
        "    {\n"
        '      "front": "string",\n'
        '      "back": "string",\n'
        '      "document_id": "exact document_id from sources",\n'
        '      "section_title": "string or null",\n'
        '      "source_excerpt": "short grounded quote from the note"\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    user_prompt = (
        f"Generate {card_count} high-quality active-recall flashcards from the study material "
        f"below.\n\nStudy material:\n{sources_block}"
    )

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def build_json_repair_messages(
    original_messages: Sequence[dict[str, str]],
    invalid_response: str,
    error_detail: str,
) -> list[dict[str, str]]:
    """Build a follow-up correction prompt when a model returns invalid or non-conforming JSON."""
    messages = [{"role": msg["role"], "content": msg["content"]} for msg in original_messages]
    messages.append({"role": "assistant", "content": invalid_response})
    messages.append(
        {
            "role": "user",
            "content": (
                "Your previous response could not be parsed or failed schema validation.\n"
                f"Validation error: {error_detail}\n"
                "Please return ONLY a single valid JSON object matching the required schema, "
                "with no Markdown fences and no extra explanation."
            ),
        }
    )
    return messages


def _normalize_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    lowered = without_accents.lower().strip()
    return _NON_WORD_RE.sub(" ", lowered).strip()


def _strip_option_prefix(value: str) -> str:
    return _OPTION_PREFIX_RE.sub("", value.strip()).strip()


def _parse_boolean_token(normalized: str) -> bool | None:
    if normalized in _TRUTHY_TOKENS:
        return True
    if normalized in _FALSY_TOKENS:
        return False
    return None


def _extract_keywords(normalized: str) -> set[str]:
    tokens = [tok for tok in normalized.split() if len(tok) > 1]
    filtered = {tok for tok in tokens if tok not in _STOPWORDS}
    if filtered:
        return filtered
    return set(normalized.split())


def evaluate_quiz_answer(question: QuizQuestion, user_answer: str) -> bool:
    """Deterministically evaluate a user's answer against a QuizQuestion."""
    user_norm = _normalize_text(user_answer)
    correct_norm = _normalize_text(question.correct_answer)
    if not user_norm or not correct_norm:
        return False

    if question.question_type == QuestionType.TRUE_FALSE:
        user_bool = _parse_boolean_token(user_norm)
        correct_bool = _parse_boolean_token(correct_norm)
        if user_bool is not None and correct_bool is not None:
            return user_bool == correct_bool
        return user_norm == correct_norm

    if question.question_type == QuestionType.MULTIPLE_CHOICE:
        if user_norm == correct_norm:
            return True
        user_stripped = _normalize_text(_strip_option_prefix(user_answer))
        correct_stripped = _normalize_text(_strip_option_prefix(question.correct_answer))
        return bool(user_stripped) and user_stripped == correct_stripped

    # QuestionType.SHORT_ANSWER
    if user_norm == correct_norm:
        return True
    if len(correct_norm) >= 4 and correct_norm in user_norm:
        return True

    expected_keywords = _extract_keywords(correct_norm)
    user_keywords = _extract_keywords(user_norm)
    if not expected_keywords or not user_keywords:
        return False

    overlap = len(expected_keywords & user_keywords)
    if overlap == 0:
        return False

    overlap_ratio = overlap / len(expected_keywords)
    return overlap_ratio >= 0.6
