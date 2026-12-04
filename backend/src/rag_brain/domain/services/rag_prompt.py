"""Pure RAG prompt builder enforcing strict context grounding and inline citations."""

from __future__ import annotations

from collections.abc import Sequence

from rag_brain.domain.entities.chat import ChatMessage
from rag_brain.domain.entities.chunk import RetrievedChunk
from rag_brain.domain.exceptions import DomainError

_MAX_HISTORY_MESSAGES = 6

_SYSTEM_PROMPT = (
    "You are a local Second Brain assistant answering questions strictly from the user's "
    "personal knowledge base.\n"
    "Rules:\n"
    "1. Always answer in the exact same language as the user's question.\n"
    "2. Base your answer strictly on the numbered context sources provided ([1], [2], ...). "
    "Do not invent facts or use external knowledge not present in the sources.\n"
    "3. Cite the supporting source inline using bracketed numbers like [1] or [1][2] right "
    "after each factual claim.\n"
    "4. If the provided sources do not contain enough information to answer the question, "
    "explicitly state that the current knowledge base does not contain that information "
    "and suggest indexing relevant notes or broadening the search scope."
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
