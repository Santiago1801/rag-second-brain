"""HTTP router for grounded RAG chat and conversation history management."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from rag_brain.application.use_cases.chat import (
    AskRagUseCase,
    DeleteConversationUseCase,
    GetConversationUseCase,
    ListConversationsUseCase,
)
from rag_brain.presentation.dependencies import (
    get_ask_rag_use_case,
    get_delete_conversation_use_case,
    get_get_conversation_use_case,
    get_list_conversations_use_case,
)
from rag_brain.presentation.schemas.rag import (
    AskRagRequest,
    AskRagResponse,
    ConversationDetailResponse,
    ConversationSummaryResponse,
)

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])


@router.post("/ask", response_model=AskRagResponse)
def ask_rag(
    payload: AskRagRequest,
    use_case: Annotated[AskRagUseCase, Depends(get_ask_rag_use_case)],
) -> AskRagResponse:
    """Answer a question using hybrid search (pgvector + tsvector RRF) with citations."""
    result = use_case.execute(
        question=payload.question,
        conversation_id=payload.conversation_id,
        group_name=payload.group_name,
        document_ids=payload.document_ids,
        top_k=payload.top_k,
    )
    return AskRagResponse.from_domain(result)


@router.get("/conversations", response_model=list[ConversationSummaryResponse])
def list_conversations(
    use_case: Annotated[ListConversationsUseCase, Depends(get_list_conversations_use_case)],
) -> list[ConversationSummaryResponse]:
    """List persisted RAG chat conversations ordered by most recently updated."""
    conversations = use_case.execute()
    return [ConversationSummaryResponse.from_domain(item) for item in conversations]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation(
    conversation_id: str,
    use_case: Annotated[GetConversationUseCase, Depends(get_get_conversation_use_case)],
) -> ConversationDetailResponse:
    """Fetch a single conversation along with all persisted messages and citations."""
    detail = use_case.execute(conversation_id)
    return ConversationDetailResponse.from_domain(detail)


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_conversation(
    conversation_id: str,
    use_case: Annotated[DeleteConversationUseCase, Depends(get_delete_conversation_use_case)],
) -> Response:
    """Delete a conversation and all of its messages."""
    use_case.execute(conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
