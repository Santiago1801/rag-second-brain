"""Application use cases for grounded RAG chat and conversation management."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime

from rag_brain.domain.entities.chat import (
    ChatCitation,
    ChatConversation,
    ChatMessage,
    ChatRole,
)
from rag_brain.domain.exceptions import (
    ConversationNotFoundError,
    DomainError,
    EmbeddingModelMismatchError,
    ProviderConnectionError,
)
from rag_brain.domain.ports.ai_ports import ChatMessage as LLMChatMessage
from rag_brain.domain.ports.ai_ports import ChatModelPort, EmbeddingPort
from rag_brain.domain.ports.rag_ports import (
    ChatRepositoryPort,
    ChunkRepositoryPort,
    HybridSearchPort,
)
from rag_brain.domain.services.hybrid_fusion import fuse_hybrid_results
from rag_brain.domain.services.rag_prompt import build_rag_messages

_MAX_EXCERPT_LEN = 320


def _build_excerpt(content: str) -> str:
    cleaned = " ".join(content.split())
    if len(cleaned) <= _MAX_EXCERPT_LEN:
        return cleaned
    return cleaned[: _MAX_EXCERPT_LEN - 3].rstrip() + "..."


@dataclass(frozen=True, slots=True)
class AskRagResult:
    """Response payload returned after completing a RAG chat turn."""

    conversation: ChatConversation
    user_message: ChatMessage
    assistant_message: ChatMessage


@dataclass(frozen=True, slots=True)
class ConversationDetail:
    """Conversation metadata paired with its ordered message history."""

    conversation: ChatConversation
    messages: tuple[ChatMessage, ...]


class AskRagUseCase:
    """Run hybrid retrieval (vector + lexical RRF), grounded generation, and persistence."""

    def __init__(
        self,
        chat_repository: ChatRepositoryPort,
        chunk_repository: ChunkRepositoryPort,
        hybrid_search: HybridSearchPort,
        embedding_port: EmbeddingPort,
        chat_model: ChatModelPort,
    ) -> None:
        self._chat_repository = chat_repository
        self._chunk_repository = chunk_repository
        self._hybrid_search = hybrid_search
        self._embedding_port = embedding_port
        self._chat_model = chat_model

    def execute(
        self,
        *,
        question: str,
        conversation_id: str | None = None,
        group_name: str | None = None,
        document_ids: Sequence[str] | None = None,
        top_k: int = 12,
    ) -> AskRagResult:
        cleaned_question = question.strip()
        if not cleaned_question:
            raise DomainError("Question cannot be empty.")
        if top_k <= 0:
            raise DomainError("top_k must be positive.")

        active_meta = self._chunk_repository.get_active_embedding_metadata()
        if active_meta is not None:
            indexed_model, indexed_dims = active_meta
            if (
                indexed_model != self._embedding_port.model_name
                or indexed_dims != self._embedding_port.dimensions
            ):
                raise EmbeddingModelMismatchError(
                    indexed_model=indexed_model,
                    indexed_dimensions=indexed_dims,
                    configured_model=self._embedding_port.model_name,
                    configured_dimensions=self._embedding_port.dimensions,
                )

        normalized_group = group_name.strip() if group_name and group_name.strip() else None
        normalized_doc_ids = tuple(
            doc_id.strip() for doc_id in (document_ids or ()) if doc_id.strip()
        )

        conversation: ChatConversation | None
        if conversation_id is not None:
            conversation = self._chat_repository.get_conversation(conversation_id)
            if conversation is None:
                raise ConversationNotFoundError(conversation_id)
            history = self._chat_repository.list_messages(conversation.id)
            effective_group = (
                normalized_group if group_name is not None else conversation.group_filter
            )
            effective_doc_ids = (
                normalized_doc_ids
                if document_ids is not None
                else conversation.document_ids_filter
            )
        else:
            conversation = None
            effective_group = normalized_group
            effective_doc_ids = normalized_doc_ids
            history = []

        vectors = self._embedding_port.embed_texts([cleaned_question])
        if not vectors:
            raise ProviderConnectionError("Embedding provider returned no query vector.")
        query_vector = vectors[0]

        candidate_k = max(top_k * 2, 10)
        doc_ids_arg = effective_doc_ids if effective_doc_ids else None
        vector_hits = self._hybrid_search.search_vector(
            query_vector,
            top_k=candidate_k,
            group_name=effective_group,
            document_ids=doc_ids_arg,
        )
        lexical_hits = self._hybrid_search.search_lexical(
            cleaned_question,
            top_k=candidate_k,
            group_name=effective_group,
            document_ids=doc_ids_arg,
        )

        retrieved_chunks = fuse_hybrid_results(vector_hits, lexical_hits, top_k=top_k)
        raw_messages = build_rag_messages(cleaned_question, retrieved_chunks, history=history)
        llm_messages = [
            LLMChatMessage(role=item["role"], content=item["content"]) for item in raw_messages
        ]

        reply_text = self._chat_model.generate_reply(llm_messages).strip()
        if not reply_text:
            reply_text = (
                "The model returned an empty response. Please try again or verify your AI provider."
            )

        citations = tuple(
            ChatCitation(
                document_id=chunk.document_id,
                document_title=chunk.document_title,
                file_path=chunk.file_path,
                section_title=chunk.section_title,
                excerpt=_build_excerpt(chunk.content),
                score=round(chunk.score, 6),
            )
            for chunk in retrieved_chunks
        )

        now = datetime.now(UTC)
        if conversation is None:
            conversation = self._chat_repository.create_conversation(
                ChatConversation.create(
                    title=cleaned_question,
                    group_filter=effective_group,
                    document_ids_filter=effective_doc_ids,
                    now=now,
                )
            )

        user_msg = self._chat_repository.add_message(
            ChatMessage.create(
                conversation_id=conversation.id,
                role=ChatRole.USER,
                content=cleaned_question,
                now=now,
            )
        )
        assistant_msg = self._chat_repository.add_message(
            ChatMessage.create(
                conversation_id=conversation.id,
                role=ChatRole.ASSISTANT,
                content=reply_text,
                citations=citations,
                now=datetime.now(UTC),
            )
        )

        updated_conversation = self._chat_repository.update_conversation(
            replace(
                conversation,
                group_filter=effective_group,
                document_ids_filter=effective_doc_ids,
                updated_at=assistant_msg.created_at,
            )
        )

        return AskRagResult(
            conversation=updated_conversation,
            user_message=user_msg,
            assistant_message=assistant_msg,
        )


class ListConversationsUseCase:
    """List persisted RAG conversations ordered by most recently updated."""

    def __init__(self, chat_repository: ChatRepositoryPort) -> None:
        self._chat_repository = chat_repository

    def execute(self) -> list[ChatConversation]:
        return self._chat_repository.list_conversations()


class GetConversationUseCase:
    """Retrieve a single conversation along with its full ordered message list."""

    def __init__(self, chat_repository: ChatRepositoryPort) -> None:
        self._chat_repository = chat_repository

    def execute(self, conversation_id: str) -> ConversationDetail:
        conversation = self._chat_repository.get_conversation(conversation_id)
        if conversation is None:
            raise ConversationNotFoundError(conversation_id)
        messages = self._chat_repository.list_messages(conversation.id)
        return ConversationDetail(conversation=conversation, messages=tuple(messages))


class DeleteConversationUseCase:
    """Delete a conversation and all of its persisted messages."""

    def __init__(self, chat_repository: ChatRepositoryPort) -> None:
        self._chat_repository = chat_repository

    def execute(self, conversation_id: str) -> None:
        deleted = self._chat_repository.delete_conversation(conversation_id)
        if not deleted:
            raise ConversationNotFoundError(conversation_id)
