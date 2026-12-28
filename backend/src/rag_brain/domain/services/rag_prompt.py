"""Pure RAG prompt builder enforcing strict context grounding and inline citations."""

from __future__ import annotations

from collections.abc import Sequence

from rag_brain.domain.entities.chat import ChatMessage
from rag_brain.domain.entities.chunk import RetrievedChunk
from rag_brain.domain.exceptions import DomainError

_MAX_HISTORY_MESSAGES = 6

_SYSTEM_PROMPT = (
    "You are a local Second Brain assistant. You answer questions using only the user's own "
    "notes, given as numbered context sources.\n"
    "Rules:\n"
    "1. Answer in the same language as the question.\n"
    "2. First decide whether a source directly answers what is being asked. A source that "
    "only mentions the same topic does not: what a product lets its customers do is not "
    "information about the company that makes it.\n"
    "3. If no source directly answers the question, say in one or two sentences that the "
    "notes do not contain that information, and stop. If the sources answer only a part, "
    "answer that part and say what is missing.\n"
    "4. State only facts written in the sources. Never add examples, figures, or explanations"
    " of your own, even if they seem obvious. Copy prices and names exactly, and check the "
    "column of every value you take from a table.\n"
    "5. End every sentence, list item, or table that states a fact with the number of its "
    "source, such as [1] or [1][2].\n"
    "6. If asked to write or suggest something, choose the wording freely, but its facts "
    "still follow rules 4 and 5."
)


def build_rag_messages(
    question: str,
    chunks: Sequence[RetrievedChunk],
    history: Sequence[ChatMessage] = (),
) -> list[dict[str, str]]:
    """Build ordered chat messages with grounded context sources and inline citation rules."""
    cleaned_question = question.strip()
    if not cleaned_question:
        raise DomainError("RAG question cannot be empty.")

    messages: list[dict[str, str]] = [{"role": "system", "content": _SYSTEM_PROMPT}]

    for prior in history[-_MAX_HISTORY_MESSAGES:]:
        messages.append({"role": prior.role.value, "content": prior.content})

    if chunks:
        source_blocks: list[str] = []
        for idx, chunk in enumerate(chunks, start=1):
            section_label = chunk.section_title.strip() or "General"
            header = (
                f"[{idx}] Document: {chunk.document_title} | "
                f"Group: {chunk.group_name} | "
                f"Section: {section_label} | "
                f"Path: {chunk.file_path}"
            )
            source_blocks.append(f"{header}\n{chunk.content}")

        context_section = "Context sources:\n\n" + "\n\n---\n\n".join(source_blocks)
    else:
        context_section = (
            "Context sources:\n"
            "(No indexed passages matched this query in the selected scope. "
            "Inform the user clearly that the knowledge base lacks relevant indexed content.)"
        )

    user_prompt = f"{context_section}\n\nQuestion:\n{cleaned_question}"
    messages.append({"role": "user", "content": user_prompt})
    return messages
